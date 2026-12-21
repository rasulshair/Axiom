#include "axiom/backend.hpp"
#include <llvm/IR/DebugInfo.h>
#include <llvm/IR/DiagnosticInfo.h>
#include <llvm/Passes/PassBuilder.h>
#include <llvm/Target/TargetMachine.h>
#include <llvm/Transforms/Scalar/LoopUnrollPass.h>
namespace ax {
namespace {
class Remarks final : public llvm::DiagnosticHandler {
  bool enabled;
  static bool interested(llvm::StringRef pass) {
    return pass == "loop-vectorize" || pass == "slp-vectorizer";
  }

public:
  /// Stream success and failure remarks without changing optimization decisions.
  explicit Remarks(bool show) : enabled(show) {}
  bool isAnyRemarkEnabled() const override { return enabled; }
  bool isPassedOptRemarkEnabled(llvm::StringRef p) const override {
    return enabled && interested(p);
  }
  bool isMissedOptRemarkEnabled(llvm::StringRef p) const override {
    return enabled && interested(p);
  }
  bool isAnalysisRemarkEnabled(llvm::StringRef p) const override {
    return enabled && interested(p);
  }
  bool handleDiagnostics(const llvm::DiagnosticInfo &info) override {
    if (auto *opt = llvm::dyn_cast<llvm::DiagnosticInfoOptimizationBase>(&info)) {
      if (enabled && interested(opt->getPassName())) {
        llvm::errs() << opt->getPassName() << " " << opt->getFunction().getName() << " "
                     << opt->getRemarkName() << ": " << opt->getMsg();
        if (opt->isLocationAvailable() && opt->getLocation().getLine() != 0)
          llvm::errs() << " [source " << opt->getLocationStr() << "]";
        else
          llvm::errs() << " [source unavailable]";
        llvm::errs() << "\n";
      }
      // Failed vectorization hints are exposed under --remarks.
      return info.getSeverity() != llvm::DS_Error;
    }
    return false;
  }
};
} // namespace
void optimize(llvm::Module &m, llvm::TargetMachine &tm, const Options &o) {
  if (!o.level)
    return;
  m.getContext().setDiagnosticHandler(std::make_unique<Remarks>(o.remarks));
  llvm::LoopAnalysisManager loops;
  llvm::FunctionAnalysisManager functions;
  llvm::CGSCCAnalysisManager callGraph;
  llvm::ModuleAnalysisManager modules;
  llvm::PipelineTuningOptions tuning;
  // Keep the default LLVM schedule for both established compilation paths.
  if (o.unroll != UnrollPolicy::Default)
    tuning.LoopUnrolling = false;
  // LLVM 18 defaults SLP off for this standalone pipeline. Explicitly
  // enable it only for the opt-in graph experiment.
  if (o.irSLP)
    tuning.SLPVectorization = true;
  llvm::PassBuilder pb(&tm, tuning);
  pb.registerModuleAnalyses(modules);
  pb.registerCGSCCAnalyses(callGraph);
  pb.registerFunctionAnalyses(functions);
  pb.registerLoopAnalyses(loops);
  pb.crossRegisterProxies(loops, functions, callGraph, modules);
  auto level = o.level == 1   ? llvm::OptimizationLevel::O1
               : o.level == 2 ? llvm::OptimizationLevel::O2
                              : llvm::OptimizationLevel::O3;
  auto pipeline = pb.buildPerModuleDefaultPipeline(level);
  // Explore unrolling after the existing vectorization pipeline, not a new
  // Axiom optimization pass. Neither alternative changes the FP contract.
  if (o.unroll == UnrollPolicy::Late)
    pipeline.addPass(llvm::createModuleToFunctionPassAdaptor(
        llvm::LoopUnrollPass(llvm::LoopUnrollOptions(o.level))));
  pipeline.run(m, modules);
  if (o.remarks)
    llvm::StripDebugInfo(m);
}
} // namespace ax

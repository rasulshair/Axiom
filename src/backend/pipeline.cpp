#include "axiom/backend.hpp"
#include <llvm/IR/DiagnosticInfo.h>
#include <llvm/Passes/PassBuilder.h>
#include <llvm/Target/TargetMachine.h>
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
                     << opt->getRemarkName() << ": " << opt->getMsg() << "\n";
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
  llvm::PassBuilder pb(&tm);
  pb.registerModuleAnalyses(modules);
  pb.registerCGSCCAnalyses(callGraph);
  pb.registerFunctionAnalyses(functions);
  pb.registerLoopAnalyses(loops);
  pb.crossRegisterProxies(loops, functions, callGraph, modules);
  auto level = o.level == 1   ? llvm::OptimizationLevel::O1
               : o.level == 2 ? llvm::OptimizationLevel::O2
                              : llvm::OptimizationLevel::O3;
  auto pipeline = pb.buildPerModuleDefaultPipeline(level);
  pipeline.run(m, modules);
}
} // namespace ax

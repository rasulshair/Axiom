#pragma once
#include "axiom/ast.hpp"
namespace llvm {
class Module;
class TargetMachine;
} // namespace llvm
namespace ax {
enum class Output : std::uint8_t { Executable, Object, Assembly, IR };
enum class UnrollPolicy : std::uint8_t { Default, None, Late, LateClean };
struct Options {
  int level = 0;
  UnrollPolicy unroll = UnrollPolicy::Default;
  unsigned parallelWorkers = 0;
  bool noInline = false, unchecked = false, native = false, avx2 = false, remarks = false,
       timing = false, viaIR = false, irDSE = false, irCProp = false, irSLP = false,
       irArrayRSE = false;
  Output emit = Output::Executable;
  std::string input, output;
};
/// Lower all type-checked functions into the configured LLVM module.
bool lower(llvm::Module &m, const Program &program, const Options &opts, Diagnostics &d);
/// Configure LLVM's per-module pipeline at the requested optimization level.
void optimize(llvm::Module &m, llvm::TargetMachine &tm, const Options &o);
/// Verify, optimize and emit the requested artifact, optionally linking the runtime.
bool compile(const Program &p, const Options &opts, Diagnostics &d);
} // namespace ax

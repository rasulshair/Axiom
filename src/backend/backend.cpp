#include "axiom/backend.hpp"
#include <chrono>
#include <filesystem>
#include <llvm/ADT/StringMap.h>
#include <llvm/IR/LegacyPassManager.h>
#include <llvm/IR/Module.h>
#include <llvm/IR/Verifier.h>
#include <llvm/MC/TargetRegistry.h>
#include <llvm/Support/FileSystem.h>
#include <llvm/Support/FileUtilities.h>
#include <llvm/Support/Program.h>
#include <llvm/Support/TargetSelect.h>
#include <llvm/Target/TargetMachine.h>
#include <llvm/TargetParser/Host.h>
#include <llvm/TargetParser/SubtargetFeature.h>
namespace ax {
namespace {
namespace fs = std::filesystem;
using Clock = std::chrono::steady_clock;
bool linkRuntime(llvm::StringRef object, const Options &o, Diagnostics &d, bool parallel) {
  auto exe = llvm::sys::fs::getMainExecutable("axc", nullptr);
  fs::path runtime = fs::path(exe).parent_path() / "libaxiom_rt.a";
  if (!fs::exists(runtime)) {
    d.error({}, "missing runtime next to axc");
    return false;
  }
  fs::path parallelRuntime = runtime.parent_path() / "libaxiom_parallel_rt.a";
  if (parallel && !fs::exists(parallelRuntime)) {
    d.error({}, "missing experimental parallel runtime next to axc; build with "
                "AX_PARALLEL_RUNTIME=ON");
    return false;
  }
  auto compiler = llvm::sys::findProgramByName(AX_LINKER);
  if (!compiler) {
    d.error({}, "cannot find C linker driver");
    return false;
  }
  std::error_code ec;
  const auto output = fs::absolute(o.output, ec);
  if (ec) {
    d.error({}, "cannot resolve native output: " + ec.message());
    return false;
  }
  const auto status = fs::symlink_status(output, ec);
  if (ec && ec != std::errc::no_such_file_or_directory) {
    d.error({}, "cannot inspect native output: " + ec.message());
    return false;
  }
  if (!ec && fs::exists(status) && !fs::is_regular_file(status) &&
      !fs::is_symlink(status)) {
    d.error({}, "native output must be a regular file or a replaceable path");
    return false;
  }
  // A linker may unlink a pre-existing output before it discovers a bad
  // object or archive. Link into a unique sibling and rename only after
  // success (same filesystem). POSIX rename replaces a symlink as a path
  // rather than following it to an unrelated file.
  llvm::SmallString<128> linked;
  const auto pattern = output.parent_path() / ".axiom-link-%%%%%%";
  if (auto error = llvm::sys::fs::createUniqueFile(pattern.native(), linked)) {
    d.error({}, "cannot create temporary executable: " + error.message());
    return false;
  }
  llvm::FileRemover removeLinked(linked);
  llvm::SmallVector<llvm::StringRef, 10> args = {*compiler, object, runtime.native(),
                                                 "-lm",     "-o",   linked};
  if (parallel) {
    args.push_back(parallelRuntime.native());
    args.push_back("-pthread");
  }
#ifdef AX_SANITIZED
  args.push_back("-fsanitize=address,undefined");
#endif
  // Direct process invocation preserves paths with spaces and shell metacharacters.
  if (llvm::sys::ExecuteAndWait(*compiler, args) != 0) {
    d.error({}, "native link failed");
    return false;
  }
  // The linker chooses the runnable owner mode, but a rebuild must never
  // grant group/other access absent from an existing regular executable.
  // Apply the ceiling before publication; never follow the output symlink.
  if (!ec && fs::is_regular_file(status)) {
    constexpr auto owner = fs::perms::owner_all;
    constexpr auto other = fs::perms::group_all | fs::perms::others_all;
    const auto ceiling = owner | (status.permissions() & other);
    fs::permissions(fs::path(linked.c_str()), other & ~ceiling, fs::perm_options::remove,
                    ec);
    if (ec) {
      d.error({}, "cannot restrict native executable permissions: " + ec.message());
      return false;
    }
  }
  if (auto error = llvm::sys::fs::rename(linked, output.native())) {
    d.error({}, "cannot install native executable: " + error.message());
    return false;
  }
  removeLinked.releaseFile();
  return true;
}
bool verify(llvm::Module &m, Diagnostics &d) {
  std::string message;
  llvm::raw_string_ostream stream(message);
  if (!llvm::verifyModule(m, &stream))
    return true;
  d.error({}, "invalid LLVM IR: " + message);
  return false;
}
bool emitContents(llvm::Module &m, llvm::TargetMachine &tm, const Options &o,
                  llvm::raw_pwrite_stream &out, Diagnostics &d) {
  if (o.emit == Output::IR)
    m.print(out, nullptr);
  else {
    llvm::legacy::PassManager codegen;
    auto kind = o.emit == Output::Assembly ? llvm::CodeGenFileType::AssemblyFile
                                           : llvm::CodeGenFileType::ObjectFile;
    if (tm.addPassesToEmitFile(codegen, out, nullptr, kind)) {
      d.error({}, "target cannot emit output");
      return false;
    }
    codegen.run(m);
  }
  return true;
}
bool writeContents(llvm::Module &m, llvm::TargetMachine &tm, const Options &o,
                   llvm::raw_fd_ostream &out, bool close, Diagnostics &d) {
  bool emitted;
  if (o.emit == Output::Object && !close) {
    // Object writers patch earlier offsets (e.g. the ELF header). Stdout
    // may be a pipe, an append descriptor, or positioned after existing
    // bytes. Build the complete object before streaming it at that offset.
    llvm::SmallVector<char, 0> bytes;
    llvm::raw_svector_ostream buffered(bytes);
    emitted = emitContents(m, tm, o, buffered, d);
    if (emitted)
      out.write(bytes.data(), bytes.size());
  } else
    emitted = emitContents(m, tm, o, out, d);
  // Check close errors too, before a named artifact can replace its target.
  if (close)
    out.close();
  else
    out.flush();
  if (out.has_error()) {
    d.error({}, "cannot write output");
    out.clear_error();
    return false;
  }
  return emitted;
}
bool write(llvm::Module &m, llvm::TargetMachine &tm, const Options &o, llvm::StringRef path,
           Diagnostics &d) {
  std::error_code ec;
  llvm::raw_fd_ostream out(path, ec);
  if (ec) {
    d.error({}, "cannot open output: " + ec.message());
    return false;
  }
  return writeContents(m, tm, o, out, path != "-", d);
}
bool writeArtifact(llvm::Module &m, llvm::TargetMachine &tm, const Options &o,
                   Diagnostics &d) {
  if (o.output == "-")
    return write(m, tm, o, o.output, d);
  std::error_code ec;
  auto output = fs::absolute(o.output, ec);
  if (ec) {
    d.error({}, "cannot open output: " + ec.message());
    return false;
  }
  auto status = fs::symlink_status(output, ec);
  if (ec && ec != std::errc::no_such_file_or_directory) {
    d.error({}, "cannot open output: " + ec.message());
    return false;
  }
  if (!ec && fs::exists(status) && !fs::is_regular_file(status) &&
      !fs::is_symlink(status)) {
    d.error({}, "output must be a regular file or a replaceable path");
    return false;
  }
  // Named IR, assembly and object files have the same publication rule as a
  // native executable. Open the exclusive sibling, not a user-controlled
  // symlink or FIFO, and rename only after all writes and close succeed.
  llvm::SmallString<128> temporary;
  int fd = -1;
  const auto pattern = output.parent_path() / ".axiom-artifact-%%%%%%";
  // Do not broaden the permissions of an existing private regular file.
  // The process umask may further restrict the replacement.
  const unsigned mode = !ec && fs::is_regular_file(status)
                            ? static_cast<unsigned>(status.permissions()) & 0777u
                            : 0666u;
  if (auto error = llvm::sys::fs::createUniqueFile(pattern.native(), fd, temporary,
                                                   llvm::sys::fs::OF_None, mode)) {
    d.error({}, "cannot open output: " + error.message());
    return false;
  }
  llvm::FileRemover cleanup(temporary);
  llvm::raw_fd_ostream stream(fd, true);
  if (!writeContents(m, tm, o, stream, true, d))
    return false;
  if (auto error = llvm::sys::fs::rename(temporary, output.native())) {
    d.error({}, "cannot install output: " + error.message());
    return false;
  }
  cleanup.releaseFile();
  return true;
}
} // namespace
bool compile(const Program &p, const Options &o, Diagnostics &d) {
  auto start = Clock::now();
  auto tick = [&](llvm::StringRef phase) {
    auto now = Clock::now();
    if (o.timing)
      llvm::errs()
          << phase << " "
          << std::chrono::duration_cast<std::chrono::nanoseconds>(now - start).count()
          << " ns\n";
    start = now;
  };
  llvm::InitializeNativeTarget();
  llvm::InitializeNativeTargetAsmPrinter();
  auto triple = llvm::sys::getDefaultTargetTriple();
  std::string error;
  auto *target = llvm::TargetRegistry::lookupTarget(triple, error);
  if (!target) {
    d.error({}, error);
    return false;
  }
  llvm::StringRef cpu = "x86-64";
  llvm::SubtargetFeatures features;
  if (o.native) {
    llvm::StringMap<bool> host;
    if (llvm::sys::getHostCPUFeatures(host) && !host.empty()) {
      if (auto name = llvm::sys::getHostCPUName(); !name.empty())
        cpu = name;
      // A guest can expose a CPU model while masking some of its instructions.
      // Apply exclusions last so implied features cannot undo the guest's mask.
      for (bool enabled : {true, false})
        for (const auto &feature : host)
          if (feature.getValue() == enabled)
            features.AddFeature(feature.getKey(), enabled);
    }
  }
  if (o.avx2)
    features.AddFeature("avx2");
  auto speed = static_cast<llvm::CodeGenOptLevel>(o.level);
  std::unique_ptr<llvm::TargetMachine> machine(
      target->createTargetMachine(triple, cpu, features.getString(), llvm::TargetOptions{},
                                  llvm::Reloc::PIC_, std::nullopt, speed));
  if (!machine) {
    d.error({}, "cannot initialize target");
    return false;
  }
  llvm::LLVMContext ctx;
  llvm::Module module(o.input, ctx);
  module.setTargetTriple(triple);
  module.setDataLayout(machine->createDataLayout());
  if (!lower(module, p, o, d))
    return false;
  if (!verify(module, d))
    return false;
  tick("irgen");
  optimize(module, *machine, o);
  if (!verify(module, d))
    return false;
  tick("llvm");
  if (o.emit != Output::Executable) {
    bool ok = writeArtifact(module, *machine, o, d);
    tick("emit");
    return ok;
  }
  llvm::SmallString<128> tmp;
  if (auto ec = llvm::sys::fs::createTemporaryFile("axiom", "o", tmp)) {
    d.error({}, "temporary object: " + ec.message());
    return false;
  }
  llvm::FileRemover remove(tmp);
  if (!write(module, *machine, o, tmp, d))
    return false;
  tick("emit");
  bool ok = linkRuntime(tmp, o, d, module.getFunction("ax_team_create") != nullptr);
  tick("link");
  return ok;
}
} // namespace ax

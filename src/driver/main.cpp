#include "axiom/backend.hpp"
#include "axiom/ir.hpp"
#include "axiom/liveness.hpp"
#include "axiom/opt.hpp"
#include "axiom/parallel.hpp"
#include "axiom/sema.hpp"
#include <array>
#include <cerrno>
#include <charconv>
#include <chrono>
#include <fcntl.h>
#include <filesystem>
#include <iostream>
#include <llvm/ADT/ScopeExit.h>
#include <llvm/Config/llvm-config.h>
#include <optional>
#include <stdexcept>
#include <sys/stat.h>
#include <system_error>
#include <unistd.h>
namespace {
/// Only ordinary regular files are supported as compiler input. Check the
/// opened descriptor too: a path may have changed since the initial lookup.
/// O_NONBLOCK prevents a replaced FIFO from stalling the open.
std::string readSource(const std::string &path) {
  auto readError = [&](const std::error_code &e) {
    return std::runtime_error("cannot read " + path + ": " + e.message());
  };
  auto nonregular = [&] {
    return std::runtime_error("input must be a regular file: " + path);
  };
  std::error_code ec;
  auto status = std::filesystem::status(path, ec);
  if (ec)
    throw readError(ec);
  if (!std::filesystem::is_regular_file(status))
    throw nonregular();
  const int fd = ::open(path.c_str(), O_RDONLY | O_CLOEXEC | O_NONBLOCK);
  if (fd < 0)
    throw readError({errno, std::generic_category()});
  auto close = llvm::make_scope_exit([&] { ::close(fd); });
  struct stat opened {};
  if (::fstat(fd, &opened) != 0)
    throw readError({errno, std::generic_category()});
  if (!S_ISREG(opened.st_mode))
    throw nonregular();
  std::string source;
  std::array<char, 16384> buffer;
  for (;;) {
    auto size = ::read(fd, buffer.data(), buffer.size());
    if (size == 0)
      return source;
    if (size > 0)
      source.append(buffer.data(), static_cast<size_t>(size));
    else if (errno != EINTR)
      throw readError({errno, std::generic_category()});
  }
}

struct Driver {
  ax::Options opts;
  std::string dump;
  bool check = false;
  std::optional<bool> folding, dce;
  /// Reject ambiguous or unsafe output paths before opening files.
  bool parse(int argc, char **argv) {
    for (int i = 1; i < argc; ++i) {
      std::string_view a = argv[i];
      if (a == "-o") {
        if (i + 1 == argc || argv[i + 1][0] == '\0')
          throw std::invalid_argument("expected a nonempty path after -o");
        opts.output = argv[++i];
      } else if (a == "--parallel-workers" || a.starts_with("--parallel-workers=")) {
        const bool separate = a == "--parallel-workers";
        if (opts.parallelWorkers || (separate && i + 1 == argc))
          throw std::invalid_argument("expected one worker count from 1 through 32");
        std::string_view count =
            separate ? std::string_view(argv[++i])
                     : a.substr(std::string_view("--parallel-workers=").size());
        auto [end, error] = std::from_chars(count.data(), count.data() + count.size(),
                                            opts.parallelWorkers);
        if (error != std::errc{} || end != count.data() + count.size() ||
            !opts.parallelWorkers || opts.parallelWorkers > 32)
          throw std::invalid_argument("expected worker count from 1 through 32");
      } else if (a == "--ir-slp") {
        if (opts.irSLP)
          throw std::invalid_argument("duplicate --ir-slp");
        opts.irSLP = true;
      } else if (a.starts_with("--ir-unroll=")) {
        if (opts.unroll != ax::UnrollPolicy::Default)
          throw std::invalid_argument("choose only one --ir-unroll policy");
        if (a == "--ir-unroll=none")
          opts.unroll = ax::UnrollPolicy::None;
        else if (a == "--ir-unroll=late")
          opts.unroll = ax::UnrollPolicy::Late;
        else if (a == "--ir-unroll=late-clean")
          opts.unroll = ax::UnrollPolicy::LateClean;
        else
          throw std::invalid_argument("expected --ir-unroll=none, late or late-clean");
      } else if (a.size() == 3 && a.starts_with("-O") && a[2] >= '0' && a[2] <= '3')
        opts.level = a[2] - '0';
      else if (a == "--dump-tokens" || a == "--dump-ast" || a == "--dump-typed" ||
               a == "--dump-opt" || a == "--dump-ir" || a == "--dump-liveness" ||
               a == "--dump-parallel")
        dump = a;
      else if (a == "--ir-dse")
        opts.irDSE = true;
      else if (a == "--ir-array-rse") {
        if (opts.irArrayRSE)
          throw std::invalid_argument("duplicate --ir-array-rse");
        opts.irArrayRSE = true;
      } else if (a == "--ir-cprop")
        opts.irCProp = true;
      else if (a == "--via-ir")
        opts.viaIR = true;
      else if (a == "--emit-llvm")
        opts.emit = ax::Output::IR;
      else if (a == "--emit-asm")
        opts.emit = ax::Output::Assembly;
      else if (a == "-c")
        opts.emit = ax::Output::Object;
      else if (a == "--time-passes")
        opts.timing = true;
      else if (a == "--unchecked")
        opts.unchecked = true;
      else if (a == "--no-inline")
        opts.noInline = true;
      else if (a == "--remarks")
        opts.remarks = true;
      else if (a == "-mavx2")
        opts.avx2 = true;
      else if (a == "-march=native")
        opts.native = true;
      else if (a == "--fold" || a == "--no-fold")
        folding = a == "--fold";
      else if (a == "--dce" || a == "--no-dce")
        dce = a == "--dce";
      else if (a == "--check")
        check = true;
      else if (!a.starts_with("-") && opts.input.empty())
        opts.input = a;
      else
        return false;
    }
    if (opts.input.empty())
      return false;
    const bool scalarGraph =
        !check &&
        (dump.empty() ? opts.viaIR : dump == "--dump-ir" || dump == "--dump-parallel");
    if (opts.irDSE && !scalarGraph)
      throw std::invalid_argument("--ir-dse requires --dump-ir, --dump-parallel or native "
                                  "compilation with --via-ir");
    if (opts.irCProp && !scalarGraph)
      throw std::invalid_argument("--ir-cprop requires --dump-ir, --dump-parallel or "
                                  "native compilation with --via-ir");
    if (opts.irArrayRSE && (check || (dump.empty() ? !opts.viaIR : dump != "--dump-ir")))
      throw std::invalid_argument(
          "--ir-array-rse requires --dump-ir or native compilation with --via-ir");
    if (opts.irArrayRSE && opts.parallelWorkers)
      throw std::invalid_argument(
          "--ir-array-rse cannot be combined with --parallel-workers");
    if (opts.parallelWorkers && (!opts.viaIR || check || !dump.empty()))
      throw std::invalid_argument(
          "--parallel-workers requires native compilation with --via-ir");
    if (opts.unroll != ax::UnrollPolicy::Default &&
        (!opts.viaIR || !opts.level || check || !dump.empty()))
      throw std::invalid_argument(
          "--ir-unroll requires optimized native compilation with --via-ir");
    if (opts.unroll == ax::UnrollPolicy::LateClean &&
        (opts.level < 2 || opts.parallelWorkers))
      throw std::invalid_argument(
          "--ir-unroll=late-clean requires serial --via-ir compilation at -O2 or -O3");
    if (opts.irSLP && (!opts.viaIR || opts.level < 2 || check || !dump.empty()))
      throw std::invalid_argument(
          "--ir-slp requires native compilation with --via-ir and -O2 or -O3");
    // Checks and dumps stop before code generation and never open an output.
    if (check || !dump.empty())
      return true;
    if (opts.output.empty())
      opts.output = opts.emit == ax::Output::Executable ? "a.out"
                    : opts.emit == ax::Output::Object   ? "a.o"
                                                        : "-";
    // IR, assembly and object streams use stdout rather than a named path.
    // Executable output still names a file, even when its name is "-".
    if (opts.emit != ax::Output::Executable && opts.output == "-")
      return true;
    std::error_code ec;
    if (std::filesystem::equivalent(opts.input, opts.output, ec))
      throw std::invalid_argument("input and output refer to the same file: " + opts.input);
    return true;
  }
  /// Stop on a failed phase so later phases only consume validated data.
  int run() {
    ax::Diagnostics d;
    std::string source = readSource(opts.input);
    auto error = [&] {
      d.render(std::clog, opts.input, source);
      return 1;
    };
    auto start = std::chrono::steady_clock::now();
    auto tick = [&](std::string_view label) {
      auto now = std::chrono::steady_clock::now();
      if (opts.timing)
        std::clog
            << label << " "
            << std::chrono::duration_cast<std::chrono::nanoseconds>(now - start).count()
            << " ns\n";
      start = now;
    };
    auto tokens = ax::lex(source, d);
    tick("lexer");
    if (d.failed())
      return error();
    if (dump == "--dump-tokens") {
      ax::dumpTokens(std::cout, tokens);
      return 0;
    }
    auto p = ax::parse(tokens, d);
    tick("parser");
    if (d.failed())
      return error();
    if (dump == "--dump-ast") {
      ax::dumpAST(std::cout, p);
      return 0;
    }
    ax::analyze(p, d);
    tick("sema");
    if (d.failed())
      return error();
    if (dump == "--dump-parallel") {
      ax::ir::dumpParallel(std::cout, p, d, opts.irDSE, opts.irCProp);
      return d.failed() ? error() : 0;
    }
    if (dump == "--dump-liveness") {
      ax::ir::dumpLiveness(std::cout, p, d);
      return d.failed() ? error() : 0;
    }
    if (dump == "--dump-ir") {
      ax::ir::dump(std::cout, p, d, opts.irDSE, opts.irCProp, opts.irArrayRSE);
      return d.failed() ? error() : 0;
    }
    if (dump == "--dump-typed") {
      ax::dumpAST(std::cout, p);
      return 0;
    }
    if (check)
      return 0;
    if (folding.value_or(opts.level > 0))
      ax::fold(p);
    tick("fold");
    if (dce.value_or(opts.level > 0))
      ax::eliminate(p);
    tick("dce");
    if (dump == "--dump-opt") {
      ax::dumpAST(std::cout, p);
      return 0;
    }
    if (!ax::compile(p, opts, d))
      return error();
    return 0;
  }
};
/// iostream write failures can otherwise be observed only during process
/// shutdown, after a successful exit status has already been chosen.
int finishStdout() {
  std::cout.flush();
  if (!std::cout) {
    std::clog << "axc: cannot write output\n";
    return 1;
  }
  return 0;
}
} // namespace
int main(int argc, char **argv) {
  if (argc == 2 && std::string_view(argv[1]) == "--version") {
    std::cout << "axc " AX_VERSION " (LLVM " LLVM_VERSION_STRING ")\n";
    return finishStdout();
  }
  bool help = argc == 2 && std::string_view(argv[1]) == "--help";
  Driver driver;
  try {
    if (help || !driver.parse(argc, argv)) {
      std::clog
          << "Usage: axc file.ax [-o path] [-O0|-O1|-O2|-O3] [-march=native|-mavx2] "
             "[--remarks] [--no-inline]\n"
             "  --dump-tokens | --dump-ast | --dump-typed | --check\n"
             "  --dump-ir | --dump-liveness | --dump-parallel | --via-ir "
             "(experimental IR)\n  "
             "--parallel-workers N or --parallel-workers=N with --via-ir "
             "(experimental, 1..32)\n  "
             "--ir-unroll=none|late with --via-ir and -O1..3 (experimental)\n  "
             "--ir-unroll=late-clean with serial --via-ir and -O2..3 (experimental)\n  "
             "--ir-slp with --via-ir and -O2..3 (experimental)\n  "
             "--ir-dse | --ir-cprop with --via-ir, --dump-ir or --dump-parallel\n  "
             "--ir-array-rse with --via-ir or --dump-ir\n  "
             "--dump-opt | "
             "--[no-]fold | "
             "--[no-]dce\n  --emit-llvm | --emit-asm | "
             "-c | --time-passes | --unchecked\n";
      return help ? 0 : 1;
    }
    const int status = driver.run();
    return status == 0 && !driver.dump.empty() ? finishStdout() : status;
  } catch (const std::exception &e) {
    std::clog << "axc: " << e.what() << '\n';
    return 1;
  }
}

#pragma once
#include "axiom/constants.hpp"
#include "flow_oracle.hpp"
#include <bit>
#include <limits>

namespace ax::test {
enum class Stop { Returned, Trap, Budget };
struct Execution {
  Stop stop = Stop::Budget;
  int64_t value = 0;
  unsigned line = 0, column = 0;
  bool bounds = false;
  int64_t index = 0;
  uint64_t extent = 0;
  std::vector<std::string> output;
  std::vector<size_t> blocks;
  bool operator==(const Execution &) const = default;
};

inline ir::Function graphFor(const std::string &source) {
  Diagnostics d;
  auto p = parse(lex(source, d), d);
  if (d.failed())
    std::abort();
  analyze(p, d);
  if (d.failed() || p.size() != 1 || !p.front().params.empty())
    std::abort();
  auto fn = ir::lower(p.front(), d);
  if (!fn || d.failed())
    std::abort();
  return *fn;
}

inline std::string floatTrace(uint64_t bits) { return "f64:" + std::to_string(bits); }

// Test-only interpreter for bounded, no-parameter graphs. Values hold
// bits, not C++ signed arithmetic. Block-entry fuel is invariant under DSE
// because the passes preserve control-flow edges (even on a nonterminating path).
inline Execution execute(const ir::Function &fn, size_t fuel = 128) {
  using ir::Op;
  std::vector<std::optional<uint64_t>> value(fn.code.size()), storage(fn.code.size());
  std::vector<std::optional<std::vector<uint64_t>>> arrays(fn.code.size());
  uint64_t incoming = 0;
  size_t block = 0;
  Execution result;
  auto signedValue = [](uint64_t bits) { return std::bit_cast<int64_t>(bits); };
  while (fuel--) {
    result.blocks.push_back(block);
    const auto end = block + 1 < fn.starts.size() ? fn.starts[block + 1] : fn.code.size();
    for (size_t i = fn.starts[block]; i < end; ++i) {
      const auto &inst = fn.code[i];
      auto arg = [&](size_t n) { return value.at(inst.operands.at(n)).value(); };
      auto element = [&]() -> uint64_t & {
        const auto ref = inst.operands[0];
        const auto shape = fn.code.at(ref).type;
        const auto offset = shape.cols ? arg(1) * shape.cols + arg(2) : arg(1);
        return arrays.at(ref).value().at(offset);
      };
      auto &out = value[i];
      if (inst.type == F64 && inst.op != Op::Constant && inst.op != Op::Slot &&
          inst.op != Op::Load && inst.op != Op::Negate && inst.op != Op::ArrayLoad &&
          inst.op != Op::ToF64)
        std::abort();
      switch (inst.op) {
      case Op::Constant:
        if (inst.type == F64)
          out = std::bit_cast<uint64_t>(std::stod(inst.literal));
        else
          out = inst.type == Bool ? uint64_t(inst.literal == "true")
                                  : uint64_t(std::stoll(inst.literal));
        break;
      case Op::Slot:
        storage[i] = arg(0);
        break;
      case Op::Load:
        out = storage.at(inst.operands[0]).value();
        break;
      case Op::Store:
        storage.at(inst.operands[0]) = arg(1);
        break;
      case Op::Negate:
        out = inst.type == F64 ? arg(0) ^ (uint64_t{1} << 63) : uint64_t{0} - arg(0);
        break;
      case Op::Not:
        out = !arg(0);
        break;
      case Op::Add:
        out = arg(0) + arg(1);
        break;
      case Op::Sub:
        out = arg(0) - arg(1);
        break;
      case Op::Mul:
        out = arg(0) * arg(1);
        break;
      case Op::Div:
      case Op::Rem: {
        const auto a = signedValue(arg(0)), b = signedValue(arg(1));
        if (b == 0 || (a == std::numeric_limits<int64_t>::min() && b == -1)) {
          result.stop = Stop::Trap;
          result.line = inst.loc.line;
          result.column = inst.loc.column;
          return result;
        }
        out = uint64_t(inst.op == Op::Div ? a / b : a % b);
        break;
      }
      case Op::Equal:
        out = arg(0) == arg(1);
        break;
      case Op::NotEqual:
        out = arg(0) != arg(1);
        break;
      case Op::Less:
        out = signedValue(arg(0)) < signedValue(arg(1));
        break;
      case Op::Greater:
        out = signedValue(arg(0)) > signedValue(arg(1));
        break;
      case Op::LessEqual:
        out = signedValue(arg(0)) <= signedValue(arg(1));
        break;
      case Op::GreaterEqual:
        out = signedValue(arg(0)) >= signedValue(arg(1));
        break;
      case Op::Branch:
        block = inst.targets.at(arg(0) ? 0 : 1);
        break;
      case Op::Jump:
        incoming = arg(0);
        block = inst.targets.at(0);
        break;
      case Op::Join:
        out = incoming;
        break;
      case Op::Goto:
      case Op::Back:
        block = inst.targets.at(0);
        break;
      case Op::Print: {
        const auto type = fn.code[inst.operands[0]].type;
        result.output.push_back(type == F64    ? floatTrace(arg(0))
                                : type == Bool ? (arg(0) ? "true" : "false")
                                               : std::to_string(signedValue(arg(0))));
        break;
      }
      case Op::Return:
        for (const auto &array : arrays)
          if (array)
            std::abort();
        result.stop = Stop::Returned;
        result.value = signedValue(arg(0));
        return result;
      case Op::Param:
      case Op::Call:
      case Op::CallVoid:
      case Op::Sqrt:
      case Op::Abs:
      case Op::Min:
      case Op::Max:
      case Op::Clock:
        std::abort();
      case Op::ArrayLocal:
        if (arrays[i] || inst.type.count() > 8193)
          std::abort();
        arrays[i].emplace(inst.type.count(), 0);
        break;
      case Op::ArrayEnd:
        if (!arrays.at(inst.operands[0]))
          std::abort();
        arrays.at(inst.operands[0]).reset();
        break;
      case Op::CheckIndex: {
        auto shape = fn.code.at(inst.operands[0]).type;
        auto extent = inst.dimension ? shape.cols : shape.rows;
        const auto idx = signedValue(arg(1));
        if (idx < 0 || uint64_t(idx) >= extent) {
          result.stop = Stop::Trap;
          result.bounds = true;
          result.index = idx;
          result.extent = extent;
          result.line = inst.loc.line;
          result.column = inst.loc.column;
          return result;
        }
        out = arg(1);
        break;
      }
      case Op::ArrayLoad:
        out = element();
        break;
      case Op::ArrayStore:
        element() = arg(inst.operands.size() - 1);
        break;
      case Op::ToF64:
        out = std::bit_cast<uint64_t>(double(signedValue(arg(0))));
        break;
      }
    }
  }
  return result;
}

inline Execution checkExecution(const std::string &source, size_t fuel = 128) {
  const auto graph = graphFor(source);
  const auto expected = execute(graph, fuel);
  // Also compare the two transformations in combination, in compiler order.
  for (unsigned mode = 1; mode < 4; ++mode) {
    auto candidate = graph;
    Diagnostics d;
    if ((mode & 1) && !ir::propagateConstants(candidate, d))
      std::abort();
    if ((mode & 2) && !ir::eliminateDeadStores(candidate, d))
      std::abort();
    if (!ir::verify(candidate, d) || d.failed() || execute(candidate, fuel) != expected)
      std::abort();
  }
  return expected;
}

inline void checkGeneratedExecution(std::span<const uint8_t> input) {
  // Retain the liveness generator's first sixteen statements as a prefix.
  // The extended generator adds signed overflow, comparisons and Boolean slots.
  constexpr const char *extra[] = {"x=x*9223372036854775807;",
                                   "y=-x;",
                                   "x=x-7;",
                                   "print(x%(-3));",
                                   "print(x>=y);",
                                   "print(x<=y);",
                                   "print(x!=y);",
                                   "print(!(x==0));",
                                   "let mut b=x<y; b=!b; if b {y=0;} else {x=0;}",
                                   "while x<0 {x=x+1; if x==-3 {return y;}}",
                                   "if y!=0 && (x>=y || x/y==0) {print(y);}",
                                   "if x==0 {x=1;} y=y%x;",
                                   "x=-9223372036854775808;",
                                   "if x==-9223372036854775808 {y=x/-1;}",
                                   "if y>0 {let mut x=3; x=x+y; print(x);}",
                                   "print(x); return y;"};
  std::string source = "fn main()->i64 {let mut x=1; let mut y=2;";
  for (uint8_t byte : input) {
    unsigned choice = byte % 32;
    // Scope Boolean declarations and keep statements after early returns
    // structurally reachable. Constant branch simplification is not under test.
    source += "if true {";
    source += choice < 16 ? flowStatement(byte) : extra[choice - 16];
    source += "}";
  }
  checkExecution(source + "return 0;}");
}
} // namespace ax::test

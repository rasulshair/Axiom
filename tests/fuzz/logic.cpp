// Generate well-typed programs so mutations reach the control-flow verifier.
#include "axiom/ir.hpp"
#include "axiom/sema.hpp"
#include <cstdlib>
#include <span>
#include <string>
#include <vector>
namespace {
struct Expr {
  std::string source;
  bool result;
};
Expr generate(std::span<const uint8_t> &bytes, unsigned depth) {
  if (bytes.empty() || depth == 0)
    return {"false", false};
  auto op = bytes.front() % 7;
  bytes = bytes.subspan(1);
  if (op == 0)
    return {"false", false};
  if (op == 1)
    return {"true", true};
  if (op == 2)
    return {"(false && 1 / 0 == 0)", false};
  if (op == 3)
    return {"(true || 1 / 0 == 0)", true};
  auto left = generate(bytes, depth - 1);
  if (op == 4)
    return {"!(" + left.source + ")", !left.result};
  auto right = generate(bytes, depth - 1);
  if (op == 5)
    return {"(" + left.source + " && " + right.source + ")", left.result && right.result};
  return {"(" + left.source + " || " + right.source + ")", left.result || right.result};
}

// Only constants, negation, branches and returns should be reachable. An
// executed division means lowering exposed a deliberately skipped trap.
bool follow(const ax::ir::Function &fn) {
  using ax::ir::Op;
  std::vector<uint8_t> values(fn.code.size());
  bool incoming = false;
  size_t pc = 0;
  for (size_t steps = 0; steps < fn.code.size(); ++steps) {
    const auto &inst = fn.code.at(pc);
    auto operand = [&] { return values.at(inst.operands.at(0)) != 0; };
    switch (inst.op) {
    case Op::Constant:
      values[pc] = inst.literal == "true" || inst.literal == "1";
      break;
    case Op::Not:
      values[pc] = !operand();
      break;
    case Op::Branch:
      pc = fn.starts.at(inst.targets.at(operand() ? 0 : 1));
      continue;
    case Op::Jump:
      incoming = operand();
      pc = fn.starts.at(inst.targets.at(0));
      continue;
    case Op::Goto:
      pc = fn.starts.at(inst.targets.at(0));
      continue;
    case Op::Join:
      values[pc] = incoming;
      break;
    case Op::Return:
      return operand();
    default:
      std::abort();
    }
    ++pc;
  }
  std::abort();
}
} // namespace

extern "C" int LLVMFuzzerTestOneInput(const uint8_t *data, size_t size) {
  if (size > 128)
    return 0;
  std::span<const uint8_t> bytes(data, size);
  auto cond = generate(bytes, 8);
  auto source = "fn main() -> i64 { if " + cond.source + " { return 1; } return 0; }";
  ax::Diagnostics d;
  auto program = ax::parse(ax::lex(source, d), d);
  if (d.failed())
    std::abort();
  ax::analyze(program, d);
  if (d.failed())
    std::abort();
  auto fn = ax::ir::lower(program.front(), d);
  if (!fn || d.failed() || follow(*fn) != cond.result)
    std::abort();
  return 0;
}

#pragma once
#include "axiom/liveness.hpp"
#include "axiom/sema.hpp"
#include <cstdlib>
#include <span>
#include <string>

namespace ax::test {
inline const char *flowStatement(uint8_t code) {
  constexpr const char *statements[] = {"x=0;",
                                        "y=x;",
                                        "x=y+1;",
                                        "print(x);",
                                        "print(y);",
                                        "y=2%x;",
                                        "if x<y {x=y;} else {y=x;}",
                                        "if y==1 {print(x);} else {x=4;}",
                                        "while x<y {print(x); x=x+1;}",
                                        "for i in 0..y {y=x; x=i;}",
                                        "if x==1 {return y;}",
                                        "if y!=0 && x/y>1 {x=0;}",
                                        "for j in 0..2 {let mut x=y; x=j; print(x);}",
                                        "while y>0 {y=y-1; if x==0 {return y;} x=y;}",
                                        "if x<0 {x=1;} else {x=2;}",
                                        "x=1/0;"};
  return statements[code % std::size(statements)];
}

// Small, well-typed programs. The flow target analyzes the graph without executing it.
inline std::string flowProgram(std::span<const uint8_t> bytes) {
  std::string src = "fn main()->i64 {let mut x=1; let mut y=2;";
  for (auto value : bytes)
    src += flowStatement(value);
  return src + "return 0;}";
}

// Starting at one instruction, can any path read the current slot contents
// before overwriting them? Repeating a visited instruction adds no new path.
inline bool reachesRead(const ir::Function &fn, size_t index, size_t slot) {
  using ir::Op;
  std::vector<size_t> work{index};
  std::vector<bool> visited(fn.code.size());
  while (!work.empty()) {
    const auto i = work.back();
    work.pop_back();
    if (visited.at(i))
      continue;
    visited[i] = true;
    const auto &inst = fn.code[i];
    if (inst.op == Op::Load && inst.operands[0] == slot)
      return true;
    if (i == slot || (inst.op == Op::Store && inst.operands[0] == slot) ||
        inst.op == Op::Return)
      continue;
    if (inst.targets.empty())
      work.push_back(i + 1);
    for (auto target : inst.targets)
      work.push_back(fn.starts.at(target));
  }
  return false;
}

inline void checkFlow(std::span<const uint8_t> bytes) {
  using ir::Op;
  auto source = flowProgram(bytes);
  Diagnostics d;
  auto p = parse(lex(source, d), d);
  if (d.failed())
    std::abort();
  analyze(p, d);
  if (d.failed())
    std::abort();
  auto fn = ir::lower(p.front(), d);
  if (!fn)
    std::abort();
  auto facts = ir::liveness(*fn, d);
  if (!facts)
    std::abort();

  ir::Ids dead;
  std::vector<size_t> slots;
  for (size_t i = 0; i < fn->code.size(); ++i) {
    const auto &inst = fn->code[i];
    if (inst.op == Op::Slot)
      slots.push_back(i);
    if (inst.op == Op::Store && !reachesRead(*fn, i + 1, inst.operands[0]))
      dead.insert(i);
  }
  if (facts->deadStores != dead)
    std::abort();
  for (size_t block = 0; block < fn->starts.size(); ++block) {
    const auto end =
        block + 1 < fn->starts.size() ? fn->starts[block + 1] : fn->code.size();
    for (auto slot : slots) {
      if (facts->in[block].contains(slot) != reachesRead(*fn, fn->starts[block], slot) ||
          facts->out[block].contains(slot) != reachesRead(*fn, end - 1, slot))
        std::abort();
    }
  }
  auto rewritten = *fn;
  if (!ir::eliminateDeadStores(rewritten, d) || !ir::verify(rewritten, d))
    std::abort();
  size_t next = 0;
  for (size_t i = 0; i < fn->code.size(); ++i) {
    if (dead.contains(i))
      continue;
    const auto &before = fn->code[i];
    const auto &after = rewritten.code.at(next++);
    if (before.op != after.op || before.type != after.type ||
        before.loc.line != after.loc.line || before.loc.column != after.loc.column ||
        before.literal != after.literal || before.targets != after.targets ||
        before.writable != after.writable || before.dimension != after.dimension ||
        before.operands.size() != after.operands.size())
      std::abort();
    for (size_t j = 0; j < before.operands.size(); ++j) {
      auto id = before.operands[j];
      if (after.operands[j] !=
          id - static_cast<size_t>(std::distance(dead.begin(), dead.lower_bound(id))))
        std::abort();
    }
  }
  if (next != rewritten.code.size() || d.failed())
    std::abort();
}
} // namespace ax::test

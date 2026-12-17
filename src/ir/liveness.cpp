#include "axiom/liveness.hpp"
#include <sstream>

namespace ax::ir {
namespace {
// Walk a block backwards. Never discard the computation feeding a dead store.
void transfer(const Function &fn, size_t block, Ids &live, Ids *dead) {
  auto end = block + 1 < fn.starts.size() ? fn.starts[block + 1] : fn.code.size();
  for (size_t i = end; i > fn.starts[block];) {
    const auto &inst = fn.code[--i];
    if (inst.op == Op::Load)
      live.insert(inst.operands[0]);
    if (inst.op == Op::Store) {
      const auto slot = inst.operands[0];
      if (!live.erase(slot) && dead)
        dead->insert(i);
    }
    if (inst.op == Op::Slot)
      live.erase(i);
  }
}
void list(std::ostream &out, const Ids &ids) {
  out << '{';
  bool first = true;
  for (auto id : ids) {
    if (!first)
      out << ',';
    out << '%' << id;
    first = false;
  }
  out << '}';
}
} // namespace

std::optional<Liveness> liveness(const Function &fn, Diagnostics &d) {
  if (!verify(fn, d))
    return {};
  Liveness result;
  auto count = fn.starts.size();
  result.in.resize(count);
  result.out.resize(count);
  std::vector<std::vector<size_t>> predecessors(count);
  std::vector<size_t> work;
  std::vector<bool> queued(count, true);
  auto successors = [&](size_t block) -> const auto & {
    auto end = block + 1 < count ? fn.starts[block + 1] : fn.code.size();
    return fn.code[end - 1].targets;
  };
  for (size_t block = 0; block < count; ++block) {
    work.push_back(block);
    for (auto target : successors(block))
      predecessors[target].push_back(block);
  }
  while (!work.empty()) {
    auto block = work.back();
    work.pop_back();
    queued[block] = false;
    auto &out = result.out[block];
    // Facts only grow. A read on either path makes the old value necessary.
    for (auto target : successors(block))
      out.insert(result.in[target].begin(), result.in[target].end());
    auto live = out;
    transfer(fn, block, live, nullptr);
    if (result.in[block] == live)
      continue;
    result.in[block] = std::move(live);
    for (auto pred : predecessors[block]) {
      if (!queued[pred]) {
        queued[pred] = true;
        work.push_back(pred);
      }
    }
  }
  // Only classify stores after loop-carried reads have propagated.
  for (size_t block = 0; block < count; ++block) {
    auto live = result.out[block];
    transfer(fn, block, live, &result.deadStores);
  }
  for (size_t i = 0; i < fn.code.size(); ++i) {
    const auto &inst = fn.code[i];
    if (inst.op == Op::Print)
      result.prints.insert(i);
    if (inst.op == Op::Call || inst.op == Op::CallVoid || inst.op == Op::Clock) {
      result.calls.insert(i);
      result.mayTrap.insert(i); // The clock runtime can fail and exit.
    }
    if (inst.op == Op::CheckIndex || inst.op == Op::ArrayLocal ||
        ((inst.op == Op::Div || inst.op == Op::Rem) && inst.type == I64))
      result.mayTrap.insert(i);
  }
  return result;
}

bool eliminateDeadStores(Function &fn, Diagnostics &d) {
  auto facts = liveness(fn, d);
  if (!facts)
    return false;
  if (facts->deadStores.empty())
    return true;
  // Stores define no values. Only positions change, never block IDs.
  Function next{fn.name, fn.result, fn.loc, {}, fn.starts};
  next.code.reserve(fn.code.size() - facts->deadStores.size());
  std::vector<size_t> remap(fn.code.size());
  for (size_t i = 0; i < fn.code.size(); ++i) {
    // A deleted first instruction moves its block start to the next survivor.
    remap[i] = next.code.size();
    if (facts->deadStores.contains(i))
      continue;
    auto &inst = next.code.emplace_back(fn.code[i]);
    for (auto &id : inst.operands)
      id = remap[id];
  }
  for (auto &start : next.starts)
    start = remap[start];
  if (!verify(next, d))
    return false;
  fn = std::move(next);
  return true;
}

void dumpLiveness(std::ostream &out, const Program &program, Diagnostics &d) {
  std::ostringstream text;
  auto functions = lower(program, d);
  if (!functions)
    return;
  for (const auto &fn : *functions) {
    auto facts = liveness(fn, d);
    if (!facts)
      return;
    text << "fn " << fn.name << '\n';
    for (size_t i = 0; i < fn.starts.size(); ++i) {
      text << "bb" << i << " in=";
      list(text, facts->in[i]);
      text << " out=";
      list(text, facts->out[i]);
      text << '\n';
    }
    text << "dead stores=";
    list(text, facts->deadStores);
    text << "\nmay trap=";
    list(text, facts->mayTrap);
    text << "\nprints=";
    list(text, facts->prints);
    text << '\n';
    if (!facts->calls.empty()) {
      text << "calls=";
      list(text, facts->calls);
      text << '\n';
    }
  }
  out << text.str();
}
} // namespace ax::ir

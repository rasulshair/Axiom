#include "axiom/constants.hpp"
#include <map>

namespace ax::ir {
namespace {
// Each entry describes the exact spelling of a known scalar value or slot.
// No entry means unknown. Text equality is conservative and keeps signed zero
// distinct without relying on the host's floating-point equality.
using Facts = std::map<size_t, std::string>;
const std::string *value(const Function &fn, const Facts &facts, size_t id) {
  if (fn.code[id].op == Op::Constant)
    return &fn.code[id].literal;
  auto it = facts.find(id);
  return it == facts.end() ? nullptr : &it->second;
}
void assign(Facts &facts, size_t id, const std::string *known) {
  if (known)
    facts[id] = *known;
  else
    facts.erase(id);
}
void step(const Function &fn, Facts &facts, size_t i) {
  const auto &inst = fn.code[i];
  switch (inst.op) {
  case Op::Slot:
  case Op::Load:
    assign(facts, i, value(fn, facts, inst.operands[0]));
    break;
  case Op::Store:
    assign(facts, inst.operands[0], value(fn, facts, inst.operands[1]));
    break;
  case Op::Negate:
    // Only exact sign changes of finite floating-point literals. Leave
    // arithmetic, integer wraparound and all possible traps to other passes.
    if (inst.type == F64) {
      if (const auto *v = value(fn, facts, inst.operands[0])) {
        facts[i] = v->starts_with('-') ? v->substr(1) : "-" + *v;
        break;
      }
    }
    facts.erase(i);
    break;
  case Op::Not:
    if (const auto *v = value(fn, facts, inst.operands[0]))
      facts[i] = *v == "true" ? "false" : "true";
    else
      facts.erase(i);
    break;
  default:
    break;
  }
}
size_t end(const Function &fn, size_t block) {
  return block + 1 < fn.starts.size() ? fn.starts[block + 1] : fn.code.size();
}
// A previously unvisited predecessor contributes no constraint. Once visited,
// merging another path can only remove information: agreement is mandatory.
bool intersect(std::optional<Facts> &entry, const Facts &out) {
  if (!entry) {
    entry = out;
    return true;
  }
  bool changed = false;
  for (auto it = entry->begin(); it != entry->end();) {
    auto incoming = out.find(it->first);
    if (incoming == out.end() || incoming->second != it->second) {
      it = entry->erase(it);
      changed = true;
    } else {
      ++it;
    }
  }
  return changed;
}
} // namespace

bool propagateConstants(Function &fn, Diagnostics &d) {
  if (!verify(fn, d))
    return false;
  const auto count = fn.starts.size();
  std::vector<std::optional<Facts>> in(count);
  in[0] = Facts{};
  std::vector<size_t> work{0};
  std::vector<bool> queued(count);
  queued[0] = true;
  while (!work.empty()) {
    const auto block = work.back();
    work.pop_back();
    queued[block] = false;
    auto facts = in[block].value();
    auto tail = end(fn, block);
    for (size_t i = fn.starts[block]; i < tail; ++i)
      step(fn, facts, i);
    // Follow both branch arms and every back edge. Never assume a loop
    // executes, or that a value from its first iteration remains unchanged.
    for (auto target : fn.code[tail - 1].targets)
      if (intersect(in[target], facts) && !queued[target]) {
        queued[target] = true;
        work.push_back(target);
      }
  }

  // Apply replacements only after convergence, preserving instruction IDs,
  // source locations, arithmetic, control flow and observable effects.
  auto next = fn;
  for (size_t block = 0; block < count; ++block) {
    auto facts = in[block].value();
    for (size_t i = fn.starts[block]; i < end(fn, block); ++i) {
      step(fn, facts, i);
      if (fn.code[i].op == Op::Load) {
        auto known = facts.find(i);
        if (known != facts.end()) {
          next.code[i].op = Op::Constant;
          next.code[i].operands.clear();
          next.code[i].literal = known->second;
        }
      }
    }
  }
  if (!verify(next, d))
    return false;
  fn = std::move(next);
  return true;
}
} // namespace ax::ir

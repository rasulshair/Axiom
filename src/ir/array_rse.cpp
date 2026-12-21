#include "axiom/array_rse.hpp"
#include <charconv>
#include <map>

namespace ax::ir {
namespace {
size_t end(const Function &fn, size_t b) {
  return b + 1 < fn.starts.size() ? fn.starts[b + 1] : fn.code.size();
}
std::optional<int64_t> integer(std::string_view literal) {
  int64_t n = 0;
  auto result = std::from_chars(literal.data(), literal.data() + literal.size(), n);
  if (result.ec != std::errc{} || result.ptr != literal.data() + literal.size())
    return {};
  return n;
}
std::optional<int64_t> constant(const Function &fn, size_t id) {
  auto &inst = fn.code[id];
  return inst.op == Op::Constant && inst.type == I64 ? integer(inst.literal) : std::nullopt;
}
constexpr int64_t exactDouble = INT64_C(1) << 53;
enum class Kind : uint8_t {
  Integer,
  IntegerSnapshot,
  FloatLiteral,
  FloatSnapshot,
  ConvertedSnapshot
};
struct Fact {
  Kind kind;
  std::string key;
  bool operator==(const Fact &) const = default;
  std::optional<int64_t> number() const {
    return kind == Kind::Integer ? integer(key) : std::nullopt;
  }
};
Fact integerFact(int64_t n) { return {Kind::Integer, std::to_string(n)}; }
// Canonicalize only exact integer-valued spellings, not decimal floats
// that would require a host-dependent rounding comparison. Keep -0 distinct.
std::string floatLiteral(std::string spelling) {
  auto shortened = spelling;
  if (shortened.ends_with(".0"))
    shortened.resize(shortened.size() - 2);
  if (auto n = integer(shortened); n && *n >= -exactDouble && *n <= exactDouble)
    return *n == 0 && spelling.starts_with('-') ? "-0" : std::to_string(*n);
  return spelling;
}

// Evaluate a small expression at one known induction value, or compare
// opaque SSA snapshots defined before the loop. No mutable slot facts,
// floating arithmetic, arbitrary calls or algebraic reassociation.
struct Evaluator {
  const Function &fn;
  size_t header, index;
  std::optional<int64_t> iteration;
  unsigned budget = 128;

  std::optional<Fact> eval(size_t id) {
    if (!budget)
      return {};
    --budget;
    auto &inst = fn.code[id];
    if (id == index && iteration)
      return integerFact(*iteration);
    if (inst.op == Op::Constant) {
      if (inst.type == I64) {
        if (auto n = integer(inst.literal))
          return integerFact(*n);
        return {};
      }
      if (inst.type == F64)
        return Fact{Kind::FloatLiteral, floatLiteral(inst.literal)};
    }
    if (inst.op == Op::ToF64) {
      auto arg = eval(inst.operands[0]);
      if (arg) {
        if (auto n = arg->number(); n && *n >= -exactDouble && *n <= exactDouble)
          return Fact{Kind::FloatLiteral, std::to_string(*n)};
        if (arg->kind == Kind::IntegerSnapshot)
          return Fact{Kind::ConvertedSnapshot, arg->key};
      }
    }
    if (inst.op == Op::Negate && inst.type == F64) {
      auto arg = eval(inst.operands[0]);
      if (arg && arg->kind == Kind::FloatLiteral)
        return Fact{Kind::FloatLiteral,
                    arg->key.starts_with('-') ? arg->key.substr(1) : "-" + arg->key};
    }
    if (inst.type == I64 && (inst.op == Op::Add || inst.op == Op::Sub ||
                             inst.op == Op::Mul || inst.op == Op::Rem)) {
      auto lhs = eval(inst.operands[0]);
      auto rhs = eval(inst.operands[1]);
      if (lhs && rhs) {
        auto l = lhs->number(), r = rhs->number();
        // No overflow assumption is necessary for these exact identities.
        if ((inst.op == Op::Add || inst.op == Op::Sub) && r == 0)
          return lhs;
        if (inst.op == Op::Add && l == 0)
          return rhs;
        if (l && r) {
          int64_t result = 0;
          switch (inst.op) {
          case Op::Add:
            if (!__builtin_add_overflow(*l, *r, &result))
              return integerFact(result);
            break;
          case Op::Sub:
            if (!__builtin_sub_overflow(*l, *r, &result))
              return integerFact(result);
            break;
          case Op::Mul:
            if (!__builtin_mul_overflow(*l, *r, &result))
              return integerFact(result);
            break;
          case Op::Rem:
            if (*r && !(*l == INT64_MIN && *r == -1))
              return integerFact(*l % *r);
            break;
          default:
            break;
          }
        }
      }
    }
    // Verified dominance and SSA snapshot semantics guarantee that an
    // earlier scalar result read in both regions denotes the same value.
    // Never use the storage slot itself as such a result.
    if (id < header && inst.op != Op::Slot) {
      if (inst.type == I64)
        return Fact{Kind::IntegerSnapshot, std::to_string(id)};
      if (inst.type == F64)
        return Fact{Kind::FloatSnapshot, std::to_string(id)};
    }
    return {};
  }
};

struct Loop {
  size_t header, index, exit;
  int64_t low, high;
  std::map<size_t, size_t> value; // owned array -> initializing value instruction
};

// Require the exact three-block counted-loop shape. In particular, a
// nonempty constant half-open range and a sole unit increment ensure
// each element in the range is initialized on all paths reaching exit.
std::optional<Loop> match(const Function &fn, size_t h,
                          const std::vector<std::set<size_t>> &pred) {
  auto start = fn.starts[h], tail = end(fn, h);
  if (tail - start != 3 || fn.code[start].op != Op::Load || fn.code[start].type != I64 ||
      fn.code[start + 1].op != Op::Less || fn.code[tail - 1].op != Op::Branch)
    return {};
  auto slot = fn.code[start].operands[0];
  auto &less = fn.code[start + 1];
  auto &branch = fn.code[tail - 1];
  if (less.operands[0] != start || branch.operands[0] != start + 1)
    return {};
  auto body = branch.targets[0], exit = branch.targets[1];
  if (body != h + 1 || exit != body + 1 || pred[h].size() != 2 ||
      pred[body] != std::set<size_t>{h} || pred[exit] != std::set<size_t>{h})
    return {};
  auto pre = *pred[h].begin();
  if (pre >= h || pred[h] != std::set<size_t>{pre, body})
    return {};
  auto preEnd = end(fn, pre);
  if (preEnd - fn.starts[pre] < 2 || slot != preEnd - 2 ||
      fn.code[preEnd - 1].op != Op::Goto ||
      fn.code[preEnd - 1].targets != std::vector<size_t>{h})
    return {};
  auto low = constant(fn, fn.code[slot].operands[0]);
  auto high = constant(fn, less.operands[1]);
  if (!low || !high || *low < 0 || *high <= *low)
    return {};
  auto bodyEnd = end(fn, body);
  if (bodyEnd - fn.starts[body] < 4)
    return {};
  auto one = bodyEnd - 4, increment = bodyEnd - 3;
  if (constant(fn, one) != 1 || fn.code[increment].op != Op::Add ||
      fn.code[increment].operands != std::vector<size_t>{start, one} ||
      fn.code[bodyEnd - 2].op != Op::Store ||
      fn.code[bodyEnd - 2].operands != std::vector<size_t>{slot, increment} ||
      fn.code[bodyEnd - 1].op != Op::Back ||
      fn.code[bodyEnd - 1].targets != std::vector<size_t>{h})
    return {};
  Loop loop{start, start, exit, *low, *high, {}};
  for (size_t i = fn.starts[body]; i < one; ++i) {
    auto &inst = fn.code[i];
    if (inst.op == Op::Call || inst.op == Op::CallVoid || inst.op == Op::Clock ||
        inst.op == Op::Print || inst.op == Op::Store || inst.op == Op::Slot ||
        inst.op == Op::ArrayLocal || inst.op == Op::ArrayEnd)
      return {};
    if (inst.op != Op::ArrayStore)
      continue;
    auto ref = inst.operands[0];
    auto &array = fn.code[ref];
    if (array.op != Op::ArrayLocal || array.type.cols || ref >= start ||
        uint64_t(*high) > array.type.rows ||
        fn.code[inst.operands[1]].operands[1] != start ||
        !loop.value.emplace(ref, inst.operands.back()).second)
      return {};
  }
  return loop;
}
} // namespace

std::optional<std::set<size_t>> redundantArrayStores(const Function &fn, Diagnostics &d) {
  if (!verify(fn, d))
    return {};
  std::set<size_t> redundant;
  std::vector<std::set<size_t>> pred(fn.starts.size());
  for (size_t block = 0; block < fn.starts.size(); ++block)
    for (auto target : fn.code[end(fn, block) - 1].targets)
      pred[target].insert(block);
  for (size_t h = 1; h + 2 < fn.starts.size(); ++h) {
    auto matched = match(fn, h, pred);
    if (!matched.has_value())
      continue;
    auto loop = std::move(matched).value();
    for (size_t i = fn.starts[loop.exit]; i < end(fn, loop.exit); ++i) {
      auto &inst = fn.code[i];
      if (inst.op == Op::Call || inst.op == Op::CallVoid)
        break; // Unknown interprocedural effects.
      if (inst.op == Op::ArrayEnd) {
        loop.value.erase(inst.operands[0]);
        continue;
      }
      if (inst.op != Op::ArrayStore)
        continue;
      auto ref = inst.operands[0];
      auto found = loop.value.find(ref);
      if (found == loop.value.end())
        continue;
      auto valueID = found->second;
      loop.value.erase(found); // A later write is not covered by this proof.
      auto idx = constant(fn, fn.code[inst.operands[1]].operands[1]);
      if (!idx || *idx < loop.low || *idx >= loop.high)
        continue;
      auto prior = Evaluator{fn, loop.header, loop.index, idx}.eval(valueID);
      auto next =
          Evaluator{fn, loop.header, loop.index, std::nullopt}.eval(inst.operands.back());
      if (prior && next && *prior == *next)
        redundant.insert(i);
    }
  }
  return redundant;
}

bool eliminateRedundantArrayStores(Function &fn, Diagnostics &d) {
  auto redundant = redundantArrayStores(fn, d);
  if (!redundant)
    return false;
  if (redundant->empty())
    return true;
  Function next{fn.name, fn.result, fn.loc, {}, fn.starts};
  next.code.reserve(fn.code.size() - redundant->size());
  std::vector<size_t> remap(fn.code.size());
  for (size_t i = 0; i < fn.code.size(); ++i) {
    remap[i] = next.code.size();
    if (redundant->contains(i))
      continue;
    auto &inst = next.code.emplace_back(fn.code[i]);
    for (auto &arg : inst.operands)
      arg = remap[arg];
  }
  for (auto &start : next.starts)
    start = remap[start];
  if (!verify(next, d))
    return false;
  fn = std::move(next);
  return true;
}
} // namespace ax::ir

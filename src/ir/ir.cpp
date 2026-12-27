#include "axiom/ir.hpp"
#include "axiom/array_rse.hpp"
#include "axiom/constants.hpp"
#include "axiom/liveness.hpp"
#include <algorithm>
#include <charconv>
#include <cmath>
#include <optional>
#include <set>
#include <unordered_map>

namespace ax::ir {
namespace {
bool scalar(Type t) { return t == I64 || t == F64 || t == Bool; }
bool array(Type t) {
  return t.base == Base::Array && t.rows &&
         t.rows <= uint64_t(INT64_MAX) / sizeof(double) / std::max<uint64_t>(1, t.cols);
}
bool arrayDef(Op op) { return op == Op::Param || op == Op::ArrayLocal; }
bool arrayUse(Op op) {
  return op == Op::ArrayEnd || op == Op::CheckIndex || op == Op::ArrayLoad ||
         op == Op::ArrayStore;
}
bool accessMatches(const Function &fn, const Instruction &inst) {
  const auto &args = inst.operands;
  const bool store = inst.op == Op::ArrayStore;
  if (args.empty() || !array(fn.code[args[0]].type))
    return false;
  const auto &ref = fn.code[args[0]];
  size_t rank = ref.type.cols ? 2 : 1;
  if (args.size() != 1 + rank + size_t(store))
    return false;
  for (size_t dim = 0; dim < rank; ++dim) {
    const auto &checked = fn.code[args[dim + 1]];
    if (checked.op != Op::CheckIndex || checked.operands[0] != args[0] ||
        checked.dimension != dim)
      return false;
  }
  return store ? inst.type == Void && ref.writable && fn.code[args.back()].type == F64
               : inst.type == F64;
}
bool constant(const Instruction &inst) {
  if (inst.type == Bool)
    return inst.literal == "true" || inst.literal == "false";
  auto parse = [&](auto &value) {
    auto *first = inst.literal.data();
    auto *last = first + inst.literal.size();
    auto result = std::from_chars(first, last, value);
    return result.ec == std::errc{} && result.ptr == last;
  };
  if (inst.type == I64) {
    int64_t v = 0;
    return parse(v);
  }
  double v = 0;
  return inst.type == F64 && parse(v) && std::isfinite(v);
}
bool operandsMatch(const Function &fn, const Instruction &inst) {
  const auto &args = inst.operands;
  auto has = [&](Type t) { return args.size() == 1 && fn.code[args[0]].type == t; };
  switch (inst.op) {
  case Op::Call:
  case Op::CallVoid:
    return (inst.op != Op::CallVoid || inst.type == Void) &&
           std::all_of(args.begin(), args.end(), [&](size_t id) {
             return scalar(fn.code[id].type) || array(fn.code[id].type);
           });
  case Op::Param:
  case Op::Constant:
    return args.empty();
  case Op::ArrayLocal:
    return array(inst.type) && args.empty();
  case Op::ArrayEnd:
    return inst.type == Void && args.size() == 1 && fn.code[args[0]].op == Op::ArrayLocal;
  case Op::CheckIndex:
    return inst.type == I64 && args.size() == 2 && array(fn.code[args[0]].type) &&
           fn.code[args[1]].type == I64 &&
           (inst.dimension == 0 || (inst.dimension == 1 && fn.code[args[0]].type.cols));
  case Op::ArrayLoad:
  case Op::ArrayStore:
    return accessMatches(fn, inst);
  case Op::Clock:
    return inst.type == F64 && args.empty();
  case Op::Sqrt:
    return inst.type == F64 && has(F64);
  case Op::Abs:
  case Op::Negate:
    return inst.type.numeric() && has(inst.type);
  case Op::Not:
    return inst.type == Bool && has(Bool);
  case Op::ToF64:
    return inst.type == F64 && has(I64);
  case Op::Add:
  case Op::Sub:
  case Op::Mul:
  case Op::Div:
  case Op::Rem:
  case Op::Min:
  case Op::Max:
    return args.size() == 2 && inst.type.numeric() &&
           (inst.op != Op::Rem || inst.type == I64) && fn.code[args[0]].type == inst.type &&
           fn.code[args[1]].type == inst.type;
  case Op::Equal:
  case Op::NotEqual:
  case Op::Less:
  case Op::Greater:
  case Op::LessEqual:
  case Op::GreaterEqual: {
    if (args.size() != 2 || inst.type != Bool)
      return false;
    const auto type = fn.code[args[0]].type;
    return type == fn.code[args[1]].type &&
           (type.numeric() || inst.op == Op::Equal || inst.op == Op::NotEqual);
  }
  case Op::Branch:
  case Op::Jump:
    return inst.type == Void && has(Bool);
  case Op::Join:
    return inst.type == Bool && args.empty();
  case Op::Goto:
  case Op::Back:
    return inst.type == Void && args.empty();
  case Op::Slot:
  case Op::Load:
    return has(inst.type);
  case Op::Store:
    return inst.type == Void && args.size() == 2 &&
           fn.code[args[0]].type == fn.code[args[1]].type;
  case Op::Print:
    return inst.type == Void && args.size() == 1 && scalar(fn.code[args[0]].type);
  case Op::Return:
    return inst.type == Void && (fn.result == Void ? args.empty() : has(fn.result));
  }
  return false;
}
bool terminator(Op op) {
  return op == Op::Branch || op == Op::Jump || op == Op::Goto || op == Op::Back ||
         op == Op::Return;
}
bool definesResult(Op op) {
  return !terminator(op) && op != Op::Print && op != Op::Store && op != Op::CallVoid &&
         op != Op::ArrayEnd && op != Op::ArrayStore;
}
// Removing explicit back edges gives a forward graph. A back edge to a
// dominating header cannot introduce a path that bypasses its definitions.
struct Flow {
  std::vector<size_t> owner;
  std::vector<size_t> parent;

  bool dominates(size_t def, size_t use) const {
    auto block = owner[use];
    while (block > owner[def])
      block = parent[block];
    return block == owner[def];
  }
  bool check(const Function &fn, Diagnostics &d) {
    auto fail = [&](Loc loc, const char *what) {
      d.error(loc, what);
      return false;
    };
    const auto &starts = fn.starts;
    const auto count = starts.size();
    if (starts.empty() || starts[0] != 0)
      return fail(fn.loc, "missing entry block");
    for (size_t i = 1; i < count; ++i)
      if (starts[i] <= starts[i - 1] || starts[i] >= fn.code.size())
        return fail(fn.loc, "invalid block boundary");
    owner.resize(fn.code.size());
    parent.assign(count, count);
    parent[0] = 0;
    for (size_t block = 0; block < count; ++block) {
      const auto start = starts[block];
      const auto end = block + 1 < count ? starts[block + 1] : fn.code.size();
      if (parent[block] == count)
        return fail(fn.code[start].loc, "unreachable block");
      for (size_t i = start; i < end; ++i) {
        owner[i] = block;
        const auto &inst = fn.code[i];
        if (terminator(inst.op) != (i + 1 == end))
          return fail(inst.loc, "expected one terminator at the end of a block");
        if (inst.op == Op::Join && (i != start || block == 0))
          return fail(inst.loc, "join must start a non-entry block");
        const auto &targets = inst.targets;
        const bool single =
            inst.op == Op::Goto || inst.op == Op::Jump || inst.op == Op::Back;
        const size_t expected = inst.op == Op::Branch ? 2 : single ? 1 : 0;
        if (targets.size() != expected || (expected == 2 && targets[0] == targets[1]))
          return fail(inst.loc, "invalid branch targets");
        for (auto target : targets) {
          if (inst.op == Op::Back) {
            if (!target || target >= block || fn.code[starts[target]].op == Op::Join)
              return fail(inst.loc, "invalid loop back edge");
            if (!dominates(starts[target], i))
              return fail(inst.loc, "loop header must dominate back edge");
            continue;
          }
          if (target <= block || target >= count)
            return fail(inst.loc, "expected a forward block target");
          if ((inst.op == Op::Jump) != (fn.code[starts[target]].op == Op::Join))
            return fail(inst.loc, "jump argument and join must agree");
          // Intersect the predecessor chains by climbing the later block.
          auto &common = parent[target];
          if (common == count) {
            common = block;
            continue;
          }
          auto incoming = block;
          while (common != incoming) {
            if (common > incoming)
              common = parent[common];
            else
              incoming = parent[incoming];
          }
        }
      }
    }
    return true;
  }
};
} // namespace
std::optional<Op> builtin(std::string_view name) {
  if (name == "sqrt")
    return Op::Sqrt;
  if (name == "abs")
    return Op::Abs;
  if (name == "min")
    return Op::Min;
  if (name == "max")
    return Op::Max;
  if (name == "clock")
    return Op::Clock;
  return {};
}

bool verify(const Function &fn, Diagnostics &d) {
  auto error = [&](Loc loc, const char *message) {
    d.error(loc, message);
    return false;
  };
  if ((!scalar(fn.result) && fn.result != Void) || fn.code.empty() ||
      fn.code.back().op != Op::Return)
    return error(fn.loc, "expected a scalar or void return");
  Flow flow;
  if (!flow.check(fn, d))
    return false;
  for (size_t i = 0; i < fn.code.size(); ++i) {
    const auto &inst = fn.code[i];
    if (inst.loc.line == 0 || inst.loc.column == 0)
      return error(fn.loc, "invalid IR source location");
    const bool ref = arrayDef(inst.op) && array(inst.type);
    if (definesResult(inst.op) && !scalar(inst.type) && !ref)
      return error(inst.loc, "expected scalar result or array reference");
    if ((inst.writable && !ref) || (inst.dimension && inst.op != Op::CheckIndex))
      return error(inst.loc, "invalid array metadata");
    if (inst.op == Op::Param && i && fn.code[i - 1].op != Op::Param)
      return error(inst.loc, "parameter follows a computation");
    if (inst.op == Op::Call || inst.op == Op::CallVoid) {
      if (inst.literal.empty())
        return error(inst.loc, "missing call target");
    } else if (inst.op == Op::Constant ? !constant(inst) : !inst.literal.empty())
      return error(inst.loc, "invalid constant payload");
    for (size_t pos = 0; pos < inst.operands.size(); ++pos) {
      auto id = inst.operands[pos];
      if (id >= i || !definesResult(fn.code[id].op))
        return error(inst.loc, "operand requires an earlier definition");
      bool slot = pos == 0 && (inst.op == Op::Load || inst.op == Op::Store);
      if (slot != (fn.code[id].op == Op::Slot))
        return error(inst.loc, "invalid slot operand");
      const bool acceptsRef =
          inst.op == Op::Call || inst.op == Op::CallVoid || (pos == 0 && arrayUse(inst.op));
      if (array(fn.code[id].type) && !acceptsRef)
        return error(inst.loc, "invalid array operand");
      if (!flow.dominates(id, i))
        return error(inst.loc, "definition must dominate its use");
    }
    if (!operandsMatch(fn, inst))
      return error(inst.loc, inst.op == Op::Return ? "invalid return operands"
                                                   : "invalid instruction operands");
  }
  // Each incoming edge must agree on exactly which owned arrays are live.
  // Forward order establishes entry facts before a block; a back edge then
  // checks the already established header state. Borrowed parameters remain live.
  if (std::none_of(fn.code.begin(), fn.code.end(),
                   [](const auto &inst) { return inst.op == Op::ArrayLocal; }))
    return true;
  using Owned = std::set<size_t>;
  std::vector<std::optional<Owned>> incoming(fn.starts.size());
  incoming[0] = Owned{};
  for (size_t block = 0; block < fn.starts.size(); ++block) {
    const auto &entry = incoming[block];
    if (!entry)
      return error(fn.code[fn.starts[block]].loc, "missing incoming array lifetime");
    auto live = *entry;
    auto end = block + 1 < fn.starts.size() ? fn.starts[block + 1] : fn.code.size();
    for (size_t i = fn.starts[block]; i < end; ++i) {
      const auto &inst = fn.code[i];
      for (auto arg : inst.operands)
        if (fn.code[arg].op == Op::ArrayLocal && !live.contains(arg))
          return error(inst.loc, "array used outside its lifetime");
      if (inst.op == Op::ArrayLocal && !live.insert(i).second)
        return error(inst.loc, "array initialized twice without ending its lifetime");
      if (inst.op == Op::ArrayEnd)
        live.erase(inst.operands[0]);
      if (inst.op == Op::Return && !live.empty())
        return error(inst.loc, "owned array remains live at return");
      for (auto target : inst.targets) {
        auto &entryFact = incoming[target];
        if (entryFact && *entryFact != live)
          return error(inst.loc, "array lifetime differs across incoming edges");
        if (!entryFact)
          entryFact = live;
      }
    }
  }
  return true;
}

bool verify(const Graphs &program, Diagnostics &d) {
  std::unordered_map<std::string, const Function *> functions;
  for (const auto &fn : program) {
    if (!verify(fn, d))
      return false;
    if (!functions.emplace(fn.name, &fn).second) {
      d.error(fn.loc, "duplicate IR function");
      return false;
    }
  }
  auto entry = functions.find("main");
  if (entry == functions.end() || entry->second->result != I64 ||
      entry->second->code.front().op == Op::Param) {
    d.error(entry == functions.end() ? Loc{} : entry->second->loc,
            "IR requires fn main() -> i64");
    return false;
  }
  for (const auto &fn : program)
    for (const auto &inst : fn.code) {
      if (inst.op != Op::Call && inst.op != Op::CallVoid)
        continue;
      auto target = functions.find(inst.literal);
      if (target == functions.end()) {
        d.error(inst.loc, "unknown IR call target: " + inst.literal);
        return false;
      }
      const auto &callee = *target->second;
      size_t params = 0;
      while (params < callee.code.size() && callee.code[params].op == Op::Param)
        ++params;
      if (inst.type != callee.result || inst.operands.size() != params) {
        d.error(inst.loc, "IR call signature mismatch");
        return false;
      }
      for (size_t i = 0; i < params; ++i) {
        const auto &arg = fn.code[inst.operands[i]];
        if (arg.type != callee.code[i].type) {
          d.error(inst.loc, "IR call argument type mismatch");
          return false;
        }
        if (callee.code[i].writable && !arg.writable) {
          d.error(inst.loc, "IR call argument requires writable array");
          return false;
        }
      }
    }
  return true;
}

namespace {
std::optional<Op> operation(const Node &n) {
  if (n.tag == Tag::Cast)
    return Op::ToF64;
  if (n.tag == Tag::Unary)
    return n.text == "!" ? Op::Not : Op::Negate;
  if (n.tag != Tag::Binary)
    return {};
  if (n.text == "==")
    return Op::Equal;
  if (n.text == "!=")
    return Op::NotEqual;
  if (n.text == "<")
    return Op::Less;
  if (n.text == ">")
    return Op::Greater;
  if (n.text == "<=")
    return Op::LessEqual;
  if (n.text == ">=")
    return Op::GreaterEqual;
  if (n.text == "+")
    return Op::Add;
  if (n.text == "-")
    return Op::Sub;
  if (n.text == "*")
    return Op::Mul;
  if (n.text == "/")
    return Op::Div;
  if (n.text == "%")
    return Op::Rem;
  return {};
}

struct Builder {
  Function fn;
  Diagnostics &d;
  std::unordered_map<unsigned, size_t> values;
  std::vector<size_t> active{};

  size_t emit(Op op, Type type, Loc loc, std::vector<size_t> args = {},
              std::string literal = {}) {
    fn.code.push_back({op, type, loc, std::move(args), std::move(literal)});
    return fn.code.size() - 1;
  }
  size_t beginBlock() {
    fn.starts.push_back(fn.code.size());
    return fn.starts.size() - 1;
  }
  std::optional<size_t> logical(const Node &n, size_t lhs) {
    // Patch by index. Lowering a nested expression can grow both vectors.
    const auto branch = emit(Op::Branch, Void, n.loc, {lhs});
    const auto evaluate = beginBlock();
    auto rhs = expression(n.at(1));
    if (!rhs)
      return {};
    const auto evaluated = emit(Op::Jump, Void, n.loc, {*rhs});
    const auto skip = beginBlock();
    const auto skipped = emit(Op::Jump, Void, n.loc, {lhs});
    const auto join = beginBlock();
    fn.code[branch].targets = {evaluate, skip};
    if (n.text == "||")
      std::swap(fn.code[branch].targets[0], fn.code[branch].targets[1]);
    fn.code[evaluated].targets = {join};
    fn.code[skipped].targets = {join};
    return emit(Op::Join, Bool, n.loc);
  }
  std::optional<std::vector<size_t>> indices(const Node &n) {
    auto ref = values.at(n.id);
    std::vector<size_t> args{ref};
    for (unsigned dim = 0; dim < n.kids.size(); ++dim) {
      auto idx = expression(n.at(dim));
      if (!idx)
        return {};
      // Check each dimension before evaluating the next expression.
      auto checked = emit(Op::CheckIndex, I64, n.at(dim).loc, {ref, *idx});
      fn.code[checked].dimension = dim;
      args.push_back(checked);
    }
    return args;
  }
  void cleanup(size_t mark, Loc loc) {
    for (size_t j = active.size(); j > mark; --j)
      emit(Op::ArrayEnd, Void, loc, {active[j - 1]});
  }
  std::optional<size_t> binary(const Node &n) {
    // Walk the left spine explicitly, retaining the original operation
    // sequence and the CFG construction for short-circuit right operands.
    std::vector<const Node *> spine;
    const Node *leaf = &n;
    while (leaf->tag == Tag::Binary) {
      spine.push_back(leaf);
      leaf = &leaf->at(0);
    }
    auto value = expression(*leaf);
    for (auto it = spine.rbegin(); value && it != spine.rend(); ++it) {
      const auto &node = **it;
      if (node.text == "&&" || node.text == "||") {
        value = logical(node, *value);
        continue;
      }
      auto op = operation(node);
      if (!op) {
        d.error(node.loc, "experimental IR does not support this expression");
        return {};
      }
      auto rhs = expression(node.at(1));
      if (!rhs)
        return {};
      value = emit(*op, node.type, node.loc, {*value, *rhs});
    }
    return value;
  }
  std::optional<size_t> expression(const Node &n) {
    if (n.tag == Tag::Index) {
      auto args = indices(n);
      if (!args)
        return {};
      return emit(Op::ArrayLoad, F64, n.loc, std::move(*args));
    }
    if (n.tag == Tag::Name) {
      if (auto it = values.find(n.id); it != values.end()) {
        auto id = it->second;
        if (fn.code[id].op == Op::Slot)
          return emit(Op::Load, n.type, n.loc, {id});
        return id;
      }
    }
    if (n.tag == Tag::Int || n.tag == Tag::Real || n.tag == Tag::Boolean)
      return emit(Op::Constant, n.type, n.loc, {}, n.text);
    if (n.tag == Tag::Binary)
      return binary(n);
    auto op = operation(n);
    if (n.tag == Tag::Call) {
      if (n.text == "print")
        op = Op::Print;
      else if (n.type == Void)
        op = Op::CallVoid;
      else if (scalar(n.type))
        op = builtin(n.text).value_or(Op::Call);
    }
    if (!op) {
      d.error(n.loc, "experimental IR does not support this expression");
      return {};
    }
    std::vector<size_t> operands;
    for (const auto &child : n.kids) {
      auto id = expression(*child);
      if (!id)
        return {};
      operands.push_back(*id);
    }
    return emit(*op, n.type, n.loc, std::move(operands),
                (*op == Op::Call || *op == Op::CallVoid) ? n.text : std::string{});
  }
  enum class Exit : uint8_t { Continue, Return, Error };

  Exit conditional(const Node &n) {
    auto condition = expression(n.at(0));
    if (!condition)
      return Exit::Error;
    const auto branch = emit(Op::Branch, Void, n.loc, {*condition});
    const auto yes = beginBlock();
    auto taken = statement(n.at(1));
    if (taken == Exit::Error)
      return Exit::Error;
    std::optional<size_t> resume;
    if (taken == Exit::Continue)
      resume = emit(Op::Goto, Void, n.loc);
    const auto no = beginBlock();
    fn.code[branch].targets = {yes, no};
    // Without an else the false arm is itself the continuation.
    if (n.kids.size() == 2) {
      if (resume)
        fn.code[*resume].targets = {no};
      return Exit::Continue;
    }
    auto other = statement(n.at(2));
    if (other == Exit::Error || !resume)
      return other;
    // Only arms that did not return can reach a shared continuation.
    std::optional<size_t> fallthrough;
    if (other == Exit::Continue)
      fallthrough = emit(Op::Goto, Void, n.loc);
    auto next = beginBlock();
    fn.code[*resume].targets = {next};
    if (fallthrough)
      fn.code[*fallthrough].targets = {next};
    return Exit::Continue;
  }

  Exit loop(const Node &n) {
    const bool counted = n.tag == Tag::For;
    size_t slot = 0, limit = 0;
    if (counted) {
      // Evaluate both bounds exactly once, before making the index visible.
      auto first = expression(n.at(0));
      if (!first)
        return Exit::Error;
      auto last = expression(n.at(1));
      if (!last)
        return Exit::Error;
      limit = *last;
      slot = emit(Op::Slot, I64, n.loc, {*first});
    }
    const auto enter = emit(Op::Goto, Void, n.loc);
    const auto header = beginBlock();
    fn.code[enter].targets = {header};
    size_t test = 0;
    if (counted) {
      auto index = emit(Op::Load, I64, n.loc, {slot});
      values[n.id] = index;
      test = emit(Op::Less, Bool, n.loc, {index, limit});
    } else {
      auto cond = expression(n.at(0));
      if (!cond)
        return Exit::Error;
      test = *cond;
    }
    const auto branch = emit(Op::Branch, Void, n.loc, {test});
    const auto body = beginBlock();
    auto result = statement(n.at(counted ? 2 : 1));
    if (result == Exit::Error)
      return result;
    if (result == Exit::Continue) {
      if (counted) {
        auto one = emit(Op::Constant, I64, n.loc, {}, "1");
        auto next = emit(Op::Add, I64, n.loc, {values.at(n.id), one});
        emit(Op::Store, Void, n.loc, {slot, next});
      }
      auto back = emit(Op::Back, Void, n.loc);
      fn.code[back].targets = {header};
    }
    const auto done = beginBlock();
    fn.code[branch].targets = {body, done};
    return Exit::Continue;
  }
  Exit statement(const Node &n) {
    if (n.tag == Tag::Block) {
      const auto mark = active.size();
      auto exit = Exit::Continue;
      for (const auto &child : n.kids) {
        exit = statement(*child);
        if (exit != Exit::Continue)
          break;
      }
      if (exit == Exit::Continue)
        cleanup(mark, n.loc);
      active.resize(mark);
      return exit;
    }
    if (n.tag == Tag::If)
      return conditional(n);
    if (n.tag == Tag::For || n.tag == Tag::While)
      return loop(n);
    if (n.tag == Tag::Let && array(n.type)) {
      const auto id = emit(Op::ArrayLocal, n.type, n.loc);
      fn.code[id].writable = n.mut;
      values[n.id] = id;
      active.push_back(id);
      return Exit::Continue;
    }
    if (n.tag == Tag::Let && scalar(n.type)) {
      auto id = expression(n.at(0));
      if (!id)
        return Exit::Error;
      values[n.id] = n.mut ? emit(Op::Slot, n.type, n.loc, {*id}) : *id;
      return Exit::Continue;
    }
    if (n.tag == Tag::Assign && n.at(0).tag == Tag::Index) {
      auto args = indices(n.at(0));
      if (!args)
        return Exit::Error;
      auto rhs = expression(n.at(1));
      if (!rhs)
        return Exit::Error;
      args->push_back(*rhs);
      emit(Op::ArrayStore, Void, n.loc, std::move(*args));
      return Exit::Continue;
    }
    if (n.tag == Tag::Assign && n.at(0).tag == Tag::Name) {
      auto rhs = expression(n.at(1));
      if (!rhs)
        return Exit::Error;
      emit(Op::Store, Void, n.loc, {values.at(n.at(0).id), *rhs});
      return Exit::Continue;
    }
    if (n.tag == Tag::Eval &&
        (scalar(n.at(0).type) || array(n.at(0).type) || n.at(0).type == Void))
      return expression(n.at(0)) ? Exit::Continue : Exit::Error;
    if (n.tag == Tag::Return) {
      std::vector<size_t> operands;
      if (!n.kids.empty()) {
        auto id = expression(n.at(0));
        if (!id)
          return Exit::Error;
        if (fn.result != Void)
          operands.push_back(*id);
      }
      cleanup(0, n.loc);
      emit(Op::Return, Void, n.loc, std::move(operands));
      return Exit::Return;
    }
    d.error(n.loc, "experimental IR does not support this statement");
    return Exit::Error;
  }
  bool build(const ax::Function &source) {
    if (!scalar(source.result) && source.result != Void) {
      d.error(source.loc, "experimental IR requires a scalar or void return type");
      return false;
    }
    for (const auto &param : source.params) {
      if (!scalar(param.type) && !array(param.type)) {
        d.error(param.loc, "experimental IR requires scalar or array parameters");
        return false;
      }
      const auto id = emit(Op::Param, param.type, param.loc);
      fn.code[id].writable = param.mut;
      values[param.id] = id;
    }
    auto exit = statement(*source.body);
    if (exit == Exit::Error)
      return false;
    if (exit == Exit::Continue && source.result == Void)
      emit(Op::Return, Void, source.body->loc);
    return verify(fn, d);
  }
};
void print(std::ostream &out, const Function &fn) {
  constexpr const char *names[] = {
      "param",       "const",     "neg",         "not",       "to_f64",      "add",
      "sub",         "mul",       "div",         "rem",       "eq",          "ne",
      "lt",          "gt",        "le",          "ge",        "br",          "jump",
      "join",        "goto",      "back",        "slot",      "load",        "store",
      "print",       "sqrt",      "abs",         "min",       "max",         "clock",
      "call",        "call_void", "array_local", "array_end", "check_index", "array_load",
      "array_store", "ret"};
  static_assert(std::size(names) == static_cast<size_t>(Op::Return) + 1);
  out << "fn " << fn.name << " -> " << fn.result.str() << '\n';
  size_t block = 0;
  for (size_t i = 0; i < fn.code.size(); ++i) {
    if (fn.starts.size() > 1 && block < fn.starts.size() && fn.starts[block] == i) {
      out << "bb" << block << ":\n";
      ++block;
    }
    const auto &inst = fn.code[i];
    out << "  ";
    if (definesResult(inst.op))
      out << '%' << i << ": " << inst.type.str() << " = ";
    out << names[static_cast<size_t>(inst.op)];
    if (inst.writable)
      out << " mut";
    if (inst.op == Op::CheckIndex)
      out << " dim=" << inst.dimension;
    if (!inst.literal.empty())
      out << ' ' << inst.literal;
    for (size_t j = 0; j < inst.operands.size(); ++j)
      out << (j ? ", %" : " %") << inst.operands[j];
    for (auto target : inst.targets)
      out << (inst.operands.empty() ? " bb" : ", bb") << target;
    out << " @" << inst.loc.line << ':' << inst.loc.column << '\n';
  }
}
} // namespace
std::optional<Function> lower(const ax::Function &source, Diagnostics &d, bool dse,
                              bool cprop, bool arrayRSE) {
  Builder builder{{source.name, source.result, source.loc, {}}, d, {}};
  if (!builder.build(source) || (cprop && !propagateConstants(builder.fn, d)) ||
      (dse && !eliminateDeadStores(builder.fn, d)) ||
      (arrayRSE && !eliminateRedundantArrayStores(builder.fn, d)))
    return {};
  return std::move(builder.fn);
}
std::optional<Graphs> lower(const ax::Program &source, Diagnostics &d, bool dse, bool cprop,
                            bool arrayRSE) {
  Graphs functions;
  for (const auto &function : source) {
    auto graph = lower(function, d);
    if (!graph)
      return {};
    functions.push_back(std::move(*graph));
  }
  if (!verify(functions, d))
    return {};
  if (cprop) {
    for (auto &fn : functions)
      if (!propagateConstants(fn, d))
        return {};
    if (!verify(functions, d))
      return {};
  }
  if (dse) {
    for (auto &fn : functions)
      if (!eliminateDeadStores(fn, d))
        return {};
    if (!verify(functions, d))
      return {};
  }
  if (arrayRSE) {
    for (auto &fn : functions)
      if (!eliminateRedundantArrayStores(fn, d))
        return {};
    if (!verify(functions, d))
      return {};
  }
  return functions;
}

void dump(std::ostream &out, const Program &program, Diagnostics &d, bool dse, bool cprop,
          bool arrayRSE) {
  if (auto functions = lower(program, d, dse, cprop, arrayRSE))
    for (const auto &fn : *functions)
      print(out, fn);
}
} // namespace ax::ir

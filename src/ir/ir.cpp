#include "axiom/ir.hpp"
#include <charconv>
#include <cmath>
#include <optional>
#include <unordered_map>

namespace ax::ir {
namespace {
bool scalar(Type t) { return t == I64 || t == F64 || t == Bool; }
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
  case Op::Param:
  case Op::Constant:
    return args.empty();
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
  case Op::Return:
    return inst.type == Void && has(fn.result);
  }
  return false;
}
} // namespace
bool verify(const Function &fn, Diagnostics &d) {
  auto error = [&](Loc loc, const char *message) {
    d.error(loc, message);
    return false;
  };
  if (!scalar(fn.result) || fn.code.empty() || fn.code.back().op != Op::Return)
    return error(fn.loc, "expected a scalar return");
  for (size_t i = 0; i < fn.code.size(); ++i) {
    const auto &inst = fn.code[i];
    if (inst.loc.line == 0 || inst.loc.column == 0)
      return error(fn.loc, "invalid IR source location");
    if (inst.op == Op::Return && i + 1 != fn.code.size())
      return error(inst.loc, "return must end the function");
    if (inst.op != Op::Return && !scalar(inst.type))
      return error(inst.loc, "expected scalar result type");
    if (inst.op == Op::Param && i && fn.code[i - 1].op != Op::Param)
      return error(inst.loc, "parameter follows a computation");
    if (inst.op == Op::Constant ? !constant(inst) : !inst.literal.empty())
      return error(inst.loc, "invalid constant payload");
    for (auto id : inst.operands)
      if (id >= i)
        return error(inst.loc, "operand requires an earlier definition");
    if (!operandsMatch(fn, inst))
      return error(inst.loc, inst.op == Op::Return ? "invalid return operands"
                                                   : "invalid instruction operands");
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

  size_t emit(Op op, Type type, Loc loc, std::vector<size_t> args = {},
              std::string literal = {}) {
    fn.code.push_back({op, type, loc, std::move(args), std::move(literal)});
    return fn.code.size() - 1;
  }
  std::optional<size_t> expression(const Node &n) {
    if (n.tag == Tag::Name) {
      if (auto it = values.find(n.id); it != values.end())
        return it->second;
    }
    if (n.tag == Tag::Int || n.tag == Tag::Real || n.tag == Tag::Boolean)
      return emit(Op::Constant, n.type, n.loc, {}, n.text);
    // Reject control-dependent operations before visiting either operand.
    auto op = operation(n);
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
    return emit(*op, n.type, n.loc, std::move(operands));
  }
  bool build(const ax::Function &source) {
    if (!scalar(source.result)) {
      d.error(source.loc, "experimental IR requires a scalar return type");
      return false;
    }
    for (const auto &param : source.params) {
      if (!scalar(param.type)) {
        d.error(param.loc, "experimental IR requires scalar parameters");
        return false;
      }
      values[param.id] = emit(Op::Param, param.type, param.loc);
    }
    for (const auto &stmt : source.body->kids) {
      if (stmt->tag == Tag::Let && !stmt->mut && scalar(stmt->type)) {
        auto id = expression(stmt->at(0));
        if (!id)
          return false;
        values[stmt->id] = *id;
      } else if (stmt->tag == Tag::Return) {
        auto id = expression(stmt->at(0));
        if (!id)
          return false;
        emit(Op::Return, Void, stmt->loc, {*id});
        break;
      } else {
        d.error(stmt->loc, "experimental IR does not support this statement");
        return false;
      }
    }
    return verify(fn, d);
  }
};
void print(std::ostream &out, const Function &fn) {
  constexpr const char *names[] = {"param", "const", "neg", "not", "to_f64", "add",
                                   "sub",   "mul",   "div", "rem", "eq",     "ne",
                                   "lt",    "gt",    "le",  "ge",  "ret"};
  static_assert(std::size(names) == static_cast<size_t>(Op::Return) + 1);
  out << "fn " << fn.name << " -> " << fn.result.str() << '\n';
  for (size_t i = 0; i < fn.code.size(); ++i) {
    const auto &inst = fn.code[i];
    out << "  ";
    if (inst.op != Op::Return)
      out << '%' << i << ": " << inst.type.str() << " = ";
    out << names[static_cast<size_t>(inst.op)];
    if (!inst.literal.empty())
      out << ' ' << inst.literal;
    for (size_t j = 0; j < inst.operands.size(); ++j)
      out << (j ? ", %" : " %") << inst.operands[j];
    out << " @" << inst.loc.line << ':' << inst.loc.column << '\n';
  }
}
} // namespace
void dump(std::ostream &out, const Program &program, Diagnostics &d) {
  std::vector<Function> functions;
  for (const auto &source : program) {
    Builder builder{{source.name, source.result, source.loc, {}}, d, {}};
    if (!builder.build(source))
      return;
    functions.push_back(std::move(builder.fn));
  }
  for (const auto &fn : functions)
    print(out, fn);
}
} // namespace ax::ir

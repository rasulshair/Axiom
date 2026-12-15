#include "axiom/sema.hpp"
#include <algorithm>
#include <charconv>
#include <limits>
#include <string_view>
#include <unordered_map>
namespace ax {
namespace {
constexpr std::string_view builtins[] = {"print", "sqrt", "abs", "min", "max", "clock"};
struct Binding {
  Type type;
  bool mut;
  unsigned id;
};
class Checker {
  Diagnostics &d;
  std::unordered_map<std::string, const Function *> functions;
  std::vector<std::unordered_map<std::string, Binding>> scopes;
  Type result;
  unsigned nextId = 1;
  void require(const Node &n, Type wanted) {
    if (n.type != wanted)
      d.error(n.loc, "expected " + wanted.str() + ", got " + n.type.str());
  }
  void bind(Node &n) {
    n.id = nextId++;
    if (!scopes.back().emplace(n.text, Binding{n.type, n.mut, n.id}).second)
      d.error(n.loc, "duplicate binding '" + n.text + "'");
  }
  void validateShape(const Node &n) {
    Type t = n.type;
    if (t.base == Base::Array &&
        t.rows > uint64_t(INT64_MAX) / sizeof(double) / std::max<uint64_t>(1, t.cols))
      d.error(n.loc, "array is too large");
  }
  Type reference(Node &n) {
    for (auto it = scopes.rbegin(); it != scopes.rend(); ++it) {
      auto found = it->find(n.text);
      if (found == it->end())
        continue;
      auto b = found->second;
      n.id = b.id;
      n.mut = b.mut;
      if (n.tag == Tag::Name)
        return b.type;
      if (b.type.base != Base::Array)
        d.error(n.loc, "expected an array");
      else if (n.kids.size() != (b.type.cols ? 2U : 1U))
        d.error(n.loc, "wrong number of indices");
      for (auto &idx : n.kids)
        require(*idx, I64);
      return F64;
    }
    d.error(n.loc, "unknown binding '" + n.text + "'");
    return {};
  }
  void scalar(const Node &n) {
    if (!n.type.numeric() && n.type != Bool)
      d.error(n.loc, "expected a scalar");
  }
  Type call(Node &n) {
    auto arity = [&](size_t k) {
      if (k == n.kids.size())
        return true;
      d.error(n.loc, "wrong argument count for '" + n.text + "'");
      return false;
    };
    if (n.text == "clock") {
      arity(0);
      return F64;
    }
    if (n.text == "print") {
      if (arity(1))
        scalar(n.at(0));
      return Void;
    }
    if (n.text == "sqrt") {
      if (arity(1))
        require(n.at(0), F64);
      return F64;
    }
    if (n.text == "min" || n.text == "max" || n.text == "abs") {
      if (!arity(n.text == "abs" ? 1 : 2))
        return {};
      auto t = n.at(0).type;
      if (!t.numeric())
        d.error(n.loc, "expected a number");
      if (n.kids.size() == 2)
        require(n.at(1), t);
      return t;
    }
    auto fun = functions.find(n.text);
    if (fun == functions.end()) {
      d.error(n.loc, "unknown function '" + n.text + "'");
      return {};
    }
    const auto &f = *fun->second;
    if (arity(f.params.size())) {
      for (size_t i = 0; i < n.kids.size(); ++i) {
        require(n.at(i), f.params[i].type);
        if (f.params[i].mut && !n.at(i).mut)
          d.error(n.at(i).loc, "mutable array argument required");
      }
    }
    return f.result;
  }
  Type infer(Node &n) {
    const auto &op = n.text;
    switch (n.tag) {
    case Tag::Int: {
      int64_t v = 0;
      if (std::from_chars(op.data(), op.data() + op.size(), v).ec != std::errc{})
        d.error(n.loc, "integer literal out of range");
      return I64;
    }
    case Tag::Real: {
      double value = 0;
      if (std::from_chars(op.data(), op.data() + op.size(), value).ec != std::errc{})
        d.error(n.loc, "float literal out of range");
      return F64;
    }
    case Tag::Boolean:
      return Bool;
    case Tag::Name:
    case Tag::Index:
      return reference(n);
    case Tag::Call:
      return call(n);
    case Tag::Cast:
      require(n.at(0), I64);
      return F64;
    case Tag::Unary:
      if (op == "!") {
        require(n.at(0), Bool);
        return Bool;
      }
      if (!n.at(0).type.numeric())
        d.error(n.loc, "expected a number");
      return n.at(0).type;
    case Tag::Binary: {
      auto t = n.at(0).type;
      if (op == "&&" || op == "||") {
        require(n.at(0), Bool);
        require(n.at(1), Bool);
        return Bool;
      }
      require(n.at(1), t);
      if (op == "==" || op == "!=") {
        scalar(n.at(0));
        return Bool;
      }
      if (!t.numeric())
        d.error(n.loc, "expected numeric operands");
      if (op == "%")
        require(n.at(0), I64);
      if (op == "<" || op == "<=" || op == ">" || op == ">=")
        return Bool;
      return t;
    }
    default:
      return {};
    }
  }
  void expr(Node &n) {
    // The positive magnitude of INT64_MIN does not fit in i64. Compare decimal
    // digits before checking the operand, ignoring only leading zeros.
    if (n.tag == Tag::Unary && n.text == "-" && n.at(0).tag == Tag::Int) {
      std::string_view digits = n.at(0).text;
      while (digits.starts_with('0'))
        digits.remove_prefix(1);
      if (digits == "9223372036854775808") {
        n.tag = Tag::Int;
        n.text = "-9223372036854775808";
        n.kids.clear();
      }
    }
    for (auto &k : n.kids)
      expr(*k);
    n.type = infer(n);
  }
  // True if every path through the statement returns.
  bool statement(Node &n) {
    switch (n.tag) {
    case Tag::Block: {
      scopes.emplace_back();
      bool returns = false;
      for (auto &child : n.kids)
        returns = statement(*child) || returns;
      scopes.pop_back();
      return returns;
    }
    case Tag::Let:
      validateShape(n);
      if (n.kids.empty()) {
        if (n.type.base != Base::Array)
          d.error(n.loc, "scalar binding requires an initializer");
      } else {
        expr(n.at(0));
        auto t = n.at(0).type;
        if (t == Void)
          d.error(n.loc, "expected a value");
        if (t.base == Base::Array || n.type.base == Base::Array)
          d.error(n.loc, "array copies are not supported");
        if (n.type.base == Base::Unknown)
          n.type = t;
        else
          require(n.at(0), n.type);
      }
      bind(n);
      break;
    case Tag::Assign: {
      auto &lhs = n.at(0);
      expr(lhs);
      expr(n.at(1));
      if (lhs.tag != Tag::Name && lhs.tag != Tag::Index)
        d.error(lhs.loc, "invalid assignment target");
      else if (lhs.type.base == Base::Array)
        d.error(lhs.loc, "cannot assign an entire array");
      else if (!lhs.mut)
        d.error(lhs.loc, "cannot modify '" + lhs.text + "'");
      require(n.at(1), lhs.type);
      break;
    }
    case Tag::Eval:
      expr(n.at(0));
      break;
    case Tag::If: {
      expr(n.at(0));
      require(n.at(0), Bool);
      bool a = statement(n.at(1));
      bool b = n.kids.size() == 3 && statement(n.at(2));
      return a && b;
    }
    case Tag::While:
      expr(n.at(0));
      require(n.at(0), Bool);
      statement(n.at(1));
      break;
    case Tag::For:
      for (size_t i = 0; i < 2; i++) {
        expr(n.at(i));
        require(n.at(i), I64);
      }
      scopes.emplace_back();
      n.type = I64;
      bind(n);
      statement(n.at(2));
      scopes.pop_back();
      break;
    case Tag::Return:
      if (!n.kids.empty()) {
        expr(n.at(0));
        require(n.at(0), result);
      } else if (result != Void)
        d.error(n.loc, "expected " + result.str() + ", got void");
      return true;
    default:
      break;
    }
    return false;
  }

public:
  /// Collect errors in the caller's diagnostic context.
  explicit Checker(Diagnostics &diag) : d(diag) {}
  /// Register all signatures before visiting bodies, including recursive calls.
  void run(Program &p) {
    for (const auto &f : p) {
      if (std::ranges::find(builtins, f.name) != std::end(builtins))
        d.error(f.loc, "reserved builtin '" + f.name + "'");
      if (!functions.emplace(f.name, &f).second)
        d.error(f.loc, "duplicate function '" + f.name + "'");
      if (f.name == "main" && (f.result != I64 || !f.params.empty()))
        d.error(f.loc, "expected fn main() -> i64");
    }
    for (auto &f : p) {
      result = f.result;
      scopes.emplace_back();
      for (auto &param : f.params) {
        validateShape(param);
        if (param.mut && param.type.base != Base::Array)
          d.error(param.loc, "only array parameters may be mutable");
        bind(param);
      }
      if (!statement(*f.body) && result != Void)
        d.error(f.loc, "missing return in '" + f.name + "'");
      scopes.pop_back();
    }
    if (!functions.contains("main"))
      d.error({}, "missing entry point 'main'");
  }
};
} // namespace
void analyze(Program &p, Diagnostics &d) { Checker(d).run(p); }
} // namespace ax

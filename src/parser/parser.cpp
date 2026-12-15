#include "axiom/ast.hpp"
#include <charconv>
namespace ax {
namespace {
struct SyntaxError {};
int precedence(std::string_view op) {
  if (op == "||")
    return 1;
  if (op == "&&")
    return 2;
  if (op == "==" || op == "!=")
    return 3;
  if (op == "<" || op == ">" || op == "<=" || op == ">=")
    return 4;
  if (op == "+" || op == "-")
    return 5;
  if (op == "*" || op == "/" || op == "%")
    return 6;
  return 0;
}
class Parser {
  const std::vector<Token> &tokens;
  Diagnostics &d;
  size_t pos = 0;
  unsigned depth = 0;
  // Guard both true recursion and flat chains that create deep left spines.
  struct Guard {
    Parser &p;
    explicit Guard(Parser &parser) : p(parser) {
      if (p.depth >= 128)
        p.fail("expression or block too deeply nested");
      ++p.depth;
    }
    ~Guard() { --p.depth; }
  };
  Token current() const { return tokens.at(pos); }
  bool end() const { return current().kind == Kind::End; }
  Token next() {
    auto t = current();
    if (!end())
      ++pos;
    return t;
  }
  bool eat(std::string_view s) {
    if (current().text != s)
      return false;
    next();
    return true;
  }
  [[noreturn]] void fail(const std::string &msg) {
    d.error(current().loc, msg);
    throw SyntaxError{};
  }
  void expect(std::string_view s) {
    if (!eat(s))
      fail("expected '" + std::string(s) + "'");
  }
  Token name(std::string_view role) {
    if (current().kind != Kind::Name)
      fail("expected " + std::string(role));
    return next();
  }
  Type scalar() {
    if (eat("i64"))
      return I64;
    if (eat("f64"))
      return F64;
    if (eat("bool"))
      return Bool;
    fail("expected scalar type");
  }
  uint64_t extent() {
    if (current().kind != Kind::Integer)
      fail("expected array extent");
    auto s = current().text;
    uint64_t n = 0;
    if (std::from_chars(s.data(), s.data() + s.size(), n).ec != std::errc{})
      fail("array extent out of range");
    if (n == 0)
      fail("array extent must be positive");
    next();
    return n;
  }
  Type type() {
    if (eat("[")) {
      expect("f64");
      expect(";");
      auto n = extent();
      auto m = eat(",") ? extent() : 0;
      expect("]");
      return {Base::Array, n, m};
    }
    if (current().text == "i64" || current().text == "bool" || current().text == "f64")
      return scalar();
    fail("expected type");
  }
  Ptr unary() {
    Guard guard(*this);
    auto t = current();
    if (eat("!") || eat("-")) {
      auto n = std::make_unique<Node>(Tag::Unary, t.loc, t.text);
      n->add(unary());
      return n;
    }
    if (eat("(")) {
      auto e = expression();
      expect(")");
      return e;
    }
    if (t.kind == Kind::Integer || t.kind == Kind::Float || t.text == "true" ||
        t.text == "false") {
      next();
      return std::make_unique<Node>(t.kind == Kind::Integer ? Tag::Int
                                    : t.kind == Kind::Float ? Tag::Real
                                                            : Tag::Boolean,
                                    t.loc, t.text);
    }
    if (t.kind != Kind::Name)
      fail("expected expression");
    next();
    auto n = std::make_unique<Node>(Tag::Name, t.loc, t.text);
    if (eat("(")) {
      n->tag = Tag::Call;
      if (!eat(")")) {
        do {
          n->add(expression());
        } while (eat(","));
        expect(")");
      }
    } else if (eat("[")) {
      n->tag = Tag::Index;
      n->add(expression());
      if (eat(","))
        n->add(expression());
      expect("]");
    }
    return n;
  }
  Ptr expression(int min = 1) {
    Guard guard(*this);
    auto lhs = unary();
    if (eat("as")) {
      expect("f64");
      auto cast = std::make_unique<Node>(Tag::Cast, lhs->loc, "f64");
      cast->add(std::move(lhs));
      lhs = std::move(cast);
    }
    unsigned chain = 0;
    while (precedence(current().text) >= min) {
      if (++chain > 128)
        fail("expression too long");
      auto op = next();
      auto node = std::make_unique<Node>(Tag::Binary, op.loc, op.text);
      node->add(std::move(lhs));
      node->add(expression(precedence(op.text) + 1));
      lhs = std::move(node);
    }
    return lhs;
  }
  Ptr statement() {
    Guard guard(*this);
    auto start = current().loc;
    if (eat("let")) {
      bool mut = eat("mut");
      auto id = name("binding name");
      auto n = std::make_unique<Node>(Tag::Let, id.loc, id.text);
      n->mut = mut;
      if (eat(":"))
        n->type = type();
      if (eat("="))
        n->add(expression());
      expect(";");
      return n;
    }
    if (eat("if")) {
      auto n = std::make_unique<Node>(Tag::If, start);
      n->add(expression());
      n->add(block());
      if (eat("else"))
        n->add(current().text == "if" ? statement() : block());
      return n;
    }
    if (eat("while")) {
      auto n = std::make_unique<Node>(Tag::While, start);
      n->add(expression());
      n->add(block());
      return n;
    }
    if (eat("for")) {
      auto id = name("loop variable");
      auto n = std::make_unique<Node>(Tag::For, id.loc, id.text);
      expect("in");
      n->add(expression());
      expect("..");
      n->add(expression());
      n->add(block());
      return n;
    }
    if (eat("return")) {
      auto n = std::make_unique<Node>(Tag::Return, start);
      if (!eat(";")) {
        n->add(expression());
        expect(";");
      }
      return n;
    }
    auto value = expression();
    auto n = std::make_unique<Node>(Tag::Eval, start);
    n->add(std::move(value));
    if (eat("=")) {
      n->tag = Tag::Assign;
      n->add(expression());
    }
    expect(";");
    return n;
  }
  Ptr block() {
    auto n = std::make_unique<Node>(Tag::Block, current().loc);
    expect("{");
    while (!end() && current().text != "}") {
      try {
        n->add(statement());
      } catch (SyntaxError &) {
        while (!end() && current().text != "}" && !eat(";"))
          next();
      }
    }
    expect("}");
    return n;
  }
  Function function() {
    expect("fn");
    auto id = name("function name");
    Function f;
    f.name = id.text;
    f.loc = id.loc;
    expect("(");
    if (!eat(")")) {
      do {
        auto p = name("parameter name");
        expect(":");
        auto &arg = f.params.emplace_back(Tag::Name, p.loc, p.text);
        arg.mut = eat("mut");
        arg.type = type();
      } while (eat(","));
      expect(")");
    }
    if (eat("->"))
      f.result = scalar();
    f.body = block();
    return f;
  }

public:
  /// Borrow the token stream for the duration of parsing.
  Parser(const std::vector<Token> &ts, Diagnostics &diag) : tokens(ts), d(diag) {}
  /// Recover from invalid signatures at the next function keyword.
  Program run() {
    Program p;
    while (!end()) {
      try {
        p.push_back(function());
      } catch (SyntaxError &) {
        while (!end() && current().text != "fn")
          next();
      }
    }
    return p;
  }
};
} // namespace
Program parse(const std::vector<Token> &tokens, Diagnostics &d) {
  return Parser(tokens, d).run();
}
} // namespace ax

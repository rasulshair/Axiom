#include "axiom/lexer.hpp"
#include <algorithm>
#include <array>
namespace ax {
namespace {
constexpr std::string_view keywords[] = {"fn",    "let", "mut",  "if",     "else",
                                         "while", "for", "in",   "return", "as",
                                         "i64",   "f64", "bool", "true",   "false"};
constexpr std::string_view pairs[] = {"->", "..", "==", "!=", "<=", ">=", "&&", "||"};
bool digit(char c) { return c >= '0' && c <= '9'; }
bool letter(char c) { return (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || c == '_'; }
} // namespace
std::vector<Token> lex(std::string_view src, Diagnostics &d) {
  std::vector<Token> tokens;
  Loc p;
  auto peek = [&](size_t n = 0) {
    return p.offset + n < src.size() ? src[p.offset + n] : '\0';
  };
  auto step = [&] {
    if (src[p.offset++] == '\n') {
      ++p.line;
      p.column = 1;
    } else
      ++p.column;
  };
  while (p.offset < src.size()) {
    Loc at = p;
    char c = peek();
    if (c == '/' && peek(1) == '/') {
      while (p.offset < src.size() && peek() != '\n')
        step();
      continue;
    }
    if (c == ' ' || c == '\n' || c == '\t' || c == '\r') {
      step();
      continue;
    }
    auto text = [&] { return src.substr(at.offset, p.offset - at.offset); };
    Kind k = Kind::Symbol;
    if (letter(c)) {
      while (letter(peek()) || digit(peek()))
        step();
      k = std::ranges::find(keywords, text()) == std::end(keywords) ? Kind::Name
                                                                    : Kind::Keyword;
    } else if (digit(c)) {
      k = Kind::Integer;
      while (digit(peek()))
        step();
      if (peek() == '.' && digit(peek(1))) {
        k = Kind::Float;
        step();
        while (digit(peek()))
          step();
      }
      if (peek() == 'e' || peek() == 'E') {
        k = Kind::Float;
        step();
        if (peek() == '+' || peek() == '-')
          step();
        if (!digit(peek()))
          d.error(at, "expected digits in exponent");
        while (digit(peek()))
          step();
      }
    } else if (std::ranges::find(pairs, src.substr(at.offset, 2)) != std::end(pairs)) {
      step();
      step();
    } else if (std::string_view("+-*/%()[]{},;:=!<>").find(c) != std::string_view::npos)
      step();
    else {
      d.error(at, "unexpected character");
      step();
      continue;
    }
    tokens.push_back({k, text(), at});
  }
  tokens.push_back({Kind::End, {}, p});
  return tokens;
}
void dumpTokens(std::ostream &out, const std::vector<Token> &tokens) {
  constexpr const char *labels[] = {"name", "keyword", "integer", "float", "symbol", "eof"};
  for (auto t : tokens)
    out << t.loc.line << ':' << t.loc.column << ' ' << labels[static_cast<int>(t.kind)]
        << ' ' << t.text << '\n';
}
} // namespace ax

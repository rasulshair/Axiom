#pragma once
#include <cstddef>
#include <cstdint>
#include <ostream>
#include <string>
#include <string_view>
#include <vector>
namespace ax {
struct Loc {
  size_t offset = 0, line = 1, column = 1;
};
struct Issue {
  Loc loc;
  std::string message;
};
struct Diagnostics {
  std::vector<Issue> errors;
  /// Cap cascading diagnostics to keep malformed input inexpensive.
  void error(Loc loc, std::string message);
  /// Return whether compilation should stop at the current phase.
  bool failed() const { return !errors.empty(); }
  /// Render file, line, column, source excerpt and caret.
  void render(std::ostream &out, std::string_view file, std::string_view source) const;
};
enum class Kind : std::uint8_t { Name, Keyword, Integer, Float, Symbol, End };
struct Token {
  Kind kind;
  std::string_view text;
  Loc loc;
};
/// Return a stream ending in EOF. Its views borrow the source buffer.
std::vector<Token> lex(std::string_view source, Diagnostics &d);
/// Dump one token per line in source order.
void dumpTokens(std::ostream &out, const std::vector<Token> &tokens);
} // namespace ax

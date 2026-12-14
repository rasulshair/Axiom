#include "axiom/lexer.hpp"
#include <utility>
namespace ax {
void Diagnostics::error(Loc loc, std::string message) {
  if (errors.size() < 20)
    errors.push_back({loc, std::move(message)});
}
void Diagnostics::render(std::ostream &out, std::string_view file,
                         std::string_view src) const {
  for (const auto &[at, msg] : errors) {
    out << file << ':' << at.line << ':' << at.column << ": error: " << msg << '\n';
    auto start = at.offset - (at.column - 1);
    out << src.substr(start, src.find('\n', start) - start) << '\n';
    for (size_t i = start; i < at.offset; ++i)
      out << (src[i] == '\t' ? '\t' : ' ');
    out << "^\n";
  }
  if (errors.size() == 20)
    out << "note: stopped after 20 errors\n";
}
} // namespace ax

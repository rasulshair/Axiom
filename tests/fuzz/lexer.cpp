#include "axiom/lexer.hpp"
#include <cstdint>
extern "C" int LLVMFuzzerTestOneInput(const uint8_t *data, size_t n) {
  ax::Diagnostics d;
  auto t = ax::lex({reinterpret_cast<const char *>(data), n}, d);
  if (t.empty() || t.back().kind != ax::Kind::End || t.back().loc.offset != n)
    __builtin_trap();
  return 0;
}

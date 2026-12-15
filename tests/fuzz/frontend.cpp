#include "axiom/sema.hpp"
extern "C" int LLVMFuzzerTestOneInput(const uint8_t *data, size_t n) {
  ax::Diagnostics d;
  auto tokens = ax::lex({reinterpret_cast<const char *>(data), n}, d);
  if (!d.failed()) {
    auto p = ax::parse(tokens, d);
    if (!d.failed())
      ax::analyze(p, d);
  }
  return 0;
}

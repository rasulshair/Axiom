#include "arrayrse_oracle.hpp"
extern "C" int LLVMFuzzerTestOneInput(const uint8_t *data, size_t size) {
  if (size <= 8)
    ax::test::checkArrayRSE({data, size});
  return 0;
}

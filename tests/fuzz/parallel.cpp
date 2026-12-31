#include "parallel_oracle.hpp"
extern "C" int LLVMFuzzerTestOneInput(const uint8_t *data, size_t size) {
  if (size <= 5)
    ax::test::checkParallel({data, size});
  return 0;
}

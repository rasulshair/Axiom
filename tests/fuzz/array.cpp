#include "array_oracle.hpp"
extern "C" int LLVMFuzzerTestOneInput(const uint8_t *data, size_t size) {
  if (size <= 16)
    ax::test::checkArrayExecution({data, size});
  return 0;
}

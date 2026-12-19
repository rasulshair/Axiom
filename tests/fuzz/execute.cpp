#include "execute_oracle.hpp"
extern "C" int LLVMFuzzerTestOneInput(const uint8_t *data, size_t size) {
  if (size <= 16)
    ax::test::checkGeneratedExecution({data, size});
  return 0;
}

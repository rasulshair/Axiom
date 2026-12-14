#include <llvm/Config/llvm-config.h>
#include <iostream>
#include <string_view>
int main(int argc, char **argv) {
  if (argc == 2 && std::string_view(argv[1]) == "--version") {
    std::cout << "axc " AX_VERSION " (LLVM " LLVM_VERSION_STRING ")\n";
    return 0;
  }
  return 1;
}

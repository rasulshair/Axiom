#include <iostream>
int main() {
  // Independent closed-form sum of the arithmetic progression i + 4.
  constexpr int n = 17, offset = 4;
  std::cout << n - 1 + offset << '\n' << n * (n - 1) / 2 + n * offset << '\n';
}

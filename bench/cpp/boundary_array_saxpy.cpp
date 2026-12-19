// Same repeated SAXPY, with automatic-duration array objects instead of vectors.
// Initialization and printing are outside timing.
#include <array>
#include <chrono>
#include <iomanip>
#include <iostream>

#ifndef EXTENT
#error EXTENT is required
#endif
#ifndef REPEATS
#error REPEATS is required
#endif

int main() {
  std::array<double, EXTENT> a{}, b{};
  for (int i = 0; i < EXTENT; ++i) {
    a[i] = static_cast<double>(i % 7 - 3);
    b[i] = static_cast<double>(i % 5 - 2);
  }
  auto start = std::chrono::steady_clock::now();
  for (int r = 0; r < REPEATS; ++r)
    for (int i = 0; i < EXTENT; ++i)
      b[i] = 3.0 * a[i] + b[i];
  const std::chrono::duration<double> elapsed = std::chrono::steady_clock::now() - start;
  std::cout << std::setprecision(17) << elapsed.count() << '\n';
  for (double x : b)
    std::cout << x << '\n';
}

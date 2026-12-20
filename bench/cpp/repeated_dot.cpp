#include <array>
#include <chrono>
#include <cstdio>

#ifndef EXTENT
#error define EXTENT
#endif
#ifndef REPEATS
#error define REPEATS
#endif

int main() {
  std::array<double, EXTENT> a{}, b{};
  for (int k = 0; k < EXTENT; ++k) {
    a[k] = k % 7 - 3;
    b[k] = k % 11 - 5;
  }
  double total = 0.0;
  const auto start = std::chrono::steady_clock::now();
  for (int rep = 0; rep < REPEATS; ++rep) {
    a[rep % EXTENT] += 1.0;
    double sum = 0.0;
    for (int k = 0; k < EXTENT; ++k)
      sum = sum + a[k] * b[k];
    total = total + sum;
  }
  const auto elapsed =
      std::chrono::duration<double>(std::chrono::steady_clock::now() - start);
  std::printf("%.17g\n%.17g\n", elapsed.count(), total);
  for (double v : a)
    std::printf("%.17g\n", v);
}

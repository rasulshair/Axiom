// The extra lane is a finite sentinel; this is a workload-specific control,
// not a general license to widen ordered floating-point operations.
#include <array>
#include <chrono>
#include <iomanip>
#include <iostream>
#ifndef STORAGE
#error STORAGE required
#endif
#ifndef ACTIVE
#error ACTIVE required
#endif
#ifndef REPEATS
#error REPEATS required
#endif

int main() {
  int bias = 0;
#ifdef AXIOM_OPAQUE_INPUT
  if (std::chrono::steady_clock::now().time_since_epoch() <
      std::chrono::steady_clock::duration::zero())
    bias = 1;
#endif
  std::array<double, STORAGE> a{}, b{};
  for (int i = 0; i < 31; ++i) {
    a[i] = static_cast<double>(i % 7 - 3 + bias);
    b[i] = static_cast<double>(i % 5 - 2);
  }
  if constexpr (STORAGE == 32) {
    a[31] = static_cast<double>(bias);
    b[31] = 12345.0;
  }
  auto start = std::chrono::steady_clock::now();
  for (int r = 0; r < REPEATS; ++r)
    for (int i = 0; i < ACTIVE; ++i)
      b[i] = 3.0 * a[i] + b[i];
  const std::chrono::duration<double> elapsed = std::chrono::steady_clock::now() - start;
  std::cout << std::setprecision(17) << elapsed.count() << '\n';
  for (int i = 0; i < 31; ++i)
    std::cout << b[i] << '\n';
  if constexpr (STORAGE == 32)
    std::cout << b[31] << '\n';
  else
    std::cout << 12345.0 << '\n';
  std::cout << bias << '\n';
}

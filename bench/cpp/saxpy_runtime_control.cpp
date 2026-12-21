// Matched SAXPY control: both variants print a bias marker outside timing.
#include <chrono>
#include <iomanip>
#include <iostream>
#include <vector>
#ifndef EXTENT
#error EXTENT is required
#endif
#ifndef REPEATS
#error REPEATS is required
#endif

int main() {
  int bias = 0;
#ifdef AXIOM_OPAQUE_INPUT
  if (std::chrono::steady_clock::now().time_since_epoch() <
      std::chrono::steady_clock::duration::zero())
    bias = 1;
#endif
  std::vector<double> a(EXTENT), b(EXTENT);
  for (int i = 0; i < EXTENT; ++i) {
    a[i] = static_cast<double>(i % 7 - 3 + bias);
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
  std::cout << bias << '\n';
}

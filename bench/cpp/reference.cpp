#include "kernels.hpp"
#include <chrono>
#include <iomanip>
#include <iostream>
namespace {
long long fact(long long n) { return n <= 1 ? 1 : n * fact(n - 1); }
int example(const std::string &name) {
  if (name == "factorial")
    std::cout << fact(10) << '\n';
  else if (name == "fit") {
    // Solve the normal equations independently of the centered Axiom version.
    constexpr double y[] = {1, 4, 3, 8, 9};
    double sx = 0, sy = 0, sxx = 0, sxy = 0;
    for (int x = 0; x < 5; ++x) {
      sx += x;
      sy += y[x];
      sxx += x * x;
      sxy += x * y[x];
    }
    const double slope = (5 * sxy - sx * sy) / (5 * sxx - sx * sx);
    const double intercept = (sy - slope * sx) / 5;
    std::cout << slope << '\n' << intercept << '\n' << intercept + 5 * slope << '\n';
  } else if (name == "mean") {
    // Recompute from individual readings instead of using the update formula.
    constexpr double readings[] = {2, 4, 6, 10};
    double total = 0;
    for (double x : readings)
      total += x;
    const double average = total / std::size(readings);
    std::cout << std::size(readings) << '\n'
              << average << '\n'
              << std::boolalpha << (average > 5.0) << '\n';
  } else if (name == "dot") {
    double sum = 0;
    for (int i = 1; i <= 4; i++)
      sum += double(i) * i;
    std::cout << sum << '\n';
  } else if (name == "matmul") {
    reference::Input input("matmul", 256);
    std::fill(input.a.begin(), input.a.end(), 0);
    std::fill(input.b.begin(), input.b.end(), 0);
    for (int i = 0; i < 256; i++) {
      input.a[i * 257] = 2;
      input.b[i * 257] = i;
    }
    input.run();
    std::cout << input.c[7 * 257] << '\n' << input.c[2 * 256 + 1] << '\n';
  } else if (name == "branches") {
    for (int i = 3; i >= -1; --i)
      std::cout << std::abs(i) << '\n';
    std::cout << std::boolalpha << (!false && (1 <= 2 || false)) << '\n'
              << std::sqrt(25.) + std::abs(-2.) << '\n'
              << std::min(4, 3) * std::max(2, 3) << '\n';
  } else
    return 2;
  return 0;
}
} // namespace
int main(int argc, char **argv) {
  if (argc != 3)
    return 2;
  std::cout << std::setprecision(17);
  if (std::string(argv[1]) == "example")
    return example(argv[2]);
  reference::Input input(argv[1], std::stoull(argv[2]));
  auto start = std::chrono::steady_clock::now();
  input.run();
  auto stop = std::chrono::steady_clock::now();
  std::cout << input.checksum() << '\n'
            << std::chrono::duration<double>(stop - start).count() << '\n';
}

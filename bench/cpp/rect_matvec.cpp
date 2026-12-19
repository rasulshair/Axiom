// Matched input, row-major storage and per-output operation order.
#include <chrono>
#include <iomanip>
#include <iostream>
#include <vector>

#if !defined(ROWS) || !defined(COLS) || !defined(REPEATS)
#error ROWS, COLS and REPEATS are required
#endif

int main() {
  std::vector<double> a(ROWS * COLS), x(COLS), y(ROWS);
  for (int i = 0; i < ROWS; ++i) {
    for (int k = 0; k < COLS; ++k)
      a[i * COLS + k] = static_cast<double>((i * COLS + k) % 7 - 3);
    y[i] = static_cast<double>(i % 5 - 2);
  }
  for (int k = 0; k < COLS; ++k)
    x[k] = static_cast<double>(k % 11 - 5);
  auto start = std::chrono::steady_clock::now();
  for (int r = 0; r < REPEATS; ++r)
#ifdef COLUMN_ORDER
    for (int k = 0; k < COLS; ++k)
      for (int i = 0; i < ROWS; ++i)
#else
    for (int i = 0; i < ROWS; ++i)
      for (int k = 0; k < COLS; ++k)
#endif
        y[i] = y[i] + a[i * COLS + k] * x[k];
  const std::chrono::duration<double> elapsed = std::chrono::steady_clock::now() - start;
  std::cout << std::setprecision(17) << elapsed.count() << '\n';
  for (double v : y)
    std::cout << v << '\n';
}

#include <array>
#include <chrono>
#include <cstdio>

#ifndef HEIGHT
#error define HEIGHT
#endif
#ifndef EXTENT
#error define EXTENT
#endif
#ifndef STEPS
#error define STEPS
#endif

constexpr int H = HEIGHT + 2, W = EXTENT + 2;
using Grid = std::array<double, H * W>;

static void step(const Grid &a, Grid &b) {
  for (int i = 1; i < H - 1; ++i)
    for (int j = 1; j < W - 1; ++j) {
      const int k = i * W + j;
      b[k] = (4.0 * a[k] + a[k - W] + a[k + W] + a[k - 1] + a[k + 1]) * 0.125;
    }
}

int main() {
  static_assert(STEPS > 0 && STEPS % 2 == 0 && STEPS <= 16);
  Grid a{}, b{};
  for (int i = 0; i < H; ++i)
    for (int j = 0; j < W; ++j) {
      const int k = i * W + j;
      a[k] = (7 * i + 11 * j + 3 * i * j) % 13 - 6;
      if (i == 0 || i == H - 1 || j == 0 || j == W - 1)
        b[k] = a[k];
    }
  const auto start = std::chrono::steady_clock::now();
  for (int pair = 0; pair < STEPS / 2; ++pair) {
    step(a, b);
    step(b, a);
  }
  const auto elapsed =
      std::chrono::duration<double>(std::chrono::steady_clock::now() - start);
  std::printf("%.17g\n", elapsed.count());
  constexpr double scale = static_cast<double>(1LL << (3 * STEPS));
  for (double v : a)
    std::printf("%lld\n", static_cast<long long>(v * scale));
}

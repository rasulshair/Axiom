#include <array>
#include <iomanip>
#include <iostream>
#include <string_view>

// Independent i-j-k scalar evaluation, with contraction disabled. This is
// a correctness oracle, not a timed C++ baseline or a copy of the tile loop.
int main(int argc, char **argv) {
  if (argc != 3)
    return 2;
  int n = 0;
  try {
    std::size_t end = 0;
    n = std::stoi(argv[1], &end);
    if (end != std::string_view(argv[1]).size() || n < 1 || n > 1024)
      return 2;
  } catch (const std::exception &) {
    return 2;
  }
  std::string_view pattern = argv[2];
  if (pattern != "ordinary" && pattern != "cancellation")
    return 2;
  constexpr std::array terms{1e20, 1., -1e20, 1.};
  std::cout << std::setprecision(17);
  for (int i = 0; i < n; ++i) {
    for (int j = 0; j < n; ++j) {
      double value = pattern == "ordinary" ? 0. : 3.;
      for (int k = 0; k < n; ++k) {
        double a =
            pattern == "ordinary" ? (i * n + k) % 7 : terms[k % 4] * (i % 2 ? -1. : 1.);
        double b = pattern == "ordinary" ? (k * n + j) % 5 : j % 3 - 1;
        value += a * b;
      }
      std::cout << value << '\n';
    }
  }
}

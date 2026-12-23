#include <iomanip>
#include <iostream>
#include <iterator>
int main() {
  // Independent shifted two-pass population variance: keep the large
  // offset out of the squared arithmetic rather than repeating Welford.
  constexpr double readings[] = {1000000000001., 1000000000003., 1000000000005.,
                                 1000000000007.};
  const double origin = readings[0];
  double shiftedTotal = 0;
  for (double value : readings)
    shiftedTotal += value - origin;
  const double shiftedMean = shiftedTotal / std::size(readings);
  double squares = 0;
  for (double value : readings) {
    const double centered = (value - origin) - shiftedMean;
    squares += centered * centered;
  }
  std::cout << std::setprecision(17) << origin + shiftedMean << '\n'
            << squares / std::size(readings) << '\n';
}

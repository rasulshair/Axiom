#pragma once
#include <algorithm>
#include <cmath>
#include <numeric>
#include <stdexcept>
#include <string>
#include <vector>
namespace reference {
using Buffer = std::vector<double>;
struct Input {
  std::string kind;
  size_t n;
  Buffer a, b, c;
  double result = 0;
  /// Initialize the same data, including zero stencil boundaries, as Axiom.
  Input(std::string name, size_t size)
      : kind(std::move(name)), n(size),
        a((kind == "matmul" || kind == "stencil") ? n * n : n) {
    if (kind != "max" && kind != "sum")
      b.resize(a.size());
    if (kind == "matmul")
      c.resize(n * n);
    for (size_t k = 0; k < a.size(); ++k) {
      if (kind == "stencil" && (k < n || k >= a.size() - n || k % n == 0 || k % n == n - 1))
        continue;
      a[k] = double(k % 7);
      if (!b.empty() && kind != "stencil")
        b[k] = double(k % 5);
    }
  }
  /// Execute the requested scalar-loop algorithm in one thread.
  void run() {
    double s = 0;
    if (kind == "matmul") {
      for (size_t i = 0; i < n; i++) {
        for (size_t k = 0; k < n; k++) {
          double x = a[i * n + k];
          for (size_t j = 0; j < n; j++)
            c[i * n + j] += x * b[k * n + j];
        }
      }
    } else if (kind == "stencil") {
      for (int pass = 0; pass < 10; pass++) {
        for (size_t i = 1; i + 1 < n; i++) {
          for (size_t j = 1; j + 1 < n; j++) {
            size_t k = i * n + j;
            b[k] = (4.0 * a[k] + a[k - n] + a[k + n] + a[k - 1] + a[k + 1]) * 0.125;
          }
        }
        a.swap(b);
      }
    } else if (kind == "dot") {
      for (size_t i = 0; i < n; i++)
        s += a[i] * b[i];
    } else if (kind == "saxpy") {
      for (size_t i = 0; i < n; i++)
        b[i] = 3.0 * a[i] + b[i];
    } else if (kind == "sum") {
      for (double x : a)
        s += x;
    } else if (kind == "max") {
      for (double x : a)
        s = std::fmax(s, x);
    } else
      throw std::invalid_argument("unknown kernel");
    result = s;
  }
  /// Consume the full output after stopping the algorithm timer.
  double checksum() const {
    if (kind == "matmul")
      return std::accumulate(c.begin(), c.end(), 0.0);
    if (kind == "saxpy")
      return std::accumulate(b.begin(), b.end(), 0.0);
    if (kind == "stencil")
      return std::accumulate(a.begin(), a.end(), 0.0);
    return result;
  }
};
} // namespace reference

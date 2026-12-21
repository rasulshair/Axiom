#pragma once
#include "axiom/array_rse.hpp"
#include "execute_oracle.hpp"
#include <algorithm>

namespace ax::test {
// Generate a bounded owned-array program and evaluate every element using a
// separate source-level model. Vary the proof's loop shape and value facts,
// rather than spending most mutations on invalid source text.
inline void checkArrayRSE(std::span<const uint8_t> bytes) {
  const auto get = [&](size_t i) { return i < bytes.size() ? unsigned(bytes[i]) : 0U; };
  const unsigned n = 2 + get(0) % 9;
  const unsigned mode = get(1) % 10;
  unsigned lo = get(2) % n, hi = lo + 1 + get(3) % (n - lo);
  unsigned idx = lo + get(4) % (hi - lo);
  if (mode == 1) {
    lo = 1;
    hi = n;
    idx = 0;
  } else if (mode == 2) {
    hi = lo;
  }
  const int64_t scale = 1 + get(5) % 4, bias = int64_t(get(6)) - 128;
  const unsigned mod = 1 + get(7) % 6;
  const auto value = [&](unsigned i) { return int64_t(i % mod) * scale + bias; };
  const auto literal = [](int64_t v) { return std::to_string(v) + ".0"; };
  const auto num = [](unsigned v) { return std::to_string(v); };
  std::string source = "fn main()->i64{let mut a:[f64;" + num(n) + "];";
  source += "for i in 0.." + num(n) + "{a[i]=123.0;}";
  auto range = num(lo) + ".." + num(hi);
  if (mode == 8) {
    source += "let mut upper=" + num(hi) + ";";
    range = num(lo) + "..upper";
  }
  std::string rhs = "((i%" + num(mod) + ")*" + std::to_string(scale) +
                    (bias < 0 ? "-" + std::to_string(-bias) : "+" + std::to_string(bias)) +
                    ") as f64";
  if (mode == 5 || mode == 6)
    rhs = mode == 5 ? "0.0" : "-0.0";
  if (mode == 9)
    rhs = "(9007199254740993+i) as f64";
  source += "for i in " + range + "{a[i]=" + rhs + ";";
  if (mode == 7)
    source += "a[i]=" + rhs + ";";
  source += "}";
  std::vector<double> expected(n, 123.0);
  for (unsigned i = lo; i < hi; ++i) {
    if (mode == 5 || mode == 6)
      expected[i] = mode == 5 ? 0.0 : -0.0;
    else if (mode == 9)
      expected[i] = double(INT64_C(9007199254740993) + i);
    else
      expected[i] = double(value(i));
  }
  const auto cell = "a[" + num(idx) + "]";
  if (mode == 4) {
    source += cell + "=987.0;";
    expected[idx] = 987.0;
  }
  auto update = literal(value(idx) + (mode == 3 ? 1 : 0));
  double next = double(value(idx) + (mode == 3 ? 1 : 0));
  if (mode == 5 || mode == 6) {
    const bool negative = (mode == 5) == bool(get(7) & 1);
    update = negative ? "-0.0" : "0.0";
    next = negative ? -0.0 : 0.0;
  }
  if (mode == 9) {
    auto integer = INT64_C(9007199254740993) + idx;
    update = literal(integer);
    next = double(integer);
  }
  source += cell + "=" + update + ";";
  expected[idx] = next;
  source += "for j in 0.." + num(n) + "{print(a[j]);}return 0;}";
  Execution model;
  model.stop = Stop::Returned;
  for (double x : expected)
    model.output.push_back(floatTrace(std::bit_cast<uint64_t>(x)));
  const auto original = graphFor(source);
  const auto originalResult = execute(original, 256);
  auto observable = originalResult;
  observable.blocks.clear();
  if (observable != model)
    std::abort();
  const auto count = [](const ir::Function &f, ir::Op op) {
    return std::count_if(f.code.begin(), f.code.end(),
                         [&](const auto &inst) { return inst.op == op; });
  };
  for (unsigned flags = 0; flags < 4; ++flags) {
    auto f = original;
    Diagnostics d;
    if ((flags & 1) && !ir::propagateConstants(f, d))
      std::abort();
    if ((flags & 2) && !ir::eliminateDeadStores(f, d))
      std::abort();
    const auto checks = count(f, ir::Op::CheckIndex);
    const auto stores = count(f, ir::Op::ArrayStore);
    const auto facts = ir::redundantArrayStores(f, d);
    if (!facts || !ir::eliminateRedundantArrayStores(f, d) || !ir::verify(f, d) ||
        d.failed() || count(f, ir::Op::CheckIndex) != checks ||
        count(f, ir::Op::ArrayStore) + std::ptrdiff_t(facts->size()) != stores ||
        execute(f, 256) != originalResult)
      std::abort();
    // Standalone proof should fire for known exact cases and refuse the
    // changed value, uncovered range, clobber and noncanonical loops.
    if (!flags) {
      const bool shouldRemove =
          mode == 0 || (mode == 5 && !(get(7) & 1)) || (mode == 6 && !(get(7) & 1));
      if (facts->size() != size_t(shouldRemove))
        std::abort();
    }
  }
}
} // namespace ax::test

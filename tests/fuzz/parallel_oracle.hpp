#pragma once
#include "axiom/parallel.hpp"
#include "execute_oracle.hpp"
#include <algorithm>

namespace ax::test {
// Whole-program alias proof: the call-site inventory, rather than formal
// parameter names alone, determines whether borrowed-array maps are safe.
inline void checkParallelCalls(unsigned n, unsigned count, unsigned mode, bool swapped) {
  const auto type = "[f64;" + std::to_string(n) + "]";
  const auto first = swapped ? "z" : "a";
  const auto second = swapped ? "a" : "z";
  std::string source = "fn kernel(a:" + type + ",z:mut " + type + "){for i in 0.." +
                       std::to_string(count) + "{z[i]=a[i];}}\n";
  if (mode == 2)
    source += "fn relay(a:mut " + type + ",z:mut " + type + "){kernel(" + first + "," +
              second + ");}\n";
  if (mode == 3)
    source += "fn relay(a:mut " + type + "){let mut z:" + type + ";kernel(" + first + "," +
              second + ");}\n";
  if (mode == 5)
    source += "fn relay(a:mut " + type + ",z:mut " + type +
              "){if true{kernel(a,z);}else{kernel(a,a);}}\n";
  source += "fn main()->i64{let mut a:" + type + ";let mut z:" + type + ";";
  switch (mode) {
  case 0:
    source += std::string("kernel(") + first + "," + second + ");";
    break;
  case 1:
    source += "kernel(a,a);";
    break;
  case 2:
    source += "relay(a,z);";
    break;
  case 3:
    source += "relay(a);";
    break;
  case 4:
    source += "kernel(a,z);kernel(a,a);";
    break;
  case 5:
    source += "relay(a,z);";
    break;
  default:
    std::abort();
  }
  source += "return 0;}";
  Diagnostics frontend;
  auto p = parse(lex(source, frontend), frontend);
  analyze(p, frontend);
  auto graphs = ir::lower(p, frontend);
  if (!graphs || frontend.failed())
    std::abort();
  for (unsigned flags = 0; flags < 4; ++flags) {
    auto copy = *graphs;
    Diagnostics d;
    for (auto &f : copy) {
      if ((flags & 1) && !ir::propagateConstants(f, d))
        std::abort();
      if ((flags & 2) && !ir::eliminateDeadStores(f, d))
        std::abort();
    }
    if (!ir::verify(copy, d) || d.failed())
      std::abort();
    auto loops = ir::parallelLoops(copy, d);
    if (d.failed() || loops.size() != 1 || loops[0].function != "kernel")
      std::abort();
    auto &l = loops[0];
    if (mode == 0 || mode == 3) {
      // Formal parameters stay distinct in the callee, even if the caller
      // swaps the actual storage roles. One forwarded reference plus one
      // fresh local array cannot alias in the verified language.
      if (l.reason != ir::ParallelReason::Eligible || l.count != count ||
          l.reads != std::vector<size_t>{0} || l.writes != std::vector<size_t>{1})
        std::abort();
    } else if (l.reason != ir::ParallelReason::Alias || l.count || !l.reads.empty() ||
               !l.writes.empty())
      std::abort();
  }
}

// Bounded valid programs: exercise combinations of extents, two independent
// outputs, source/target roles, casts, true dependence and observable traps.
inline void checkParallel(std::span<const uint8_t> bytes) {
  auto get = [&](size_t i) { return i < bytes.size() ? unsigned(bytes[i]) : 0U; };
  unsigned n = 2 + get(0) % 14, count = 1 + get(2) % n, m = get(1) % 18;
  int64_t bias = int64_t(get(3)) - 128;
  const bool swapped = bool(get(4) & 1);
  if (m >= 12) {
    checkParallelCalls(n, count, m - 12, swapped);
    return;
  }
  auto num = [](auto i) { return std::to_string(i); };
  const std::string a = swapped ? "b" : "a", b = swapped ? "a" : "b";
  std::string source = "fn main()->i64{\n";
  for (auto v : {"a", "b", "x", "y"})
    source += "let mut " + std::string(v) + ":[f64;" + num(n) + "];\n";
  source += "for i in 0.." + num(n) + "{a[i]=((i+" + num(bias + 128) + ")-128) as f64;}\n";
  source += "for i in 0.." + num(n) + "{b[i]=(-(i+1)) as f64;}\n";
  std::string lo = "0", hi = num(count);
  std::string body = "x[i]=" + a + "[i];y[i]=" + b + "[i];";
  if (m == 1)
    body = "x[i]=-(i as f64);y[i]=" + a + "[i];";
  if (m == 2)
    body = "x[i]=" + a + "[i];x[i]=" + b + "[i];y[i]=" + a + "[i];";
  if (m == 3)
    body = a + "[i]=" + b + "[i];x[i]=" + a + "[i];";
  if (m == 4)
    body = "x[0]=" + a + "[i];";
  if (m == 5) {
    hi = num(n - 1);
    body = "x[i+1]=" + a + "[i];";
  }
  if (m == 6)
    hi = num(n + 1);
  if (m == 7)
    body = "print(i);x[i]=" + a + "[i];";
  if (m == 8)
    body = "if i<" + num(count / 2) + "{x[i]=" + a + "[i];}";
  if (m == 9)
    lo = "1";
  if (m == 10)
    hi = "0";
  if (m == 11)
    body = "x[i]=" + a + "[i];print(0);";
  // The target loop starts on line 8. All other loops initialize/print.
  source += "for i in " + lo + ".." + hi + "{" + body + "}\n";
  for (auto v : {"a", "b", "x", "y"})
    source += "for j in 0.." + num(n) + "{print(" + std::string(v) + "[j]);}\n";
  source += "return 0;}";
  std::vector<double> av(n), bv(n), x(n), y(n);
  for (unsigned i = 0; i < n; ++i) {
    av[i] = double(int64_t(i) + bias);
    bv[i] = -double(i + 1);
  }
  auto &readA = swapped ? bv : av;
  auto &readB = swapped ? av : bv;
  Execution model;
  model.stop = Stop::Returned;
  unsigned begin = m == 9 ? 1 : 0;
  unsigned end = m == 5 ? n - 1 : m == 6 ? n : m == 10 ? 0 : count;
  for (unsigned i = begin; i < end; ++i) {
    if (m == 1) {
      x[i] = -double(i);
      y[i] = readA[i];
    } else if (m == 2) {
      x[i] = readB[i];
      y[i] = readA[i];
    } else if (m == 3) {
      readA[i] = readB[i];
      x[i] = readA[i];
    } else if (m == 4) {
      x[0] = readA[i];
    } else if (m == 5) {
      x[i + 1] = readA[i];
    } else if (m == 7) {
      model.output.push_back(num(i));
      x[i] = readA[i];
    } else if (m == 8) {
      if (i < count / 2)
        x[i] = readA[i];
    } else if (m == 11) {
      x[i] = readA[i];
      model.output.push_back("0");
    } else {
      x[i] = readA[i];
      y[i] = readB[i];
    }
  }
  if (m == 6) {
    // Language evaluates the assignment's destination check first.
    model.stop = Stop::Trap;
    model.bounds = true;
    model.index = n;
    model.extent = n;
    model.line = 8;
    const auto line = source.find("for i in 0.." + num(n + 1) + "{");
    model.column = unsigned(source.find("x[i]", line) - line + 3);
  } else {
    for (const auto &array : {av, bv, x, y})
      for (double value : array)
        model.output.push_back(floatTrace(std::bit_cast<uint64_t>(value)));
  }
  auto original = graphFor(source);
  const auto result = execute(original, 512);
  auto observed = result;
  observed.blocks.clear();
  if (observed != model)
    std::abort();

  for (unsigned mode = 0; mode < 4; ++mode) {
    auto f = original;
    Diagnostics d;
    if ((mode & 1) && !ir::propagateConstants(f, d))
      std::abort();
    if ((mode & 2) && !ir::eliminateDeadStores(f, d))
      std::abort();
    if (!ir::verify(f, d) || d.failed() || execute(f, 512) != result)
      std::abort();
    auto loops = ir::parallelLoops({f}, d);
    const auto target = std::find_if(loops.begin(), loops.end(),
                                     [](const auto &l) { return l.loc.line == 8; });
    if (d.failed() || target == loops.end())
      std::abort();
    if (m < 3) {
      std::vector<size_t> refs;
      for (size_t i = 0; i < f.code.size(); ++i)
        if (f.code[i].op == ir::Op::ArrayLocal)
          refs.push_back(i);
      if (refs.size() != 4)
        std::abort();
      std::vector<size_t> reads = m == 1 ? std::vector<size_t>{refs[swapped ? 1 : 0]}
                                         : std::vector<size_t>{refs[0], refs[1]};
      if (target->reason != ir::ParallelReason::Eligible || target->count != count ||
          target->reads != reads || target->writes != std::vector<size_t>{refs[2], refs[3]})
        std::abort();
    } else if (target->reason == ir::ParallelReason::Eligible || target->count ||
               !target->reads.empty() || !target->writes.empty())
      std::abort();
  }
}
} // namespace ax::test

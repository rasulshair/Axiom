#pragma once
#include "execute_oracle.hpp"
#include <array>

namespace ax::test {
// Model the generated source independently of the graph builder. Use small
// finite values and explicitly model negative zero and the first failed check.
inline void checkArrayExecution(std::span<const uint8_t> bytes) {
  std::string source = "fn main()->i64 {\nlet mut a:[f64;2,3];\nlet mut x=1;";
  std::array<double, 6> values{};
  int64_t x = 1;
  Execution expected;
  expected.stop = Stop::Returned;
  bool done = false;
  unsigned line = 3;
  auto print = [&](double value) {
    if (!done)
      expected.output.push_back(floatTrace(std::bit_cast<uint64_t>(value)));
  };
  for (auto byte : bytes) {
    ++line;
    const unsigned row = byte / 12 % 2, col = byte / 24 % 3;
    auto cell = row * 3 + col;
    auto r = std::to_string(row), c = std::to_string(col);
    const int64_t v = int(byte >> 4) - 8;
    auto num = std::to_string(v), f = num + ".0";
    auto access = "a[" + r + "," + c + "]";
    std::string text;
    auto trap = [&](uint64_t extent, std::string_view needle, unsigned offset) {
      if (!done) {
        expected.stop = Stop::Trap;
        expected.bounds = true;
        expected.index = x;
        expected.extent = extent;
        expected.line = line;
        expected.column = unsigned(text.find(needle)) + offset;
        done = true;
      }
    };
    switch (byte % 12) {
    case 0:
      text = access + "=" + f + ";";
      if (!done)
        values[cell] = double(v);
      break;
    case 1:
      text = "print(" + access + ");";
      print(values[cell]);
      break;
    case 2:
      text = "x=" + num + ";";
      if (!done)
        x = v;
      break;
    case 3:
      text = "if x>0 {" + access + "=" + f + ";}else{" + access + "=" +
             std::to_string(v + 1) + ".0;}";
      if (!done)
        values[cell] = double(x > 0 ? v : v + 1);
      break;
    case 4:
      text = "for i in 0..2 {let mut b:[f64;2];print(b[1]);b[1]=" + f + ";print(b[1]);}";
      for (int i = 0; i < 2; ++i) {
        print(0.0);
        print(double(v));
      }
      break;
    case 5:
      text = "if true {let mut snap=" + access + ";" + access + "=" + f + ";print(snap);}";
      print(values[cell]);
      if (!done)
        values[cell] = double(v);
      break;
    case 6:
      text = "print(a[x," + c + "]);";
      if (x < 0 || x >= 2)
        trap(2, "x,", 1);
      else
        print(values[unsigned(x) * 3 + col]);
      break;
    case 7:
      text = "a[" + r + ",x]=" + f + ";";
      if (x < 0 || x >= 3)
        trap(3, ",x", 2);
      else if (!done)
        values[row * 3 + unsigned(x)] = double(v);
      break;
    case 8:
      text = "if x==" + num + "{return x;}";
      if (!done && x == v) {
        expected.value = x;
        done = true;
      }
      break;
    case 9:
      text = "if true {let mut k=0;while k<2{let mut b:[f64;1];print(b[0]);"
             "b[0]=k as f64;print(b[0]);k=k+1;}}";
      for (int i = 0; i < 2; ++i) {
        print(0.0);
        print(double(i));
      }
      break;
    case 10:
      text = "if false {print(a[3,3]);}else{print(" + access + ");}";
      print(values[cell]);
      break;
    case 11:
      text = access + "=-0.0;print(" + access + ");";
      if (!done)
        values[cell] = -0.0;
      print(-0.0);
      break;
    }
    source += "\n" + text;
  }
  if (!done)
    expected.value = x;
  auto result = checkExecution(source + "\nreturn x;}", 512);
  // The source-level oracle doesn't depend on the compiler's block numbering.
  result.blocks.clear();
  if (result != expected)
    std::abort();
}
} // namespace ax::test

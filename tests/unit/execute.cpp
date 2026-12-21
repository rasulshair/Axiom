#include "../fuzz/array_oracle.hpp"
#include "../fuzz/arrayrse_oracle.hpp"
#include <gtest/gtest.h>
using namespace ax;
namespace {
using namespace ax::test;
TEST(ExecuteGraph, WrappingAndSignedRemainder) {
  auto result = execute(graphFor(
      "fn main()->i64{let x=9223372036854775807; print(x+1); print(-7%3); return -7/3;}"));
  EXPECT_EQ(result.output, (std::vector<std::string>{"-9223372036854775808", "-1"}));
  EXPECT_EQ(result.stop, Stop::Returned);
  EXPECT_EQ(result.value, -2);
}
TEST(ExecuteGraph, TrapsAfterPriorOutput) {
  auto result = execute(graphFor("fn main()->i64{print(2); return 1/0;}"));
  EXPECT_EQ(result.output, (std::vector<std::string>{"2"}));
  EXPECT_EQ(result.stop, Stop::Trap);
  EXPECT_EQ(result.line, 1U);
  auto overflow = execute(graphFor("fn main()->i64{return -9223372036854775808/-1;}"));
  EXPECT_EQ(overflow.stop, Stop::Trap);
  auto rem = execute(graphFor("fn main()->i64{return -9223372036854775808%-1;}"));
  EXPECT_EQ(rem.stop, Stop::Trap);
}
TEST(ExecuteGraph, ShortCircuitAndEarlyReturn) {
  const auto source = "fn main()->i64{let mut x=0; while x<8 {x=x+1; "
                      "if x==2 || 1/(x-2)>0 {print(x==2); return x;}} return 0;}";
  auto result = execute(graphFor(source));
  EXPECT_EQ(result.output, (std::vector<std::string>{"true"}));
  EXPECT_EQ(result.stop, Stop::Returned);
  EXPECT_EQ(result.value, 2);
  checkExecution(source);
}
TEST(ExecuteGraph, LoopBudgetAndChangingState) {
  const auto source =
      "fn main()->i64{let mut x=0; while true {print(x); x=x+1;} return 0;}";
  auto result = execute(graphFor(source), 6);
  EXPECT_EQ(result.output, (std::vector<std::string>{"0", "1"}));
  EXPECT_EQ(result.stop, Stop::Budget);
  checkExecution(source);
}
TEST(ExecuteGraph, DetectSemanticDifferenceInValidGraphs) {
  auto fn = graphFor("fn main()->i64{let mut x=0; x=3; print(x); return x;}");
  auto expected = execute(fn);
  Diagnostics d;
  ASSERT_TRUE(ir::propagateConstants(fn, d));
  ASSERT_EQ(expected, execute(fn));
  for (auto &inst : fn.code) {
    if (inst.op == ir::Op::Constant && inst.literal == "3") {
      inst.literal = "4";
    }
  }
  ASSERT_TRUE(ir::verify(fn, d));
  EXPECT_NE(expected, execute(fn));
}
TEST(ExecuteGraph, CompareAllPasses) {
  for (const std::vector<uint8_t> &data :
       std::vector<std::vector<uint8_t>>{{},
                                         {8, 6, 3},
                                         {11, 5, 10, 1},
                                         {12, 13, 9, 14, 15},
                                         {16, 17, 18, 19, 20, 21, 22, 23},
                                         {24, 25, 26, 27, 28, 29, 30, 31},
                                         {31, 5, 12, 0, 11}})
    checkGeneratedExecution(data);
}
TEST(ExecuteArrays, IndependentSourceModel) {
  for (const auto &data : std::vector<std::vector<uint8_t>>{{},
                                                            {0, 1, 11, 5, 1},
                                                            {4, 9, 4, 9},
                                                            {14, 6, 4},
                                                            {98, 7, 5, 1},
                                                            {3, 10, 8, 1},
                                                            {255, 254, 253, 252, 251, 250}})
    checkArrayExecution(data);
}
TEST(ExecuteArrays, DetectArrayDataChange) {
  auto graph =
      graphFor("fn main()->i64{let mut a:[f64;2];a[1]=-0.0;print(a[1]);return 0;}");
  auto expected = execute(graph);
  EXPECT_EQ(expected.output, (std::vector<std::string>{floatTrace(uint64_t{1} << 63)}));
  for (auto &inst : graph.code)
    if (inst.op == ir::Op::Constant && inst.type == F64)
      inst.literal = "2.0";
  Diagnostics d;
  ASSERT_TRUE(ir::verify(graph, d));
  EXPECT_NE(execute(graph), expected);
}
TEST(ExecuteArrays, InitializationProofOracle) {
  for (uint8_t mode = 0; mode < 10; ++mode)
    for (uint8_t sign = 0; sign < 2; ++sign)
      checkArrayRSE(std::array<uint8_t, 8>{5, mode, 1, 4, 2, 3, 120, sign});
  checkArrayRSE({});
}
} // namespace

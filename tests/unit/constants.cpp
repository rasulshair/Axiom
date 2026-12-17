#include "axiom/constants.hpp"
#include "axiom/sema.hpp"
#include <gtest/gtest.h>
#include <sstream>

using namespace ax;
namespace {
ir::Function graph(const std::string &source) {
  Diagnostics d;
  auto p = parse(lex(source, d), d);
  analyze(p, d);
  EXPECT_FALSE(d.failed());
  return ir::lower(p.front(), d).value();
}

TEST(Constants, RejectInvalidGraph) {
  auto fn = graph("fn main()->i64 {let mut x=2; return x;}");
  fn.code.back().operands = {1}; // A slot is not a returned scalar value.
  Diagnostics d;
  ASSERT_FALSE(ir::propagateConstants(fn, d));
  EXPECT_TRUE(d.failed());
  EXPECT_EQ(fn.code[2].op, ir::Op::Load);
}

TEST(Constants, ParameterAndReturnedArm) {
  auto fn = graph("fn pick(p: bool, n: i64)->i64 {let mut x=n; print(x); "
                  "if p {return n;} else {x=7;} return x;} fn main()->i64{return 0;}");
  Diagnostics d;
  ASSERT_TRUE(ir::propagateConstants(fn, d));
  // An unconstrained parameter cannot become a literal. The returning arm
  // has no edge to the final load, so the continuing arm determines it.
  EXPECT_EQ(fn.code[3].op, ir::Op::Load);
  auto ret = fn.code.back().operands.front();
  EXPECT_EQ(fn.code[ret].op, ir::Op::Constant);
  EXPECT_EQ(fn.code[ret].literal, "7");
}

TEST(Constants, UnknownLogicalJoin) {
  auto fn = graph(
      "fn pick(p: bool)->bool {let mut x=p && true; return x;} fn main()->i64{return 0;}");
  Diagnostics d;
  ASSERT_TRUE(ir::propagateConstants(fn, d));
  EXPECT_EQ(fn.code[fn.code.back().operands.front()].op, ir::Op::Load);
}

TEST(Constants, PreserveBareNegativeLiteralAndDoubleNegation) {
  auto fn = graph("fn main()->i64 {let mut x=-0.0; x=-x; print(x); return 0;}");
  Diagnostics d;
  ASSERT_TRUE(ir::propagateConstants(fn, d));
  EXPECT_EQ(fn.code[3].op, ir::Op::Constant);
  EXPECT_EQ(fn.code[3].literal, "-0.0");
  EXPECT_EQ(fn.code[6].op, ir::Op::Constant);
  EXPECT_EQ(fn.code[6].literal, "0.0");
}

TEST(Constants, PreserveTextDistinctionAtJoins) {
  auto fn = graph("fn main()->i64 {let mut x=0.0; if true {x=1.0;} "
                  "else {x=1.00;} print(x); return 0;}");
  Diagnostics d;
  ASSERT_TRUE(ir::propagateConstants(fn, d));
  // Equivalent spellings are allowed to lose precision, never to acquire a
  // value that one incoming edge lacks.
  EXPECT_EQ(fn.code[fn.code.size() - 4].op, ir::Op::Load);
}
TEST(Constants, KeepOnlyValuesNeededAcrossEdges) {
  std::string source = "fn f(flag:bool)->i64 {let mut x=1;";
  for (unsigned i = 0; i < 1000; ++i)
    source += "print(x); if flag {x=1;} else {x=1;}";
  auto fn = graph(source + "return x;} fn main()->i64{return 0;}");
  Diagnostics d;
  ir::ConstantStats stats;
  ASSERT_TRUE(ir::propagateConstants(fn, d, &stats));
  EXPECT_LE(stats.maxEntryFacts, 1U);
  EXPECT_LE(stats.totalEntryFacts, fn.starts.size());
  for (auto &inst : fn.code)
    EXPECT_NE(inst.op, ir::Op::Load);
}
TEST(Constants, KeepSnapshotAcrossBackEdge) {
  auto fn = graph("fn main()->i64{let mut x=7;let snapshot=x;x=9;"
                  "for i in 0..3 {print(snapshot);let mut y=snapshot;print(y);}"
                  "let mut z=snapshot;return z;}");
  Diagnostics d;
  ir::ConstantStats stats;
  ASSERT_TRUE(ir::propagateConstants(fn, d, &stats));
  EXPECT_EQ(fn.code[fn.code.back().operands.front()].op, ir::Op::Constant);
  EXPECT_EQ(fn.code[fn.code.back().operands.front()].literal, "7");
  for (auto &inst : fn.code)
    if (inst.op == ir::Op::Print) {
      EXPECT_EQ(fn.code[inst.operands.front()].op, ir::Op::Constant);
      EXPECT_EQ(fn.code[inst.operands.front()].literal, "7");
    }
}
} // namespace

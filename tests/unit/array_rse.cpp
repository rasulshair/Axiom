#include "axiom/array_rse.hpp"
#include "axiom/sema.hpp"
#include <gtest/gtest.h>
using namespace ax;
namespace {
ir::Function graph(std::string body) {
  Diagnostics d;
  auto p = parse(lex("fn main()->i64{" + body + " return 0;}", d), d);
  analyze(p, d);
  EXPECT_FALSE(d.failed());
  return ir::lower(p.front(), d).value();
}
constexpr auto program =
    "let mut a:[f64;4]; for i in 0..4 {a[i]=(i%3-1) as f64;} a[3]=-1.0;";
TEST(ArrayRSE, RemovesOnlyProvenStoreAndPreservesChecks) {
  auto fn = graph(program);
  Diagnostics d;
  auto facts = ir::redundantArrayStores(fn, d);
  ASSERT_TRUE(facts);
  ASSERT_EQ(facts->size(), 1U);
  auto store = *facts->begin();
  ASSERT_EQ(fn.code[store].op, ir::Op::ArrayStore);
  const auto original = fn.code;
  ASSERT_TRUE(ir::eliminateRedundantArrayStores(fn, d));
  ASSERT_TRUE(ir::verify(fn, d));
  EXPECT_EQ(fn.code.size(), original.size() - 1);
  for (size_t i = 0, k = 0; i < original.size(); ++i) {
    if (i == store)
      continue;
    EXPECT_EQ(fn.code[k].op, original[i].op);
    EXPECT_EQ(fn.code[k].loc.line, original[i].loc.line);
    EXPECT_EQ(fn.code[k].loc.column, original[i].loc.column);
    for (size_t j = 0; j < original[i].operands.size(); ++j) {
      auto arg = original[i].operands[j];
      EXPECT_EQ(fn.code[k].operands[j], arg - size_t(arg > store));
    }
    ++k;
  }
  EXPECT_TRUE(ir::eliminateRedundantArrayStores(fn, d));
  EXPECT_EQ(fn.code.size(), original.size() - 1);
}
TEST(ArrayRSE, RejectsMalformedGraphWithoutPartialRewrite) {
  auto fn = graph(program);
  fn.code.back().operands = {fn.code.size()};
  const auto count = fn.code.size();
  Diagnostics d;
  EXPECT_FALSE(ir::eliminateRedundantArrayStores(fn, d));
  EXPECT_TRUE(d.failed());
  EXPECT_EQ(fn.code.size(), count);
  EXPECT_EQ(fn.code.back().operands, (std::vector<size_t>{count}));
}
TEST(ArrayRSE, RejectsNonunitInduction) {
  auto fn = graph(program);
  // Work on a locally valid graph with a different step.
  for (size_t i = 0; i < fn.code.size(); ++i)
    if (fn.code[i].op == ir::Op::Back) {
      ASSERT_EQ(fn.code[i - 3].literal, "1");
      fn.code[i - 3].literal = "2";
    }
  Diagnostics d;
  ASSERT_TRUE(ir::verify(fn, d));
  ASSERT_TRUE(ir::redundantArrayStores(fn, d));
  EXPECT_TRUE(ir::redundantArrayStores(fn, d)->empty());
}
TEST(ArrayRSE, KeepsUnknownPriorElementValue) {
  auto fn = graph("let mut a:[f64;4]; for i in 0..4 {a[i]=a[i]+0.0;} a[3]=0.0;");
  Diagnostics d;
  ASSERT_TRUE(ir::redundantArrayStores(fn, d));
  EXPECT_TRUE(ir::redundantArrayStores(fn, d)->empty());
}

// A refusal must leave the graph intact, including the operations which
// may trap. Checking only store count would miss an accidental partial edit.
void expectUnchanged(std::string body) {
  auto fn = graph(std::move(body));
  auto original = fn;
  Diagnostics d;
  auto facts = ir::redundantArrayStores(fn, d);
  ASSERT_TRUE(facts);
  EXPECT_TRUE(facts->empty());
  ASSERT_TRUE(ir::eliminateRedundantArrayStores(fn, d));
  ASSERT_TRUE(ir::verify(fn, d));
  EXPECT_EQ(fn.starts, original.starts);
  ASSERT_EQ(fn.code.size(), original.code.size());
  for (size_t i = 0; i < fn.code.size(); ++i) {
    const auto &a = fn.code[i];
    const auto &b = original.code[i];
    EXPECT_EQ(a.op, b.op);
    EXPECT_EQ(a.type, b.type);
    EXPECT_EQ(a.loc.line, b.loc.line);
    EXPECT_EQ(a.loc.column, b.loc.column);
    EXPECT_EQ(a.operands, b.operands);
    EXPECT_EQ(a.literal, b.literal);
    EXPECT_EQ(a.targets, b.targets);
    EXPECT_EQ(a.writable, b.writable);
    EXPECT_EQ(a.dimension, b.dimension);
  }
}
TEST(ArrayRSE, RefusesIntegerOverflowInProof) {
  expectUnchanged("let mut a:[f64;4]; for i in 0..4 {a[i]=((9223372036854775807+i)%7) as "
                  "f64;} a[1]=-1.0;");
  expectUnchanged("let mut a:[f64;4]; for i in 0..4 {a[i]=((-9223372036854775808-i)%7) as "
                  "f64;} a[1]=0.0;");
  expectUnchanged("let mut a:[f64;4]; for i in 0..4 {a[i]=((9223372036854775807*i)%7) as "
                  "f64;} a[2]=-2.0;");
}
TEST(ArrayRSE, RefusesTrappingRemainderInProof) {
  expectUnchanged("let mut a:[f64;4]; for i in 0..4 {a[i]=(7%(i-1)) as f64;} a[1]=0.0;");
  expectUnchanged("let mut a:[f64;4]; for i in 0..4 {a[i]=(-9223372036854775808%(i-2)) as "
                  "f64;} a[1]=0.0;");
}
TEST(ArrayRSE, RefusesExpressionBeyondProofBudget) {
  std::string zero = "0";
  for (int depth = 0; depth < 7; ++depth)
    zero = "(" + zero + "+" + zero + ")";
  expectUnchanged("let mut a:[f64;4]; for i in 0..4 {a[i]=(i+" + zero +
                  ") as f64;} a[2]=2.0;");
}
} // namespace

#include "axiom/parallel.hpp"
#include "../fuzz/parallel_oracle.hpp"
#include "axiom/sema.hpp"
#include <algorithm>
#include <array>
#include <gtest/gtest.h>
#include <sstream>
using namespace ax;
namespace {
using ir::ParallelReason;
std::vector<ir::ParallelLoop> inspect(std::string_view source) {
  Diagnostics d;
  auto p = parse(lex(source, d), d);
  analyze(p, d);
  if (d.failed()) {
    std::ostringstream errors;
    d.render(errors, "fixture", source);
    ADD_FAILURE() << errors.str();
    return {};
  }
  auto graph = ir::lower(p, d);
  if (!graph || d.failed()) {
    ADD_FAILURE() << "failed to lower test";
    return {};
  }
  auto out = ir::parallelLoops(*graph, d);
  EXPECT_FALSE(d.failed());
  return out;
}
std::string local(std::string_view loop) {
  return "fn main()->i64 {let a:[f64;17];let b:[f64;17];let mut z:[f64;17];"
         "let mut sum=0.0;" +
         std::string(loop) + " return 0;}";
}
void rejected(std::string_view loop, ParallelReason reason) {
  auto result = inspect(local(loop));
  ASSERT_EQ(result.size(), 1U);
  EXPECT_EQ(result[0].reason, reason);
  EXPECT_EQ(result[0].count, 0U);
  EXPECT_TRUE(result[0].reads.empty());
  EXPECT_TRUE(result[0].writes.empty());
}
TEST(ParallelProof, LocalElementwise) {
  auto r = inspect(local("for i in 0..17 {z[i]=a[i]+2.0*b[i];}"));
  ASSERT_EQ(r.size(), 1U);
  EXPECT_EQ(r[0].reason, ParallelReason::Eligible);
  EXPECT_EQ(r[0].count, 17U);
  EXPECT_EQ(r[0].reads.size(), 2U);
  EXPECT_EQ(r[0].writes.size(), 1U);
}
TEST(ParallelProof, ElementwiseWithIndexCast) {
  auto r = inspect(local("for i in 0..11 {z[i]=-(i as f64)+a[i];}"));
  ASSERT_EQ(r.size(), 1U);
  EXPECT_EQ(r[0].reason, ParallelReason::Eligible);
  EXPECT_EQ(r[0].count, 11U);
}
TEST(ParallelProof, DistinctBorrowedArrays) {
  auto r =
      inspect("fn kernel(a:[f64;17], z:mut [f64;17]) "
              "{for i in 0..17 {z[i]=a[i]*2.0;}}"
              "fn main()->i64 {let x:[f64;17];let mut z:[f64;17];kernel(x,z);return 0;}");
  ASSERT_EQ(r.size(), 1U);
  EXPECT_EQ(r[0].function, "kernel");
  EXPECT_EQ(r[0].reason, ParallelReason::Eligible);
}
TEST(ParallelProof, RepeatedBorrowedReference) {
  auto r = inspect("fn kernel(a:[f64;17], z:mut [f64;17]) "
                   "{for i in 0..17 {z[i]=a[i]*2.0;}}"
                   "fn main()->i64 {let mut x:[f64;17];kernel(x,x);return 0;}");
  ASSERT_EQ(r.size(), 1U);
  EXPECT_EQ(r[0].reason, ParallelReason::Alias);
}
TEST(ParallelProof, ForwardedUncertainReferences) {
  auto r =
      inspect("fn kernel(a:[f64;17], z:mut [f64;17]) "
              "{for i in 0..17 {z[i]=a[i]*2.0;}}"
              "fn relay(a:[f64;17],z:mut [f64;17]){kernel(a,z);}"
              "fn main()->i64 {let x:[f64;17];let mut z:[f64;17];relay(x,z);return 0;}");
  ASSERT_EQ(r.size(), 1U);
  EXPECT_EQ(r[0].reason, ParallelReason::Alias);
}
TEST(ParallelProof, ConstantOutputAndRangeBounds) {
  rejected("for i in 0..17 {z[0]=a[i];}", ParallelReason::Bounds);
  rejected("for i in 0..18 {z[i]=a[i];}", ParallelReason::Bounds);
  rejected("for i in 1..17 {z[i]=a[i];}", ParallelReason::Bounds);
  rejected("for i in 0..0 {z[i]=a[i];}", ParallelReason::Bounds);
}
TEST(ParallelProof, DynamicBoundAndRank) {
  auto r = inspect("fn f(n:i64, a:[f64;17], z:mut [f64;17]) "
                   "{for i in 0..n {z[i]=a[i];}}"
                   "fn main()->i64{let a:[f64;17];let mut z:[f64;17];f(17,a,z);return 0;}");
  ASSERT_EQ(r.size(), 1U);
  EXPECT_EQ(r[0].reason, ParallelReason::Bounds);
  r = inspect("fn main()->i64{let mut z:[f64;2,17];for i in 0..17{z[0,i]=1.0;}return 0;}");
  ASSERT_EQ(r.size(), 1U);
  EXPECT_EQ(r[0].reason, ParallelReason::Bounds);
}
TEST(ParallelProof, ShiftedIndexAndTraps) {
  rejected("for i in 0..16 {z[i+1]=a[i];}", ParallelReason::Effects);
  rejected("for i in 0..17 {z[i]=(1/i) as f64;}", ParallelReason::Effects);
  rejected("for i in 0..17 {z[i]=a[i]/b[i];}", ParallelReason::Effects);
}
TEST(ParallelProof, RecurrencesAndEffects) {
  rejected("for i in 0..17 {sum=sum+a[i];z[i]=sum;}", ParallelReason::Effects);
  rejected("for i in 0..17 {z[i]=z[i]+a[i];}", ParallelReason::Alias);
  rejected("for i in 0..17 {print(a[i]);z[i]=a[i];}", ParallelReason::Effects);
  rejected("for i in 0..17 {let c:[f64;17];z[i]=c[i];}", ParallelReason::Effects);
  rejected("for i in 0..17 {z[i]=sqrt(a[i]);}", ParallelReason::Effects);
}
TEST(ParallelProof, UnsupportedControlFlow) {
  rejected("for i in 0..17 {if i<10 {z[i]=a[i];}}", ParallelReason::Shape);
  rejected("while sum<10.0 {sum=sum+1.0;}", ParallelReason::Shape);
}
TEST(ParallelProof, EmptyWorkRejected) {
  rejected("for i in 0..17 {a[i];}", ParallelReason::Effects);
}
TEST(ParallelProof, IndependentLoops) {
  auto r = inspect(local("for i in 0..17 {z[i]=a[i];} for j in 0..17 {z[j]=b[j];}"));
  ASSERT_EQ(r.size(), 2U);
  for (auto &loop : r)
    EXPECT_EQ(loop.reason, ParallelReason::Eligible);
}
TEST(ParallelProof, VerifiedGraphExposesHeaderSnapshot) {
  Diagnostics d;
  auto p = parse(lex(local("for i in 0..17 {z[i]=a[i];}"), d), d);
  analyze(p, d);
  ASSERT_FALSE(d.failed());
  auto graph = ir::lower(p, d);
  ASSERT_TRUE(graph);
  // The verified graph may have a use of a header-defined SSA snapshot
  // after the loop even though source induction variables are scoped.
  auto &fn = graph->front();
  ASSERT_GE(fn.starts.size(), 4U);
  size_t index = fn.starts[1];
  ASSERT_EQ(fn.code[index].op, ir::Op::Load);
  fn.code.back().operands = {index};
  ASSERT_TRUE(ir::verify(*graph, d));
  auto r = ir::parallelLoops(*graph, d);
  ASSERT_EQ(r.size(), 1U);
  EXPECT_EQ(r[0].reason, ParallelReason::Shape);
}
TEST(ParallelProof, VerifiedUnknownOutsideScalarCapture) {
  Diagnostics d;
  auto source = "fn main()->i64{let a:[f64;17];let mut z:[f64;17];"
                "let value=sqrt(4.0);for i in 0..17 {z[i]=a[i];}return 0;}";
  auto p = parse(lex(source, d), d);
  analyze(p, d);
  auto graph = ir::lower(p, d);
  ASSERT_TRUE(graph);
  auto &fn = graph->front();
  auto it = std::find_if(fn.code.begin(), fn.code.end(),
                         [](const auto &inst) { return inst.op == ir::Op::Sqrt; });
  ASSERT_NE(it, fn.code.end());
  size_t capture = static_cast<size_t>(it - fn.code.begin());
  for (auto &inst : fn.code)
    if (inst.op == ir::Op::ArrayStore)
      inst.operands.back() = capture;
  ASSERT_TRUE(ir::verify(*graph, d));
  auto r = ir::parallelLoops(*graph, d);
  ASSERT_EQ(r.size(), 1U);
  EXPECT_EQ(r[0].reason, ParallelReason::Effects);
}
TEST(ParallelProof, VerifiedNonunitBackEdge) {
  Diagnostics d;
  auto p = parse(lex(local("for i in 0..17 {z[i]=a[i];}"), d), d);
  analyze(p, d);
  auto graph = ir::lower(p, d);
  ASSERT_TRUE(graph);
  auto &fn = graph->front();
  ASSERT_GE(fn.starts.size(), 4U);
  auto &step = fn.code[fn.starts[3] - 4];
  ASSERT_EQ(step.op, ir::Op::Constant);
  step.literal = "2";
  ASSERT_TRUE(ir::verify(*graph, d));
  auto r = ir::parallelLoops(*graph, d);
  ASSERT_EQ(r.size(), 1U);
  EXPECT_EQ(r[0].reason, ParallelReason::Shape);
}
TEST(ParallelProof, MalformedGraph) {
  Diagnostics d;
  auto p = parse(lex(local("for i in 0..17 {z[i]=a[i];}"), d), d);
  analyze(p, d);
  ASSERT_FALSE(d.failed());
  auto graph = ir::lower(p, d);
  ASSERT_TRUE(graph);
  for (auto &inst : graph->front().code)
    if (inst.op == ir::Op::CheckIndex) {
      inst.operands[1] = 999999;
      break;
    }
  EXPECT_TRUE(ir::parallelLoops(*graph, d).empty());
  EXPECT_TRUE(d.failed());
}
TEST(ParallelProof, BoundedGeneratedLocalOracle) {
  // Always exercise the local positive and counterexample shapes in normal
  // CI; both reference roles and partial/full extents vary deterministically.
  for (uint8_t mode = 0; mode < 12; ++mode)
    for (uint8_t swap = 0; swap < 2; ++swap)
      for (uint8_t extent : {uint8_t{0}, uint8_t{13}}) {
        const std::array<uint8_t, 5> input{extent, mode, extent, 120, swap};
        ax::test::checkParallel(input);
      }
}
TEST(ParallelProof, GeneratedBorrowedCallSiteOracle) {
  // Whole-program alias facts must remain conservative at every call site,
  // including two forwarded arguments and repeated references.
  for (uint8_t mode = 12; mode < 18; ++mode)
    for (uint8_t swap = 0; swap < 2; ++swap)
      for (uint8_t extent : {uint8_t{0}, uint8_t{13}}) {
        const std::array<uint8_t, 5> input{extent, mode, extent, 120, swap};
        ax::test::checkParallel(input);
      }
}
} // namespace

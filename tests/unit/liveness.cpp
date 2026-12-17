#include "axiom/liveness.hpp"
#include "../fuzz/flow_oracle.hpp"
#include "axiom/sema.hpp"
#include <gtest/gtest.h>
#include <sstream>
using namespace ax;
namespace {
ir::Function graph(const std::string &body) {
  Diagnostics d;
  auto source = "fn main() -> i64 { " + body + " }";
  auto p = parse(lex(source, d), d);
  analyze(p, d);
  EXPECT_FALSE(d.failed());
  return ir::lower(p.front(), d).value();
}
TEST(Liveness, RejectUnreachableBlock) {
  auto fn = graph("if true {return 1;} else {return 2;}");
  fn.code[1].op = ir::Op::Goto;
  fn.code[1].operands.clear();
  fn.code[1].targets = {2};
  Diagnostics d;
  EXPECT_FALSE(ir::liveness(fn, d));
  ASSERT_TRUE(d.failed());
  EXPECT_NE(d.errors.front().message.find("unreachable"), std::string::npos);
}
TEST(Liveness, RewriteBeforeRead) {
  auto fn = graph("let mut x=0; x=2; x=3; print(x); x=4; return 0;");
  Diagnostics d;
  auto data = ir::liveness(fn, d);
  ASSERT_TRUE(data);
  EXPECT_EQ(data->deadStores, (ir::Ids{3, 9}));
  EXPECT_EQ(data->prints, (ir::Ids{7}));
  EXPECT_TRUE(data->in[0].empty());
  EXPECT_TRUE(data->out[0].empty());
}
TEST(Liveness, BothArmsKillOldValue) {
  auto fn = graph("let mut x=0; x=1; if true {x=2;} else {x=3;} return x;");
  Diagnostics d;
  auto data = ir::liveness(fn, d);
  ASSERT_TRUE(data);
  EXPECT_EQ(data->deadStores, (ir::Ids{3}));
  EXPECT_TRUE(data->out[0].empty());
  EXPECT_EQ(data->in.back(), (ir::Ids{1}));
}
TEST(Liveness, BackEdgeCarriesOnlyReadOnNextIteration) {
  auto fn = graph("let mut x=0; while true {print(x); x=1;} return 0;");
  Diagnostics d;
  auto data = ir::liveness(fn, d);
  ASSERT_TRUE(data);
  EXPECT_TRUE(data->deadStores.empty());
  EXPECT_EQ(data->out[2], (ir::Ids{1}));
  EXPECT_TRUE(data->in.back().empty());
}
TEST(Liveness, TrapClassification) {
  auto fn = graph("let a=2.0/0.0; let b=3%0; let c=1/0; return 0;");
  Diagnostics d;
  auto data = ir::liveness(fn, d);
  ASSERT_TRUE(data);
  EXPECT_EQ(data->mayTrap, (ir::Ids{5, 8}));
}
TEST(Liveness, CallsConservativelyMayTrap) {
  Diagnostics d;
  const auto source = "fn f()->i64{print(1);return 0;}"
                      "fn main()->i64{let mut x=0;x=f();x=2;return 0;}";
  auto p = parse(lex(source, d), d);
  analyze(p, d);
  auto graphs = ir::lower(p, d);
  ASSERT_TRUE(graphs);
  auto &fn = graphs->back();
  auto facts = ir::liveness(fn, d);
  ASSERT_TRUE(facts);
  EXPECT_EQ(facts->calls, (ir::Ids{2}));
  EXPECT_EQ(facts->mayTrap, facts->calls);
  ASSERT_TRUE(ir::eliminateDeadStores(fn, d));
  ASSERT_TRUE(ir::verify(*graphs, d));
  EXPECT_EQ(ir::liveness(fn, d)->calls, (ir::Ids{2}));
}
TEST(Liveness, ClockReadSurvivesDeadStore) {
  auto fn = graph("let mut x=0.0; x=clock(); x=1.0; return 0;");
  Diagnostics d;
  auto facts = ir::liveness(fn, d);
  ASSERT_TRUE(facts);
  EXPECT_EQ(facts->calls, (ir::Ids{2}));
  EXPECT_EQ(facts->mayTrap, facts->calls);
  EXPECT_EQ(facts->deadStores.size(), 2U);
  ASSERT_TRUE(ir::eliminateDeadStores(fn, d));
  EXPECT_EQ(ir::liveness(fn, d)->calls, (ir::Ids{2}));
}
TEST(Liveness, VoidCallsRemainPotentiallyTrapping) {
  Diagnostics d;
  auto p = parse(lex("fn show(){print(7);} fn main()->i64{show();return 0;}", d), d);
  analyze(p, d);
  auto fn = ir::lower(p.back(), d);
  ASSERT_TRUE(fn);
  auto facts = ir::liveness(*fn, d);
  ASSERT_TRUE(facts);
  EXPECT_EQ(facts->calls, (ir::Ids{0}));
  EXPECT_EQ(facts->mayTrap, facts->calls);
  ASSERT_TRUE(ir::eliminateDeadStores(*fn, d));
  EXPECT_EQ(fn->code.front().op, ir::Op::CallVoid);
}
TEST(Liveness, RejectUnsupportedWithoutPartialOutput) {
  Diagnostics d;
  auto p =
      parse(lex("fn f()->i64{return 1;} fn main()->i64{let a:[f64;2];a;return 0;}", d), d);
  analyze(p, d);
  ASSERT_FALSE(d.failed());
  p.back().body->at(1).at(0).tag = Tag::Block; // Unsupported internal expression.
  std::ostringstream buf;
  ir::dumpLiveness(buf, p, d);
  EXPECT_TRUE(d.failed());
  EXPECT_TRUE(buf.str().empty());
}
TEST(DeadStores, RemapRemovedBlockHeadAndOperands) {
  auto fn =
      graph("let a=2; let mut x=0; if true {x=a; x=4;} else {x=3;} print(x); return x;");
  Diagnostics d;
  auto before = ir::liveness(fn, d);
  ASSERT_TRUE(before);
  ASSERT_TRUE(before->deadStores.contains(fn.starts[1]));
  auto oldSize = fn.code.size();
  ASSERT_TRUE(ir::eliminateDeadStores(fn, d));
  EXPECT_EQ(fn.code.size(), oldSize - 1);
  EXPECT_EQ(fn.code[fn.starts[1]].op, ir::Op::Constant);
  ASSERT_TRUE(ir::verify(fn, d));
  ASSERT_TRUE(ir::eliminateDeadStores(fn, d));
  EXPECT_EQ(fn.code.size(), oldSize - 1);
}
TEST(DeadStores, KeepTrapAndLoopCarriedValue) {
  auto fn = graph("let mut x=0; while x<2 { print(x); x=x+1; } x=3%0; return 0;");
  Diagnostics d;
  ASSERT_TRUE(ir::eliminateDeadStores(fn, d));
  auto after = ir::liveness(fn, d);
  ASSERT_TRUE(after);
  EXPECT_EQ(after->mayTrap.size(), 1U);
  EXPECT_EQ(after->prints.size(), 1U);
  EXPECT_TRUE(after->deadStores.empty());
  size_t stores = 0;
  for (const auto &inst : fn.code)
    if (inst.op == ir::Op::Store)
      ++stores;
  EXPECT_EQ(stores, 1U);
}
TEST(DeadStores, RejectInvalidInputBeforeRewriting) {
  auto fn = graph("let mut x=0; x=1; return 0;");
  fn.code.back().operands = {3};
  Diagnostics d;
  auto size = fn.code.size();
  EXPECT_FALSE(ir::eliminateDeadStores(fn, d));
  EXPECT_TRUE(d.failed());
  EXPECT_EQ(fn.code.size(), size);
}
TEST(Liveness, CompareForwardPathsWithBackwardFacts) {
  for (const std::vector<uint8_t> &input : std::vector<std::vector<uint8_t>>{
           {},
           {8, 6, 3},
           {11, 5, 10, 1},
           {12, 13, 9, 14, 15},
           {0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15}})
    ax::test::checkFlow(input);
}
} // namespace

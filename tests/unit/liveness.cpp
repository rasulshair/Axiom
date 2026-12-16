#include "axiom/liveness.hpp"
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
TEST(Liveness, RejectUnsupportedWithoutPartialOutput) {
  Diagnostics d;
  auto p =
      parse(lex("fn f()->i64{return 1;} fn main()->i64{let a:[f64;2];return 0;}", d), d);
  analyze(p, d);
  ASSERT_FALSE(d.failed());
  std::ostringstream buf;
  ir::dumpLiveness(buf, p, d);
  EXPECT_TRUE(d.failed());
  EXPECT_TRUE(buf.str().empty());
}
} // namespace

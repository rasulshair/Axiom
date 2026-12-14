#include "axiom/ast.hpp"
#include <gtest/gtest.h>
using namespace ax;
TEST(Parser, Recovery) {
  Diagnostics d;
  auto p = parse(lex("fn x() { let = 0; return +; } fn y() {}", d), d);
  EXPECT_EQ(d.errors.size(), 2U);
  EXPECT_EQ(p.size(), 2U);
}
TEST(Parser, LeftAssociative) {
  Diagnostics d;
  auto p = parse(lex("fn main() -> i64 { return 4-3-2; }", d), d);
  ASSERT_FALSE(d.failed());
  const auto &e = p.at(0).body->at(0).at(0);
  EXPECT_EQ(e.at(0).text, "-");
  EXPECT_EQ(e.at(1).text, "2");
}

#include "axiom/opt.hpp"
#include "axiom/sema.hpp"
#include <gtest/gtest.h>
using namespace ax;
TEST(Optimizer, Identities) {
  Diagnostics d;
  auto p = parse(
      lex("fn f(x: i64) -> i64 {return ((x+0)*1)+(x*0);} fn main() -> i64 {return f(7);}",
          d),
      d);
  analyze(p, d);
  ASSERT_FALSE(d.failed());
  fold(p);
  EXPECT_EQ(p[0].body->at(0).at(0).tag, Tag::Name);
}
TEST(Optimizer, PreservesNonFiniteAndCalls) {
  Diagnostics d;
  auto p = parse(
      lex("fn main() -> i64 {print(0.0*(0.0/0.0)); let v = clock(); return 0;}", d), d);
  analyze(p, d);
  ASSERT_FALSE(d.failed());
  fold(p);
  eliminate(p);
  EXPECT_EQ(p[0].body->kids.size(), 3U);
  EXPECT_EQ(p[0].body->at(0).at(0).at(0).tag, Tag::Binary);
}

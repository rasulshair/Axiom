#include "axiom/sema.hpp"
#include <gtest/gtest.h>
using namespace ax;
TEST(Sema, ForwardCallAndShadow) {
  Diagnostics d;
  auto p = parse(lex("fn main() -> i64 { let n = 2; if true {let n = true; print(n);} "
                     "return f(n); } fn f(x: i64) -> i64 {return x;}",
                     d),
                 d);
  ASSERT_FALSE(d.failed());
  analyze(p, d);
  EXPECT_FALSE(d.failed());
  EXPECT_NE(p[0].body->at(0).id, p[0].body->at(1).at(1).at(0).id);
}
TEST(Sema, BuiltinsAndCasts) {
  Diagnostics d;
  auto p = parse(lex("fn main() -> i64 { let v = sqrt(3 as f64); print(max(v,abs(-4.0))); "
                     "print(clock()); return min(2,3); }",
                     d),
                 d);
  analyze(p, d);
  EXPECT_FALSE(d.failed());
  EXPECT_EQ(p[0].body->at(0).type, F64);
}

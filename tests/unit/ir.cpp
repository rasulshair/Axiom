#include "axiom/ir.hpp"
#include "axiom/sema.hpp"
#include <gtest/gtest.h>
#include <sstream>
using namespace ax;
namespace {
using ir::Op;
ir::Function product() {
  return {"product",
          I64,
          {},
          {{Op::Param, I64, {}, {}, {}},
           {Op::Constant, I64, {}, {}, "7"},
           {Op::Mul, I64, {12, 3, 5}, {0, 1}, {}},
           {Op::Return, Void, {}, {2}, {}}}};
}
void invalid(const ir::Function &fn, const std::string &message) {
  Diagnostics d;
  EXPECT_FALSE(ir::verify(fn, d));
  ASSERT_EQ(d.errors.size(), 1U);
  EXPECT_NE(d.errors[0].message.find(message), std::string::npos);
}
TEST(IR, DefinitionOrder) {
  auto fn = product();
  Diagnostics d;
  EXPECT_TRUE(ir::verify(fn, d));
  fn.code[2].operands[1] = 2;
  EXPECT_FALSE(ir::verify(fn, d));
  ASSERT_EQ(d.errors.size(), 1U);
  EXPECT_EQ(d.errors[0].loc.line, 3U);
  EXPECT_EQ(d.errors[0].loc.column, 5U);
  fn.code[2].operands[1] = 999;
  invalid(fn, "earlier definition");
}
TEST(IR, ArityAndTypes) {
  auto fn = product();
  fn.code[2].operands.clear();
  invalid(fn, "operands");
  fn = product();
  fn.code[0].type = F64;
  invalid(fn, "operands");
  fn = product();
  fn.code[2].type = Bool;
  invalid(fn, "operands");
}
TEST(IR, ConstantAndParameter) {
  auto fn = product();
  fn.code[1].literal = "7x";
  invalid(fn, "constant");
  fn.code[1].literal = "9223372036854775808";
  invalid(fn, "constant");
  fn = product();
  std::swap(fn.code[0], fn.code[1]);
  invalid(fn, "parameter");
}
TEST(IR, Terminator) {
  auto fn = product();
  fn.result = F64;
  invalid(fn, "return");
  fn = product();
  fn.code.push_back(fn.code[0]);
  invalid(fn, "return");
  fn.code.clear();
  invalid(fn, "return");
}
TEST(IR, UnsupportedOperandsPreserveShortCircuit) {
  Diagnostics d;
  auto program = parse(
      lex("fn test(a: bool) -> bool {return a && 1/0 == 0;} fn main()->i64{return 0;}", d),
      d);
  analyze(program, d);
  ASSERT_FALSE(d.failed());
  std::ostringstream out;
  ir::dump(out, program, d);
  EXPECT_TRUE(d.failed());
  EXPECT_TRUE(out.str().empty());
}
TEST(IR, MetadataAndResult) {
  auto fn = product();
  fn.code[0].loc.line = 0;
  invalid(fn, "source location");
  fn = product();
  fn.code[0].type = Void;
  invalid(fn, "scalar result");
  fn = product();
  fn.code[2].literal = "unexpected";
  invalid(fn, "constant");
}
TEST(IR, TypedOperands) {
  auto fn = product();
  fn.code[2].op = Op::ToF64;
  fn.code[2].operands = {1};
  invalid(fn, "operands");
  fn = product();
  for (size_t i = 0; i < 3; ++i)
    fn.code[i].type = F64;
  fn.result = F64;
  fn.code[2].op = Op::Rem;
  invalid(fn, "operands");
  fn.code[1].literal = "nan";
  invalid(fn, "constant");
}
TEST(IR, ComparisonOperands) {
  auto fn = product();
  fn.result = Bool;
  auto &compare = fn.code[2];
  compare.op = Op::Less;
  invalid(fn, "operands");
  compare.type = Bool;
  Diagnostics d;
  ASSERT_TRUE(ir::verify(fn, d));
  fn.code[0].type = F64;
  invalid(fn, "operands");
  compare.op = Op::Equal;
  invalid(fn, "operands");
  fn.code[0].type = Bool;
  fn.code[1].type = Bool;
  fn.code[1].literal = "false";
  EXPECT_TRUE(ir::verify(fn, d));
  compare.op = Op::GreaterEqual;
  invalid(fn, "operands");
  compare.operands.clear();
  invalid(fn, "operands");
}
TEST(IR, UnsupportedSourceForms) {
  for (const auto *source :
       {"fn f() {}", "fn f(a: [f64; 2]) -> f64 {return a[0];}",
        "fn f() -> i64 {let mut x=0;return x;}", "fn f() -> i64 {let x=abs(-1);return x;}",
        "fn f(a:bool) -> bool {return a || false;}"}) {
    Diagnostics d;
    auto p = parse(lex(std::string(source) + " fn main()->i64{return 0;}", d), d);
    analyze(p, d);
    ASSERT_FALSE(d.failed()) << source;
    std::ostringstream out;
    ir::dump(out, p, d);
    EXPECT_TRUE(d.failed()) << source;
    EXPECT_TRUE(out.str().empty());
  }
}
} // namespace

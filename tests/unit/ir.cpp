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
TEST(IR, ShortCircuitGuardsDivision) {
  Diagnostics d;
  auto program = parse(
      lex("fn test(a: bool) -> bool {return a && 1/0 == 0;} fn main()->i64{return 0;}", d),
      d);
  analyze(program, d);
  ASSERT_FALSE(d.failed());
  std::ostringstream out;
  ir::dump(out, program, d);
  ASSERT_FALSE(d.failed());
  EXPECT_LT(out.str().find("br %0"), out.str().find("div %"));
  EXPECT_NE(out.str().find("div %"), std::string::npos);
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
TEST(IRBuiltins, RejectInvalidSignatures) {
  auto fn = product();
  auto &op = fn.code[2];
  op.op = Op::Sqrt;
  invalid(fn, "operands");
  op.type = F64;
  op.operands = {0};
  invalid(fn, "operands");
  fn.code[0].type = F64;
  fn.result = F64;
  Diagnostics d;
  EXPECT_TRUE(ir::verify(fn, d));
  op.op = Op::Clock;
  invalid(fn, "operands");
  op.operands.clear();
  EXPECT_TRUE(ir::verify(fn, d));
  op.type = I64;
  fn.result = I64;
  invalid(fn, "operands");

  fn = product();
  fn.code[2].op = Op::Abs;
  invalid(fn, "operands");
  fn.code[2].operands = {0};
  EXPECT_TRUE(ir::verify(fn, d));
  fn.code[2].type = Bool;
  invalid(fn, "operands");

  fn = product();
  fn.code[2].op = Op::Min;
  EXPECT_TRUE(ir::verify(fn, d));
  fn.code[2].op = Op::Max;
  fn.code[0].type = F64;
  invalid(fn, "operands");
}
TEST(IRArrays, DiscardReferenceWithoutLoad) {
  for (const auto *source : {"fn f(a: [f64; 2]) -> f64 {a;return a[0];}",
                             "fn f() -> i64 {let mut x:[f64;2];x;return 0;}"}) {
    Diagnostics d;
    auto p = parse(lex(std::string(source) + " fn main()->i64{return 0;}", d), d);
    analyze(p, d);
    ASSERT_FALSE(d.failed()) << source;
    std::ostringstream out;
    ir::dump(out, p, d);
    EXPECT_FALSE(d.failed()) << source;
    EXPECT_FALSE(out.str().empty());
  }
}
ir::Function branch() {
  return {"either",
          Bool,
          {},
          {{Op::Param, Bool, {}, {}, {}},
           {Op::Branch, Void, {}, {0}, {}, {1, 2}},
           {Op::Constant, Bool, {}, {}, "true"},
           {Op::Jump, Void, {}, {2}, {}, {3}},
           {Op::Jump, Void, {}, {0}, {}, {3}},
           {Op::Join, Bool, {}, {}, {}},
           {Op::Return, Void, {}, {5}, {}}},
          {0, 2, 4, 5}};
}
TEST(IR, BranchTargets) {
  auto fn = branch();
  Diagnostics d;
  ASSERT_TRUE(ir::verify(fn, d));
  fn.code[1].targets = {1, 4};
  invalid(fn, "target");
  fn.code[1].targets = {1, 1};
  invalid(fn, "target");
  fn.code[1].targets = {0, 1};
  invalid(fn, "target");
  fn.code[1].targets.clear();
  invalid(fn, "target");
  fn = branch();
  fn.code[1].targets = {1, 3};
  invalid(fn, "join");
}
TEST(IR, BlockBoundaries) {
  auto fn = branch();
  fn.starts = {0, 2, 2, 5};
  invalid(fn, "block");
  fn.starts = {0, 2, 4, 99};
  invalid(fn, "block");
  fn.starts.clear();
  invalid(fn, "block");
  fn = branch();
  fn.starts[1] = 1;
  invalid(fn, "terminator");
  fn = branch();
  fn.code[0].targets = {2};
  invalid(fn, "target");
}
TEST(IR, Dominance) {
  auto fn = branch();
  fn.code[4].operands = {2};
  invalid(fn, "dominate");
  fn = branch();
  fn.code.back().operands = {2};
  invalid(fn, "dominate");
  fn.code.back().operands = {3};
  invalid(fn, "definition");
  fn.code.back().operands = {0};
  Diagnostics d;
  EXPECT_TRUE(ir::verify(fn, d));
}
TEST(IR, JoinArguments) {
  auto fn = branch();
  fn.code[2].type = I64;
  fn.code[2].literal = "1";
  invalid(fn, "operands");
  fn = branch();
  fn.code[5].type = I64;
  invalid(fn, "operands");
  fn = branch();
  fn.code[5].op = Op::Constant;
  fn.code[5].literal = "false";
  invalid(fn, "join");
  fn = branch();
  fn.code[0].op = Op::Join;
  invalid(fn, "join");
}
TEST(IR, PlainContinuation) {
  ir::Function fn{"select",
                  Bool,
                  {},
                  {{Op::Param, Bool, {}, {}, {}},
                   {Op::Branch, Void, {}, {0}, {}, {1, 2}},
                   {Op::Goto, Void, {}, {}, {}, {2}},
                   {Op::Return, Void, {}, {0}, {}}},
                  {0, 2, 3}};
  Diagnostics d;
  ASSERT_TRUE(ir::verify(fn, d));
  fn.code[2].operands = {0};
  invalid(fn, "operands");
  fn.code[2].operands.clear();
  fn.code[2].targets = {1};
  invalid(fn, "target");
  fn.code[2].targets = {2};
  fn.code[1].op = Op::Goto;
  fn.code[1].operands.clear();
  fn.code[1].targets = {2};
  invalid(fn, "unreachable");
}
TEST(IR, UnsupportedArmDoesNotPrintAPrefix) {
  for (const auto *arm :
       {"if true {let a:[f64;2];a;return 0;}", "if true {let a:[f64;1];a;print(a[0]);}",
        "if false {return 1;} else {let a:[f64;2];a;}"}) {
    Diagnostics d;
    std::string src = std::string("fn probe()->bool {return true;} fn main()->i64 {") +
                      arm + "return 0;}";
    auto p = parse(lex(src, d), d);
    analyze(p, d);
    ASSERT_FALSE(d.failed());
    // The source is valid. Inject an unsupported internal expression after
    // semantic analysis to exercise the builder's all-or-nothing diagnostic.
    auto invalidate = [&](auto &&self, Node &n) -> bool {
      if (n.tag == Tag::Eval && n.at(0).type.base == Base::Array) {
        n.at(0).tag = Tag::Block;
        return true;
      }
      for (auto &child : n.kids)
        if (self(self, *child))
          return true;
      return false;
    };
    ASSERT_TRUE(invalidate(invalidate, *p.back().body));
    std::ostringstream out;
    ir::dump(out, p, d);
    EXPECT_TRUE(d.failed());
    EXPECT_TRUE(out.str().empty());
  }
}
TEST(IR, BackEdgeRequiresDominatingHeader) {
  ir::Function fn{"loop",
                  I64,
                  {},
                  {{Op::Constant, Bool, {}, {}, "false"},
                   {Op::Goto, Void, {}, {}, {}, {1}},
                   {Op::Branch, Void, {}, {0}, {}, {2, 3}},
                   {Op::Back, Void, {}, {}, {}, {1}},
                   {Op::Constant, I64, {}, {}, "0"},
                   {Op::Return, Void, {}, {4}, {}}},
                  {0, 2, 3, 4}};
  Diagnostics d;
  ASSERT_TRUE(ir::verify(fn, d));
  for (auto target : {0U, 2U, 3U, 5U}) {
    fn.code[3].targets = {target};
    invalid(fn, "back edge");
  }
  fn.code[3].targets = {1};
  fn.code[1] = {Op::Branch, Void, {}, {0}, {}, {1, 2}};
  invalid(fn, "dominate");
  fn.code[1] = {Op::Goto, Void, {}, {}, {}, {1}};
  fn.code[3].op = Op::Goto;
  invalid(fn, "forward");
}
TEST(IR, BackEdgeCannotBypassJoinArguments) {
  auto fn = branch();
  fn.code.pop_back();
  fn.code.push_back({Op::Branch, Void, {}, {5}, {}, {4, 5}});
  fn.starts.push_back(fn.code.size());
  fn.code.push_back({Op::Back, Void, {}, {}, {}, {3}});
  fn.starts.push_back(fn.code.size());
  fn.code.push_back({Op::Return, Void, {}, {5}, {}});
  invalid(fn, "back edge");
}
TEST(IR, SlotAndValueOperandsAreDistinct) {
  ir::Function fn{"local",
                  I64,
                  {},
                  {{Op::Constant, I64, {}, {}, "7"},
                   {Op::Slot, I64, {}, {0}, {}},
                   {Op::Store, Void, {}, {1, 0}, {}},
                   {Op::Load, I64, {}, {1}, {}},
                   {Op::Return, Void, {}, {3}, {}}}};
  Diagnostics d;
  ASSERT_TRUE(ir::verify(fn, d));
  auto bad = fn;
  bad.code[4].operands = {1};
  invalid(bad, "slot");
  bad = fn;
  bad.code[3].operands = {0};
  invalid(bad, "slot");
  bad = fn;
  bad.code[2].operands = {1, 1};
  invalid(bad, "slot");
  bad = fn;
  bad.code[3].type = F64;
  invalid(bad, "operands");
  bad = fn;
  bad.code[1].operands.clear();
  invalid(bad, "operands");
  bad = fn;
  bad.code[0] = {Op::Constant, Bool, {}, {}, "true"};
  bad.code[1].type = Bool;
  bad.code[2].operands = {1, 0};
  bad.code[3].type = Bool;
  bad.result = Bool;
  EXPECT_TRUE(ir::verify(bad, d));
  bad.code.insert(bad.code.begin() + 2, {Op::Constant, I64, {}, {}, "1"});
  bad.code[3].operands = {1, 2};
  invalid(bad, "operands");
}
TEST(IR, PrintIsAnEffect) {
  auto fn = product();
  fn.code.insert(fn.code.begin() + 3, {Op::Print, Void, {}, {2}, {}});
  Diagnostics d;
  EXPECT_TRUE(ir::verify(fn, d));
  fn.code[4].operands = {3};
  invalid(fn, "earlier definition");
  fn.code[4].operands = {2};
  fn.code[3].type = I64;
  invalid(fn, "operands");
  fn.code[3].type = Void;
  fn.code[3].operands.clear();
  invalid(fn, "operands");
  fn.code[3].operands = {1, 2};
  invalid(fn, "operands");
}
TEST(IR, VerifiedGraphAccess) {
  Diagnostics d;
  auto p = parse(lex("fn f(a:bool) -> bool {return !a;} fn main()->i64 {return 0;}", d), d);
  analyze(p, d);
  ASSERT_FALSE(d.failed());
  auto graph = ir::lower(p[0], d);
  ASSERT_TRUE(graph);
  ASSERT_EQ(graph->code.size(), 3U);
  EXPECT_EQ(graph->code[1].op, Op::Not);
  EXPECT_TRUE(ir::verify(*graph, d));
  graph->code[1].operands.clear();
  invalid(*graph, "operands");
  // A caller cannot damage the original AST through the returned graph.
  EXPECT_TRUE(ir::lower(p[0], d));
}
} // namespace

extern "C" int LLVMFuzzerTestOneInput(const uint8_t *data, size_t size);
ir::Graphs callGraphs() {
  Diagnostics d;
  auto p = parse(lex("fn main()->i64{let a=7;let b=true; return f(a,b);}"
                     "fn f(x:i64,y:bool)->i64{if y{return x;}return 0;}",
                     d),
                 d);
  analyze(p, d);
  EXPECT_FALSE(d.failed());
  return ir::lower(p, d).value();
}
TEST(IRCalls, VerifyCalleeAndSignature) {
  auto graphs = callGraphs();
  auto &call = graphs.front().code[2];
  ASSERT_EQ(call.op, Op::Call);
  Diagnostics d;
  ASSERT_TRUE(ir::verify(graphs, d));
  auto reject = [&](const std::string &message) {
    Diagnostics error;
    EXPECT_FALSE(ir::verify(graphs, error));
    ASSERT_EQ(error.errors.size(), 1U);
    EXPECT_NE(error.errors.front().message.find(message), std::string::npos);
  };
  const auto original = call;
  call.literal = "not_defined";
  EXPECT_TRUE(ir::verify(graphs.front(), d)); // Local checks do not have signatures.
  reject("unknown IR call target");
  call.literal.clear();
  reject("missing call target");
  call = original;
  call.operands.pop_back();
  reject("signature mismatch");
  call = original;
  std::swap(call.operands[0], call.operands[1]);
  reject("argument type mismatch");
  call = original;
  // Preserve local validity while modifying the callee's signature.
  auto &callee = graphs.back();
  const auto originalCallee = callee;
  callee.code.insert(callee.code.begin(), {Op::Param, I64, {}, {}, {}});
  for (auto &inst : callee.code)
    for (auto &operand : inst.operands)
      ++operand;
  for (size_t b = 1; b < callee.starts.size(); ++b)
    ++callee.starts[b];
  ASSERT_TRUE(ir::verify(callee, d));
  reject("signature mismatch");
  callee = originalCallee;
  callee.result = Bool;
  callee.starts = {0};
  callee.code = {{Op::Param, I64, {}, {}, {}},
                 {Op::Param, Bool, {}, {}, {}},
                 {Op::Return, Void, {}, {1}, {}}};
  ASSERT_TRUE(ir::verify(callee, d));
  reject("signature mismatch");
}
TEST(IRCalls, RequireNativeEntrySignature) {
  auto graphs = callGraphs();
  graphs.front().name = "other";
  Diagnostics d;
  EXPECT_FALSE(ir::verify(graphs, d));
  ASSERT_EQ(d.errors.size(), 1U);
  EXPECT_NE(d.errors.front().message.find("main()"), std::string::npos);
}
TEST(IRCalls, RejectDuplicateSymbols) {
  auto graphs = callGraphs();
  graphs.push_back(graphs.back());
  Diagnostics d;
  EXPECT_FALSE(ir::verify(graphs, d));
  ASSERT_EQ(d.errors.size(), 1U);
  EXPECT_NE(d.errors.front().message.find("duplicate IR function"), std::string::npos);
}
TEST(IRProcedures, VoidCallAndReturnHaveNoValue) {
  Diagnostics d;
  auto p = parse(lex("fn noop(){} fn main()->i64{noop();return 0;}", d), d);
  analyze(p, d);
  auto graphs = ir::lower(p, d);
  ASSERT_TRUE(graphs);
  const auto &noop = graphs->front();
  EXPECT_EQ(noop.result, Void);
  ASSERT_EQ(noop.code.size(), 1U);
  EXPECT_EQ(noop.code.front().op, Op::Return);
  EXPECT_TRUE(noop.code.front().operands.empty());
  auto &main = graphs->back();
  ASSERT_EQ(main.code.front().op, Op::CallVoid);
  EXPECT_EQ(main.code.front().type, Void);
  auto original = main;
  main.code.front().type = I64;
  invalid(main, "operands");
  main = original;
  main.code.back().operands = {0};
  invalid(main, "earlier definition");
  main = original;
  main.code.front().op = Op::Call;
  main.code.front().type = I64;
  ASSERT_TRUE(ir::verify(main, d));
  EXPECT_FALSE(ir::verify(*graphs, d));
  ASSERT_EQ(d.errors.size(), 1U);
  EXPECT_NE(d.errors.front().message.find("signature mismatch"), std::string::npos);
}
TEST(IRProcedures, RejectValueOnVoidReturn) {
  ir::Function fn{
      "show", Void, {}, {{Op::Param, I64, {}, {}, {}}, {Op::Return, Void, {}, {}, {}}}};
  Diagnostics d;
  ASSERT_TRUE(ir::verify(fn, d));
  fn.code.back().operands = {0};
  invalid(fn, "return operands");
}
TEST(IRCalls, PreserveGraphAndVerifyAfterPasses) {
  auto source = "fn main()->i64{let mut x=0;x=f();x=1;return x;}"
                "fn f()->i64{print(7);return 8;}";
  Diagnostics d;
  auto p = parse(lex(source, d), d);
  analyze(p, d);
  auto optimized = ir::lower(p, d, true, true);
  ASSERT_TRUE(optimized);
  ASSERT_TRUE(ir::verify(*optimized, d));
  unsigned calls = 0, stores = 0;
  for (auto &i : optimized->front().code) {
    calls += i.op == Op::Call;
    stores += i.op == Op::Store;
  }
  EXPECT_EQ(calls, 1U);
  EXPECT_EQ(stores, 0U);
}
TEST(IRArrays, VerifyCheckedShapeAndMutability) {
  const Type matrix{Base::Array, 2, 3};
  ir::Function fn{"read",
                  F64,
                  {},
                  {{Op::Param, matrix, {}, {}, {}, {}, true},
                   {Op::Constant, I64, {}, {}, "1"},
                   {Op::CheckIndex, I64, {}, {0, 1}, {}},
                   {Op::CheckIndex, I64, {}, {0, 1}, {}, {}, false, 1},
                   {Op::Constant, F64, {}, {}, "7.0"},
                   {Op::ArrayStore, Void, {}, {0, 2, 3, 4}, {}},
                   {Op::ArrayLoad, F64, {}, {0, 2, 3}, {}},
                   {Op::Return, Void, {}, {6}, {}}}};
  Diagnostics d;
  ASSERT_TRUE(ir::verify(fn, d));
  auto bad = fn;
  bad.code[5].operands[1] = 1;
  invalid(bad, "operands");
  bad = fn;
  bad.code[5].operands[1] = 3;
  invalid(bad, "operands");
  bad = fn;
  bad.code[0].writable = false;
  invalid(bad, "operands");
  bad = fn;
  bad.code[0].type.rows = UINT64_MAX;
  invalid(bad, "array reference");
  bad = fn;
  bad.code[3].dimension = 2;
  invalid(bad, "operands");
  bad = fn;
  bad.code[4].writable = true;
  invalid(bad, "metadata");
}
TEST(IRArrays, RejectInconsistentOwnership) {
  const Type vector{Base::Array, 8193, 0};
  ir::Function fn{"main",
                  I64,
                  {},
                  {{Op::ArrayLocal, vector, {}, {}, {}, {}, true},
                   {Op::Constant, I64, {}, {}, "0"},
                   {Op::CheckIndex, I64, {}, {0, 1}, {}},
                   {Op::ArrayLoad, F64, {}, {0, 2}, {}},
                   {Op::ArrayEnd, Void, {}, {0}, {}},
                   {Op::Return, Void, {}, {1}, {}}}};
  Diagnostics d;
  ASSERT_TRUE(ir::verify(fn, d));
  auto bad = fn;
  bad.code.erase(bad.code.begin() + 4);
  invalid(bad, "remains live");
  bad = fn;
  bad.code[0].op = Op::Param;
  invalid(bad, "operands");
  bad = fn;
  bad.code[3] = {Op::ArrayEnd, Void, {}, {0}, {}};
  invalid(bad, "outside its lifetime");
  bad = fn;
  bad.code[2] = {Op::ArrayEnd, Void, {}, {0}, {}};
  bad.code[3] = {Op::CheckIndex, I64, {}, {0, 1}, {}};
  invalid(bad, "outside its lifetime");
}
TEST(IRArrays, RejectMismatchedJoinAndBackEdge) {
  const Type arr{Base::Array, 1, 0};
  ir::Function fn{"p",
                  Void,
                  {},
                  {{Op::ArrayLocal, arr, {}, {}, {}},
                   {Op::Param, Bool, {}, {}, {}},
                   {Op::Branch, Void, {}, {1}, {}, {1, 2}},
                   {Op::ArrayEnd, Void, {}, {0}, {}},
                   {Op::Goto, Void, {}, {}, {}, {2}},
                   {Op::Return, Void, {}, {}, {}}},
                  {0, 3, 5}};
  // Replace the invalid late parameter with a constant.
  fn.code[1] = {Op::Constant, Bool, {}, {}, "true"};
  invalid(fn, "lifetime differs");
  fn = {"p",
        Void,
        {},
        {{Op::ArrayLocal, arr, {}, {}, {}},
         {Op::Goto, Void, {}, {}, {}, {1}},
         {Op::Constant, Bool, {}, {}, "true"},
         {Op::Branch, Void, {}, {2}, {}, {2, 3}},
         {Op::ArrayEnd, Void, {}, {0}, {}},
         {Op::Back, Void, {}, {}, {}, {1}},
         {Op::ArrayEnd, Void, {}, {0}, {}},
         {Op::Return, Void, {}, {}, {}}},
        {0, 2, 4, 6}};
  invalid(fn, "lifetime differs");
}
TEST(IRArrays, VerifyReferenceArguments) {
  Diagnostics d;
  auto p = parse(lex("fn fill(a:mut [f64;2]){a[0]=1.0;} "
                     "fn main()->i64{let mut x:[f64;2];fill(x);return 0;}",
                     d),
                 d);
  analyze(p, d);
  auto graphs = ir::lower(p, d);
  ASSERT_TRUE(graphs);
  auto &main = graphs->back();
  main.code.front().writable = false;
  EXPECT_FALSE(ir::verify(*graphs, d));
  ASSERT_EQ(d.errors.size(), 1U);
  EXPECT_NE(d.errors[0].message.find("writable array"), std::string::npos);
  d.errors.clear();
  main.code.front().writable = true;
  main.code.front().type.rows = 3;
  EXPECT_FALSE(ir::verify(*graphs, d));
  ASSERT_EQ(d.errors.size(), 1U);
  EXPECT_NE(d.errors[0].message.find("argument type"), std::string::npos);
}
TEST(IR, GeneratedLogicInputs) {
  // Seeds exercise both skipped traps, a nested negation and an incomplete prefix.
  for (const std::vector<uint8_t> &bytes : std::vector<std::vector<uint8_t>>{
           {2}, {3}, {4, 6, 5, 1, 0, 3}, {5, 3, 4, 2}, {6, 0, 5, 1, 2}, {4, 5}}) {
    EXPECT_EQ(LLVMFuzzerTestOneInput(bytes.data(), bytes.size()), 0);
  }
}

#include "axiom/backend.hpp"
#include "axiom/ir.hpp"
#include "axiom/parallel.hpp"
#include <algorithm>
#include <charconv>
#include <limits>
#include <llvm/BinaryFormat/Dwarf.h>
#include <llvm/IR/DIBuilder.h>
#include <llvm/IR/IRBuilder.h>
#include <llvm/IR/Intrinsics.h>
#include <llvm/IR/Module.h>
#include <llvm/IR/NoFolder.h>
#include <llvm/Support/Path.h>
#include <set>
#include <unordered_map>
#include <unordered_set>
namespace ax {
namespace {
using llvm::ArrayRef;
using llvm::BasicBlock;
using llvm::ConstantFP;
using llvm::ConstantInt;
using llvm::FunctionType;
using llvm::Value;
using Builder = llvm::IRBuilder<llvm::NoFolder>;
struct Slot {
  Value *ptr;
  Type type;
};

class Lowering {
  llvm::Module &mod;
  llvm::LLVMContext &ctx;
  Builder b;
  const Options &opts;
  llvm::Function *fn = nullptr;
  // Line-table metadata exists only while optimization remarks are collected.
  // It is not a debugger ABI and is stripped before artifacts are emitted.
  std::unique_ptr<llvm::DIBuilder> debug;
  llvm::DIFile *debugFile = nullptr;
  llvm::DebugLoc location(Loc loc) const {
    if (!debug || !fn->getSubprogram() || loc.line > std::numeric_limits<unsigned>::max() ||
        loc.column > std::numeric_limits<uint16_t>::max())
      return {};
    return llvm::DebugLoc(llvm::DILocation::get(ctx, static_cast<unsigned>(loc.line),
                                                static_cast<unsigned>(loc.column),
                                                fn->getSubprogram()));
  }
  class SourceLocation {
    Builder &builder;
    llvm::DebugLoc saved;

  public:
    SourceLocation(Builder &b, const llvm::DebugLoc &loc)
        : builder(b), saved(b.getCurrentDebugLocation()) {
      builder.SetCurrentDebugLocation(loc);
    }
    ~SourceLocation() { builder.SetCurrentDebugLocation(saved); }
  };
  void beginDebugFunction(Loc loc) {
    if (!debug)
      return;
    auto line = loc.line <= std::numeric_limits<unsigned>::max()
                    ? static_cast<unsigned>(loc.line)
                    : 0U;
    auto *signature = debug->createSubroutineType(debug->getOrCreateTypeArray({}));
    auto *scope = debug->createFunction(debugFile, fn->getName(), fn->getName(), debugFile,
                                        line, signature, line, llvm::DINode::FlagZero,
                                        llvm::DISubprogram::SPFlagDefinition |
                                            llvm::DISubprogram::SPFlagOptimized);
    fn->setSubprogram(scope);
    b.SetCurrentDebugLocation(location(loc));
  }

  bool hasParallel = false;
  std::vector<ir::ParallelLoop> parallelPlans;
  std::unordered_map<unsigned, Slot> slots;
  // Each allocation is active until block exit or an earlier return.
  std::vector<Value *> active;
  llvm::Type *type(Type t) {
    switch (t.base) {
    case Base::Bool:
      return b.getInt1Ty();
    case Base::F64:
      return b.getDoubleTy();
    case Base::I64:
      return b.getInt64Ty();
    case Base::Array:
      return b.getPtrTy();
    default:
      return b.getVoidTy();
    }
  }
  Value *runtime(llvm::StringRef name, llvm::Type *result, ArrayRef<Value *> args) {
    llvm::SmallVector<llvm::Type *, 4> types;
    for (auto *v : args)
      types.push_back(v->getType());
    auto callee = mod.getOrInsertFunction(name, FunctionType::get(result, types, false));
    return b.CreateCall(callee, args);
  }
  Value *runtimeBool(llvm::StringRef name, ArrayRef<Value *> args) {
    auto *call = llvm::cast<llvm::CallInst>(runtime(name, b.getInt1Ty(), args));
    call->getCalledFunction()->addRetAttr(llvm::Attribute::ZExt);
    call->addRetAttr(llvm::Attribute::ZExt);
    return call;
  }
  BasicBlock *block(const char *name) { return BasicBlock::Create(ctx, name, fn); }
  bool finished() const { return b.GetInsertBlock()->getTerminator() != nullptr; }
  // Keeping allocas in the entry block lets mem2reg remove scalar loads and stores.
  Value *local(const Node &n) {
    Builder entry(&fn->getEntryBlock(), fn->getEntryBlock().begin());
    bool arr = n.type.base == Base::Array;
    auto *ptr = entry.CreateAlloca(arr ? b.getDoubleTy() : type(n.type),
                                   arr ? b.getInt64(n.type.count()) : nullptr, n.text);
    slots[n.id] = {ptr, n.type};
    return ptr;
  }
  void cleanup(size_t mark) {
    for (size_t j = active.size(); j > mark; --j)
      runtime("ax_free", b.getVoidTy(), {active[j - 1]});
  }
  void guard(Value *bad, llvm::StringRef fail, ArrayRef<Value *> args) {
    auto *trap = block("trap"), *ok = block("ok");
    b.CreateCondBr(bad, trap, ok);
    b.SetInsertPoint(trap);
    runtime(fail, b.getVoidTy(), args);
    b.CreateUnreachable();
    b.SetInsertPoint(ok);
  }
  Value *checkedIndex(Value *idx, uint64_t extent, Loc loc) {
    auto *limit = b.getInt64(extent);
    // Unsigned comparison catches negative indices as well.
    if (!(opts.unchecked && opts.level >= 2))
      guard(b.CreateICmpUGE(idx, limit), "ax_bounds",
            {b.getInt64(loc.line), b.getInt64(loc.column), idx, limit});
    return idx;
  }
  Value *arrayAddress(Value *ptr, Type shape, Value *row, Value *col = nullptr) {
    auto *offset = row;
    if (shape.cols)
      offset = b.CreateAdd(b.CreateMul(row, b.getInt64(shape.cols)), col);
    return b.CreateInBoundsGEP(b.getDoubleTy(), ptr, offset);
  }
  Value *address(const Node &n) {
    auto slot = slots.at(n.id);
    if (n.tag == Tag::Name)
      return slot.ptr;
    auto *row = checkedIndex(expr(n.at(0)), slot.type.rows, n.at(0).loc);
    auto *col =
        slot.type.cols ? checkedIndex(expr(n.at(1)), slot.type.cols, n.at(1).loc) : nullptr;
    return arrayAddress(slot.ptr, slot.type, row, col);
  }
  Value *printValue(Value *value) {
    auto *ty = value->getType();
    if (ty->isIntegerTy(1))
      return runtime("ax_print_bool", b.getVoidTy(), {b.CreateZExt(value, b.getInt32Ty())});
    return runtime(ty->isDoubleTy() ? "ax_print_f64" : "ax_print_i64", b.getVoidTy(),
                   {value});
  }
  // Both lowering paths use exactly the same LLVM math and clock semantics.
  Value *scalarBuiltin(ir::Op op, Type result, llvm::ArrayRef<Value *> args) {
    using ir::Op;
    switch (op) {
    case Op::Clock:
      return runtime("ax_clock", b.getDoubleTy(), {});
    case Op::Sqrt:
      return b.CreateUnaryIntrinsic(llvm::Intrinsic::sqrt, args[0]);
    case Op::Abs:
      if (result == F64)
        return b.CreateUnaryIntrinsic(llvm::Intrinsic::fabs, args[0]);
      return b.CreateSelect(b.CreateICmpSLT(args[0], b.getInt64(0)), b.CreateNeg(args[0]),
                            args[0]);
    case Op::Min:
    case Op::Max:
      if (result == F64)
        return b.CreateBinaryIntrinsic(op == Op::Min ? llvm::Intrinsic::minnum
                                                     : llvm::Intrinsic::maxnum,
                                       args[0], args[1]);
      return b.CreateBinaryIntrinsic(
          op == Op::Min ? llvm::Intrinsic::smin : llvm::Intrinsic::smax, args[0], args[1]);
    default:
      llvm_unreachable("expected scalar builtin");
    }
  }
  Value *call(const Node &n) {
    llvm::SmallVector<Value *, 4> args;
    for (const auto &arg : n.kids)
      args.push_back(expr(*arg));
    if (n.text == "print")
      return printValue(args[0]);
    if (auto op = ir::builtin(n.text))
      return scalarBuiltin(*op, n.type, args);
    return b.CreateCall(mod.getFunction("ax." + n.text), args);
  }
  Value *shortCircuit(const Node &n, Value *lhs) {
    bool isOr = n.text == "||";
    auto *start = b.GetInsertBlock(), *rhs = block("logic.rhs"),
         *merge = block("logic.end");
    b.CreateCondBr(lhs, isOr ? merge : rhs, isOr ? rhs : merge);
    b.SetInsertPoint(rhs);
    auto *v = expr(n.at(1));
    auto *end = b.GetInsertBlock();
    b.CreateBr(merge);
    b.SetInsertPoint(merge);
    auto *phi = b.CreatePHI(b.getInt1Ty(), 2);
    phi->addIncoming(b.getInt1(isOr), start);
    phi->addIncoming(v, end);
    return phi;
  }
  Value *integerDivision(Value *l, Value *r, bool quotient, Loc loc) {
    auto *bad = b.CreateOr(b.CreateICmpEQ(r, b.getInt64(0)),
                           b.CreateAnd(b.CreateICmpEQ(l, b.getInt64(INT64_MIN)),
                                       b.CreateICmpEQ(r, b.getInt64(-1))));
    guard(bad, "ax_bad_div", {b.getInt64(loc.line), b.getInt64(loc.column)});
    return quotient ? b.CreateSDiv(l, r) : b.CreateSRem(l, r);
  }
  Value *literal(Type t, const std::string &text) {
    if (t == Bool)
      return b.getInt1(text == "true");
    if (t == I64) {
      int64_t x = 0;
      std::from_chars(text.data(), text.data() + text.size(), x);
      return b.getInt64(x);
    }
    double x = 0;
    std::from_chars(text.data(), text.data() + text.size(), x);
    return ConstantFP::get(b.getDoubleTy(), x);
  }
  Value *binaryStep(const Node &n, Value *l) {
    SourceLocation source(b, location(n.loc));
    const auto &op = n.text;
    if (op == "&&" || op == "||")
      return shortCircuit(n, l);
    auto *r = expr(n.at(1));
    bool fp = n.at(0).type == F64;
    if (op == "+")
      return fp ? b.CreateFAdd(l, r) : b.CreateAdd(l, r);
    if (op == "-")
      return fp ? b.CreateFSub(l, r) : b.CreateSub(l, r);
    if (op == "*")
      return fp ? b.CreateFMul(l, r) : b.CreateMul(l, r);
    if (op == "/" || op == "%") {
      if (fp)
        return b.CreateFDiv(l, r);
      return integerDivision(l, r, op == "/", n.loc);
    }
    if (op == "==")
      return fp ? b.CreateFCmpOEQ(l, r) : b.CreateICmpEQ(l, r);
    if (op == "!=")
      return fp ? b.CreateFCmpUNE(l, r) : b.CreateICmpNE(l, r);
    if (op == "<")
      return fp ? b.CreateFCmpOLT(l, r) : b.CreateICmpSLT(l, r);
    if (op == "<=")
      return fp ? b.CreateFCmpOLE(l, r) : b.CreateICmpSLE(l, r);
    if (op == ">")
      return fp ? b.CreateFCmpOGT(l, r) : b.CreateICmpSGT(l, r);
    return fp ? b.CreateFCmpOGE(l, r) : b.CreateICmpSGE(l, r);
  }
  Value *binary(const Node &n) {
    // Grouping can produce a long left spine even when each parsed
    // expression is within the chain limit. Preserve tree order, including
    // short-circuit right operands, without recursing along that spine.
    llvm::SmallVector<const Node *, 16> spine;
    const Node *leaf = &n;
    while (leaf->tag == Tag::Binary) {
      spine.push_back(leaf);
      leaf = &leaf->at(0);
    }
    auto *value = expr(*leaf);
    for (auto it = spine.rbegin(); it != spine.rend(); ++it)
      value = binaryStep(**it, value);
    return value;
  }
  Value *expr(const Node &n) {
    SourceLocation source(b, location(n.loc));
    switch (n.tag) {
    case Tag::Name:
    case Tag::Index:
      if (n.type.base == Base::Array)
        return address(n);
      return b.CreateLoad(type(n.type), address(n));
    case Tag::Int:
    case Tag::Real:
    case Tag::Boolean:
      return literal(n.type, n.text);
    case Tag::Cast:
      return b.CreateSIToFP(expr(n.at(0)), b.getDoubleTy());
    case Tag::Call:
      return call(n);
    case Tag::Unary: {
      auto *x = expr(n.at(0));
      if (n.text == "!")
        return b.CreateNot(x);
      return n.type == F64 ? b.CreateFNeg(x) : b.CreateNeg(x);
    }
    case Tag::Binary:
      return binary(n);
    default:
      llvm_unreachable("expected expression");
    }
  }
  void binding(const Node &n) {
    if (n.type.base != Base::Array) {
      auto *value = expr(n.at(0));
      b.CreateStore(value, local(n));
      return;
    }
    uint64_t bytes = n.type.count() * sizeof(double);
    if (bytes > 64ULL * 1024) {
      auto *ptr = runtime("ax_alloc", b.getPtrTy(), {b.getInt64(n.type.count())});
      slots[n.id] = {ptr, n.type};
      active.push_back(ptr);
    } else
      b.CreateMemSet(local(n), b.getInt8(0), bytes, llvm::MaybeAlign(8));
  }
  void condition(const Node &n) {
    auto *test = expr(n.at(0));
    auto *yes = block("if.then"), *no = block("if.else"), *done = block("if.end");
    b.CreateCondBr(test, yes, no);
    b.SetInsertPoint(yes);
    statement(n.at(1));
    if (!finished())
      b.CreateBr(done);
    b.SetInsertPoint(no);
    if (n.kids.size() > 2)
      statement(n.at(2));
    if (!finished())
      b.CreateBr(done);
    b.SetInsertPoint(done);
    if (llvm::pred_empty(done))
      b.CreateUnreachable();
  }
  // A forced hint permits reassociation of reductions on LLVM 18. Restrict
  // it to straight-line per-index stores. The ordinary optimizer can still
  // vectorize other loops when legal under strict floating-point rules.
  static bool elementwise(const Node &loop) {
    const auto &body = loop.at(2);
    if (body.kids.empty())
      return false;
    for (const auto &stmt : body.kids) {
      if (stmt->tag != Tag::Assign)
        return false;
      const auto &target = stmt->at(0);
      if (target.tag != Tag::Index)
        return false;
      const auto &last = *target.kids.back();
      if (last.tag != Tag::Name || last.id != loop.id)
        return false;
    }
    return true;
  }
  void loop(const Node &n) {
    bool counted = n.tag == Tag::For;
    Value *index = nullptr, *limit = nullptr;
    if (counted) {
      index = local(n);
      b.CreateStore(expr(n.at(0)), index);
      limit = expr(n.at(1));
    }
    auto *head = block("loop.cond"), *body = block("loop.body"), *end = block("loop.end");
    b.CreateBr(head);
    b.SetInsertPoint(head);
    Value *test = counted ? b.CreateICmpSLT(b.CreateLoad(b.getInt64Ty(), index), limit)
                          : expr(n.at(0));
    b.CreateCondBr(test, body, end);
    b.SetInsertPoint(body);
    statement(n.at(counted ? 2 : 1));
    if (!finished()) {
      if (counted)
        b.CreateStore(b.CreateAdd(b.CreateLoad(b.getInt64Ty(), index), b.getInt64(1)),
                      index);
      auto *back = b.CreateBr(head);
      if (counted && opts.level >= 2 && elementwise(n)) {
        auto *hint =
            llvm::MDNode::get(ctx, {llvm::MDString::get(ctx, "llvm.loop.vectorize.enable"),
                                    llvm::ConstantAsMetadata::get(b.getTrue())});
        auto *loopID = llvm::MDNode::getDistinct(ctx, {nullptr, hint});
        loopID->replaceOperandWith(0, loopID);
        back->setMetadata(llvm::LLVMContext::MD_loop, loopID);
      }
    }
    b.SetInsertPoint(end);
  }
  void statement(const Node &n) {
    SourceLocation source(b, location(n.loc));
    switch (n.tag) {
    case Tag::Block: {
      size_t mark = active.size();
      for (const auto &stmt : n.kids) {
        if (finished())
          break;
        statement(*stmt);
      }
      if (!finished())
        cleanup(mark);
      active.resize(mark);
      break;
    }
    case Tag::Let:
      binding(n);
      break;
    case Tag::Assign: {
      auto *dst = address(n.at(0));
      auto *value = expr(n.at(1));
      b.CreateStore(value, dst);
      break;
    }
    case Tag::Eval:
      expr(n.at(0));
      break;
    case Tag::If:
      condition(n);
      break;
    case Tag::For:
    case Tag::While:
      loop(n);
      break;
    case Tag::Return: {
      Value *v = n.kids.empty() ? nullptr : expr(n.at(0));
      cleanup(0);
      if (v && !v->getType()->isVoidTy())
        b.CreateRet(v);
      else
        b.CreateRetVoid();
      break;
    }
    default:
      llvm_unreachable("expected statement");
    }
  }
  // Whole-program proof: local arrays own storage. Repeated IDs or two
  // forwarded array parameters defeat the proof for the entire callee.
  std::unordered_set<std::string> mayAlias;
  void inspect(const Node &node, const std::unordered_set<unsigned> &parameters) {
    if (node.tag == Tag::Call) {
      std::unordered_set<unsigned> seen;
      unsigned forwarded = 0;
      for (const auto &arg : node.kids) {
        if (arg->type.base != Base::Array)
          continue;
        if (parameters.contains(arg->id))
          ++forwarded;
        if (!seen.insert(arg->id).second || forwarded > 1)
          mayAlias.insert(node.text);
      }
    }
    for (const auto &child : node.kids)
      inspect(*child, parameters);
  }
  // The verified graph is a closed program. Locals own distinct storage;
  // forwarded parameters may alias each other. No arrays can escape or be
  // copied into another reference. Reject the proof for a callee if any
  // call repeats a reference or forwards more than one array parameter.
  static std::unordered_set<std::string> graphAliasedCallees(const ir::Graphs &graphs) {
    using ir::Op;
    std::unordered_set<std::string> aliases;
    for (const auto &graph : graphs)
      for (const auto &inst : graph.code) {
        if (inst.op != Op::Call && inst.op != Op::CallVoid)
          continue;
        std::unordered_set<size_t> seen;
        unsigned forwarded = 0;
        for (auto id : inst.operands) {
          const auto &ref = graph.code[id];
          if (ref.type.base != Base::Array)
            continue;
          if (ref.op == Op::Param)
            ++forwarded;
          if (!seen.insert(id).second || forwarded > 1)
            aliases.insert(inst.literal);
        }
      }
    return aliases;
  }
  // Unlike AST lowering, each operand already has a dominating definition.
  Value *scalar(const ir::Instruction &inst, const std::vector<Value *> &values) {
    using ir::Op;
    if (inst.op == Op::Constant)
      return literal(inst.type, inst.literal);
    auto *l = values[inst.operands[0]];
    bool fp = l->getType()->isDoubleTy();
    if (inst.op == Op::Negate)
      return fp ? b.CreateFNeg(l) : b.CreateNeg(l);
    if (inst.op == Op::Not)
      return b.CreateNot(l);
    if (inst.op == Op::ToF64)
      return b.CreateSIToFP(l, b.getDoubleTy());
    auto *r = values[inst.operands[1]];
    switch (inst.op) {
    case Op::Add:
      return fp ? b.CreateFAdd(l, r) : b.CreateAdd(l, r);
    case Op::Sub:
      return fp ? b.CreateFSub(l, r) : b.CreateSub(l, r);
    case Op::Mul:
      return fp ? b.CreateFMul(l, r) : b.CreateMul(l, r);
    case Op::Div:
    case Op::Rem:
      return fp ? b.CreateFDiv(l, r) : integerDivision(l, r, inst.op == Op::Div, inst.loc);
    case Op::Equal:
      return fp ? b.CreateFCmpOEQ(l, r) : b.CreateICmpEQ(l, r);
    case Op::NotEqual:
      return fp ? b.CreateFCmpUNE(l, r) : b.CreateICmpNE(l, r);
    case Op::Less:
      return fp ? b.CreateFCmpOLT(l, r) : b.CreateICmpSLT(l, r);
    case Op::Greater:
      return fp ? b.CreateFCmpOGT(l, r) : b.CreateICmpSGT(l, r);
    case Op::LessEqual:
      return fp ? b.CreateFCmpOLE(l, r) : b.CreateICmpSLE(l, r);
    case Op::GreaterEqual:
      return fp ? b.CreateFCmpOGE(l, r) : b.CreateICmpSGE(l, r);
    default:
      llvm_unreachable("expected verified binary instruction");
    }
  }
  // Outline only an exact, verified proof candidate. The callback receives
  // a half-open partition and a stack context whose owner waits synchronously.
  llvm::Function *outline(const ir::Function &graph, const ir::ParallelLoop &plan,
                          const std::vector<size_t> &refs, llvm::ArrayType *contextType) {
    using ir::Op;
    auto saved = b.saveIP();
    auto savedLoc = b.getCurrentDebugLocation();
    auto *owner = fn;
    fn = llvm::Function::Create(
        FunctionType::get(b.getVoidTy(), {b.getInt64Ty(), b.getInt64Ty(), b.getPtrTy()},
                          false),
        llvm::Function::InternalLinkage,
        "ax.parallel." + graph.name + "." + std::to_string(plan.header), mod);
    auto *callback = fn;
    beginDebugFunction(graph.code[graph.starts[plan.header]].loc);
    auto *entry = block("entry"), *head = block("loop.cond"), *work = block("loop.body"),
         *done = block("loop.end");
    b.SetInsertPoint(entry);
    std::vector<Value *> values(graph.code.size());
    for (unsigned i = 0; i < refs.size(); ++i) {
      auto *ptr =
          b.CreateInBoundsGEP(contextType, fn->getArg(2), {b.getInt32(0), b.getInt32(i)});
      values[refs[i]] = b.CreateLoad(b.getPtrTy(), ptr);
    }
    size_t h = graph.starts[plan.header], body = graph.starts[plan.header + 1],
           exit = graph.starts[plan.header + 2];
    for (size_t i = 0; i < h; ++i)
      if (graph.code[i].op == Op::Constant)
        values[i] = literal(graph.code[i].type, graph.code[i].literal);
    b.CreateBr(head);
    b.SetInsertPoint(head);
    auto *index = b.CreatePHI(b.getInt64Ty(), 2);
    index->addIncoming(callback->getArg(0), entry);
    b.CreateCondBr(b.CreateICmpULT(index, callback->getArg(1)), work, done);
    b.SetInsertPoint(work);
    values[h] = index;
    for (size_t i = body; i < exit - 4; ++i) {
      const auto &inst = graph.code[i];
      SourceLocation source(b, location(inst.loc));
      switch (inst.op) {
      case Op::CheckIndex:
        // The proof has established 0<=index<count<=extent for every check.
        values[i] = index;
        break;
      case Op::ArrayLoad:
      case Op::ArrayStore: {
        auto ref = inst.operands[0];
        auto *ptr =
            arrayAddress(values[ref], graph.code[ref].type, values[inst.operands[1]]);
        if (inst.op == Op::ArrayLoad)
          values[i] = b.CreateLoad(b.getDoubleTy(), ptr);
        else
          b.CreateStore(values[inst.operands.back()], ptr);
        break;
      }
      default:
        values[i] = scalar(inst, values);
        break;
      }
    }
    auto *next = b.CreateAdd(index, b.getInt64(1));
    index->addIncoming(next, b.GetInsertBlock());
    b.CreateBr(head);
    b.SetInsertPoint(done);
    b.CreateRetVoid();
    fn = owner;
    b.restoreIP(saved);
    b.SetCurrentDebugLocation(savedLoc);
    return callback;
  }

  void dispatchParallel(const ir::Function &graph, const ir::ParallelLoop &plan,
                        const std::vector<Value *> &values, Value *team) {
    std::set<size_t> used(plan.reads.begin(), plan.reads.end());
    used.insert(plan.writes.begin(), plan.writes.end());
    std::vector<size_t> refs(used.begin(), used.end());
    auto *contextType = llvm::ArrayType::get(b.getPtrTy(), refs.size());
    Builder entry(&fn->getEntryBlock(), fn->getEntryBlock().begin());
    auto *context = entry.CreateAlloca(contextType, nullptr, "parallel.context");
    for (unsigned i = 0; i < refs.size(); ++i) {
      auto *ptr = b.CreateInBoundsGEP(contextType, context, {b.getInt32(0), b.getInt32(i)});
      b.CreateStore(values[refs[i]], ptr);
    }
    auto *callback = outline(graph, plan, refs, contextType);
    auto *ok =
        runtimeBool("ax_team_run", {team, b.getInt64(plan.count), callback, context});
    // A generated nonempty synchronous call never reenters its team; an
    // invariant failure must not retry partially completed work.
    guard(b.CreateNot(ok), "abort", {});
  }

  void defineGraph(const ir::Function &graph,
                   const std::unordered_set<std::string> &aliases) {
    using ir::Op;
    fn = mod.getFunction("ax." + graph.name);
    beginDebugFunction(graph.loc);
    if (opts.noInline)
      fn->addFnAttr(llvm::Attribute::NoInline);
    std::vector<BasicBlock *> blocks;
    for (size_t i = 0; i < graph.starts.size(); ++i)
      blocks.push_back(block("ir.bb"));
    std::vector<Value *> values(graph.code.size());
    Value *team = hasParallel ? fn->getArg(fn->arg_size() - 1) : nullptr;
    // Back edges cannot carry values to a join. All join inputs precede it.
    std::vector<std::vector<std::pair<Value *, BasicBlock *>>> incoming(blocks.size());
    for (size_t id = 0; id < blocks.size(); ++id) {
      b.SetInsertPoint(blocks[id]);
      b.SetCurrentDebugLocation(location(graph.code[graph.starts[id]].loc));
      if (hasParallel) {
        auto plan = std::ranges::find_if(parallelPlans, [&](const auto &p) {
          return p.function == graph.name && p.reason == ir::ParallelReason::Eligible &&
                 (p.header == id || p.header + 1 == id);
        });
        if (plan != parallelPlans.end()) {
          if (plan->header == id) {
            dispatchParallel(graph, *plan, values, team);
            b.CreateBr(blocks[id + 2]);
          } else
            b.CreateUnreachable();
          continue;
        }
      }
      auto end = id + 1 < blocks.size() ? graph.starts[id + 1] : graph.code.size();
      for (size_t i = graph.starts[id]; i < end; ++i) {
        const auto &inst = graph.code[i];
        b.SetCurrentDebugLocation(location(inst.loc));
        auto operand = [&] { return values[inst.operands[0]]; };
        switch (inst.op) {
        case Op::Param: {
          auto *arg = fn->getArg(i);
          if (inst.type.base == Base::Array && !aliases.contains(graph.name))
            arg->addAttr(llvm::Attribute::NoAlias);
          values[i] = arg;
          break;
        }
        case Op::Branch:
          b.CreateCondBr(operand(), blocks[inst.targets[0]], blocks[inst.targets[1]]);
          break;
        case Op::Jump:
          // A checked division can move the insertion point into its success block.
          incoming[inst.targets[0]].emplace_back(operand(), b.GetInsertBlock());
          b.CreateBr(blocks[inst.targets[0]]);
          break;
        case Op::Back:
        case Op::Goto:
          b.CreateBr(blocks[inst.targets[0]]);
          break;
        case Op::Join: {
          auto *phi = b.CreatePHI(type(inst.type), incoming[id].size());
          for (auto [value, from] : incoming[id])
            phi->addIncoming(value, from);
          values[i] = phi;
          break;
        }
        case Op::Slot: {
          // Allocate once per invocation, but initialize on every visit.
          Builder entry(&fn->getEntryBlock(), fn->getEntryBlock().begin());
          values[i] = entry.CreateAlloca(type(inst.type));
          b.CreateStore(operand(), values[i]);
          break;
        }
        case Op::Load:
          values[i] = b.CreateLoad(type(inst.type), operand());
          break;
        case Op::Store:
          b.CreateStore(values[inst.operands[1]], operand());
          break;
        case Op::ArrayLocal: {
          auto count = inst.type.count();
          auto bytes = count * sizeof(double);
          if (bytes > 64ULL * 1024) {
            values[i] = runtime("ax_alloc", b.getPtrTy(), {b.getInt64(count)});
          } else {
            Builder entry(&fn->getEntryBlock(), fn->getEntryBlock().begin());
            values[i] = entry.CreateAlloca(b.getDoubleTy(), b.getInt64(count));
            b.CreateMemSet(values[i], b.getInt8(0), bytes, llvm::MaybeAlign(8));
          }
          break;
        }
        case Op::ArrayEnd:
          if (graph.code[inst.operands[0]].type.count() * sizeof(double) > 64ULL * 1024)
            runtime("ax_free", b.getVoidTy(), {operand()});
          break;
        case Op::CheckIndex: {
          auto shape = graph.code[inst.operands[0]].type;
          values[i] = checkedIndex(values[inst.operands[1]],
                                   inst.dimension ? shape.cols : shape.rows, inst.loc);
          break;
        }
        case Op::ArrayLoad:
        case Op::ArrayStore: {
          auto shape = graph.code[inst.operands[0]].type;
          auto *address = arrayAddress(operand(), shape, values[inst.operands[1]],
                                       shape.cols ? values[inst.operands[2]] : nullptr);
          if (inst.op == Op::ArrayLoad)
            values[i] = b.CreateLoad(b.getDoubleTy(), address);
          else
            b.CreateStore(values[inst.operands.back()], address);
          break;
        }
        case Op::Print:
          printValue(operand());
          break;
        case Op::Sqrt:
        case Op::Abs:
        case Op::Min:
        case Op::Max:
        case Op::Clock: {
          llvm::SmallVector<Value *, 4> args;
          for (auto arg : inst.operands)
            args.push_back(values[arg]);
          values[i] = scalarBuiltin(inst.op, inst.type, args);
          break;
        }
        case Op::Call:
        case Op::CallVoid: {
          llvm::SmallVector<Value *, 4> args;
          for (auto arg : inst.operands)
            args.push_back(values[arg]);
          if (hasParallel)
            args.push_back(team);
          auto *call = b.CreateCall(mod.getFunction("ax." + inst.literal), args);
          if (inst.op == Op::Call)
            values[i] = call;
          break;
        }
        case Op::Return:
          if (inst.operands.empty())
            b.CreateRetVoid();
          else
            b.CreateRet(operand());
          break;
        default:
          values[i] = scalar(inst, values);
        }
      }
    }
  }
  void define(const Function &f) {
    fn = mod.getFunction("ax." + f.name);
    beginDebugFunction(f.loc);
    if (opts.noInline)
      fn->addFnAttr(llvm::Attribute::NoInline);
    slots.clear();
    b.SetInsertPoint(block("entry"));
    for (size_t i = 0; i < f.params.size(); ++i) {
      const auto &param = f.params[i];
      auto *arg = fn->getArg(i);
      arg->setName(param.text);
      if (param.type.base == Base::Array) {
        if (!mayAlias.contains(f.name))
          arg->addAttr(llvm::Attribute::NoAlias);
        slots[param.id] = {arg, param.type};
      } else
        b.CreateStore(arg, local(param));
    }
    statement(*f.body);
    if (!finished()) {
      if (f.result == Void)
        b.CreateRetVoid();
      else
        b.CreateUnreachable();
    }
  }

public:
  /// Use the target data layout chosen by the backend.
  Lowering(llvm::Module &m, const Options &o)
      : mod(m), ctx(m.getContext()), b(ctx), opts(o) {}
  /// Declare functions first so forward and recursive calls lower identically.
  bool run(const Program &p, Diagnostics &d) {
    std::optional<ir::Graphs> graphs;
    if (opts.viaIR) {
      graphs = ir::lower(p, d, opts.irDSE, opts.irCProp, opts.irArrayRSE);
      if (!graphs)
        return false;
      if (opts.parallelWorkers > 1) {
        parallelPlans = ir::parallelLoops(*graphs, d);
        if (d.failed())
          return false;
        hasParallel = std::ranges::any_of(parallelPlans, [](const auto &p) {
          return p.reason == ir::ParallelReason::Eligible;
        });
      }
    }
    if (opts.remarks && opts.level) {
      debug = std::make_unique<llvm::DIBuilder>(mod);
      debugFile = debug->createFile(llvm::sys::path::filename(opts.input), "");
      // Internal only: emitted artifacts do not carry debug sections or an
      // on-disk Debug Info Version module flag.
      debug->createCompileUnit(llvm::dwarf::DW_LANG_lo_user, debugFile, "Axiom", true, "",
                               0, "", llvm::DICompileUnit::LineTablesOnly);
    }
    for (const auto &f : p) {
      std::unordered_set<unsigned> parameters;
      for (const auto &param : f.params)
        parameters.insert(param.id);
      inspect(*f.body, parameters);
      llvm::SmallVector<llvm::Type *, 4> params;
      for (const auto &arg : f.params)
        params.push_back(type(arg.type));
      if (hasParallel)
        params.push_back(b.getPtrTy());
      llvm::Function::Create(FunctionType::get(type(f.result), params, false),
                             llvm::Function::InternalLinkage, "ax." + f.name, mod);
    }
    if (graphs) {
      const auto aliases = graphAliasedCallees(*graphs);
      for (const auto &graph : *graphs)
        defineGraph(graph, aliases);
    } else {
      for (const auto &f : p)
        define(f);
    }
    // The native C entry point returns int. Calls inside Axiom still return i64.
    fn = llvm::Function::Create(FunctionType::get(b.getInt32Ty(), false),
                                llvm::Function::ExternalLinkage, "main", mod);
    auto main = std::ranges::find_if(p, [](const auto &f) { return f.name == "main"; });
    if (main != p.end())
      beginDebugFunction(main->loc);
    b.SetInsertPoint(block("entry"));
    llvm::SmallVector<Value *, 1> args;
    if (hasParallel) {
      auto *storage = b.CreateAlloca(b.getPtrTy(), nullptr, "team");
      b.CreateStore(llvm::ConstantPointerNull::get(b.getPtrTy()), storage);
      auto *ok = runtimeBool("ax_team_create", {b.getInt32(opts.parallelWorkers), storage});
      guard(b.CreateNot(ok), "abort", {});
      args.push_back(b.CreateLoad(b.getPtrTy(), storage));
    }
    auto *result = b.CreateCall(mod.getFunction("ax.main"), args);
    if (hasParallel)
      runtime("ax_team_destroy", b.getVoidTy(), args);
    b.CreateRet(b.CreateTrunc(result, b.getInt32Ty()));
    if (debug)
      debug->finalize();
    return true;
  }
};
} // namespace
bool lower(llvm::Module &m, const Program &p, const Options &opts, Diagnostics &d) {
  return Lowering(m, opts).run(p, d);
}
} // namespace ax

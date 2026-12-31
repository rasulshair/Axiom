#include "axiom/parallel.hpp"
#include <algorithm>
#include <charconv>
#include <set>

namespace ax::ir {
namespace {
std::optional<int64_t> integer(const Function &fn, size_t id) {
  const auto &inst = fn.code[id];
  if (inst.op != Op::Constant || inst.type != I64)
    return std::nullopt;
  int64_t result = 0;
  auto [end, error] = std::from_chars(inst.literal.data(),
                                      inst.literal.data() + inst.literal.size(), result);
  if (error != std::errc{} || end != inst.literal.data() + inst.literal.size())
    return std::nullopt;
  return result;
}

size_t blockEnd(const Function &fn, size_t block) {
  return block + 1 < fn.starts.size() ? fn.starts[block + 1] : fn.code.size();
}

// The verified language has no slices, escaping addresses or reference copies.
// In the presence of a repeated reference or two forwarded parameters at any
// site, decline a borrowed-array proof for the whole callee.
bool uncertainParameters(const Graphs &program, const std::string &callee) {
  for (const auto &caller : program)
    for (const auto &inst : caller.code) {
      if ((inst.op != Op::Call && inst.op != Op::CallVoid) || inst.literal != callee)
        continue;
      std::set<size_t> seen;
      unsigned forwarded = 0;
      for (size_t id : inst.operands) {
        const auto &arg = caller.code[id];
        if (arg.type.base != Base::Array)
          continue;
        if (!seen.insert(id).second || (arg.op == Op::Param && ++forwarded > 1))
          return true;
      }
    }
  return false;
}

ParallelLoop classify(const Function &fn, size_t header, bool uncertain) {
  auto at = [&](size_t id) -> const Instruction & { return fn.code[id]; };
  ParallelLoop result{fn.name, header, at(fn.starts[header]).loc, ParallelReason::Shape, 0,
                      {},      {}};
  auto refuse = [&](ParallelReason reason) {
    result.reason = reason;
    return result;
  };
  if (!header || header + 2 >= fn.starts.size())
    return result;
  size_t h = fn.starts[header], body = fn.starts[header + 1], exit = fn.starts[header + 2];
  size_t pre = fn.starts[header - 1];
  if (body != h + 3 || h < pre + 2 || exit < body + 5 || at(h).op != Op::Load ||
      at(h + 1).op != Op::Less || at(h + 2).op != Op::Branch ||
      at(h + 1).operands[0] != h || at(h + 2).operands[0] != h + 1 ||
      at(h + 2).targets != std::vector<size_t>{header + 1, header + 2} ||
      at(h - 1).op != Op::Goto || at(h - 1).targets[0] != header)
    return result;
  size_t slot = at(h).operands[0];
  if (slot != h - 2 || at(slot).op != Op::Slot || at(slot).type != I64)
    return result;
  // Header and single body must have no other predecessor.
  std::set<size_t> headerPred, bodyPred;
  for (size_t i = 0; i < fn.starts.size(); ++i) {
    for (size_t target : at(blockEnd(fn, i) - 1).targets) {
      if (target == header)
        headerPred.insert(i);
      if (target == header + 1)
        bodyPred.insert(i);
    }
  }
  if (headerPred != std::set<size_t>{header - 1, header + 1} ||
      bodyPred != std::set<size_t>{header})
    return result;
  auto first = integer(fn, at(slot).operands[0]);
  auto limit = integer(fn, at(h + 1).operands[1]);
  if (first != 0 || !limit || *limit <= 0)
    return refuse(ParallelReason::Bounds);
  const size_t workEnd = exit - 4;
  if (integer(fn, workEnd) != 1 || at(workEnd + 1).op != Op::Add ||
      at(workEnd + 1).operands != std::vector<size_t>{h, workEnd} ||
      at(workEnd + 2).op != Op::Store ||
      at(workEnd + 2).operands != std::vector<size_t>{slot, workEnd + 1} ||
      at(workEnd + 3).op != Op::Back || at(workEnd + 3).targets[0] != header)
    return result;
  // Do not accept a candidate that exposes the induction state outside this
  // canonical loop. No future lowering may silently drop a final observable value.
  for (size_t i = 0; i < fn.code.size(); ++i)
    if (i != h && i != workEnd + 2 &&
        std::ranges::find(at(i).operands, slot) != at(i).operands.end())
      return result;

  // An outlined loop may not erase a header-defined snapshot used at the
  // exit. Verified graphs can express this even when the source builder
  // keeps the induction variable scoped to the loop.
  for (size_t i = 0; i < fn.code.size(); ++i)
    if ((i < h || i >= exit) && std::ranges::any_of(at(i).operands, [&](size_t value) {
          return value >= h && value < exit;
        }))
      return result;

  std::set<size_t> values, reads, writes, checks;
  // Exact scalar constants may dominate the loop. The induction snapshot is
  // an immutable i64 value within its iteration, suitable for casting to f64.
  for (size_t i = 0; i < h; ++i)
    if (at(i).op == Op::Constant && (at(i).type == F64 || at(i).type == I64))
      values.insert(i);
  values.insert(h);
  auto operandsKnown = [&](const Instruction &inst) {
    return std::ranges::all_of(inst.operands, [&](size_t v) { return values.contains(v); });
  };
  for (size_t i = body; i < workEnd; ++i) {
    const auto &inst = at(i);
    switch (inst.op) {
    case Op::CheckIndex: {
      const auto &ref = at(inst.operands[0]);
      if (inst.dimension || ref.type.cols || inst.operands[1] != h ||
          ref.type.rows < static_cast<uint64_t>(*limit))
        return refuse(ParallelReason::Bounds);
      if (ref.op != Op::ArrayLocal && ref.op != Op::Param)
        return refuse(ParallelReason::Alias);
      if (ref.op == Op::Param && uncertain)
        return refuse(ParallelReason::Alias);
      checks.insert(i);
      break;
    }
    case Op::ArrayLoad:
    case Op::ArrayStore: {
      size_t ref = inst.operands[0], idx = inst.operands[1];
      if (!checks.contains(idx) || at(idx).operands[0] != ref)
        return refuse(ParallelReason::Bounds);
      if (inst.op == Op::ArrayLoad) {
        reads.insert(ref);
        values.insert(i);
      } else {
        if (!values.contains(inst.operands.back()))
          return refuse(ParallelReason::Effects);
        writes.insert(ref);
      }
      break;
    }
    case Op::Constant:
    case Op::ToF64:
    case Op::Add:
    case Op::Sub:
    case Op::Mul:
    case Op::Negate:
      if ((inst.type != F64 && !(inst.op == Op::Constant && inst.type == I64)) ||
          !operandsKnown(inst))
        return refuse(ParallelReason::Effects);
      values.insert(i);
      break;
    default:
      return refuse(ParallelReason::Effects);
    }
  }
  if (writes.empty())
    return refuse(ParallelReason::Effects);
  for (size_t output : writes)
    if (reads.contains(output))
      return refuse(ParallelReason::Alias);
  result.reason = ParallelReason::Eligible;
  result.count = static_cast<uint64_t>(*limit);
  result.reads.assign(reads.begin(), reads.end());
  result.writes.assign(writes.begin(), writes.end());
  return result;
}
} // namespace

std::vector<ParallelLoop> parallelLoops(const Graphs &program, Diagnostics &d) {
  if (!verify(program, d))
    return {};
  std::vector<ParallelLoop> result;
  for (const auto &fn : program) {
    std::set<size_t> headers;
    for (const auto &inst : fn.code)
      if (inst.op == Op::Back)
        headers.insert(inst.targets[0]);
    if (headers.empty())
      continue;
    bool uncertain = uncertainParameters(program, fn.name);
    for (size_t header : headers)
      result.push_back(classify(fn, header, uncertain));
  }
  return result;
}
void dumpParallel(std::ostream &out, const Program &program, Diagnostics &d, bool dse,
                  bool cprop) {
  auto graphs = lower(program, d, dse, cprop);
  if (!graphs)
    return;
  auto loops = parallelLoops(*graphs, d);
  if (d.failed())
    return;
  out << "parallel analysis (inspection only; no code generation";
  if (cprop || dse) {
    out << "; graph passes: ";
    if (cprop)
      out << "cprop";
    if (cprop && dse)
      out << ',';
    if (dse)
      out << "dse";
  }
  out << ")\n";
  if (loops.empty())
    out << "no back-edge loops\n";
  for (const auto &loop : loops) {
    out << "fn " << loop.function << " @" << loop.loc.line << ':' << loop.loc.column
        << " bb" << loop.header << ": ";
    switch (loop.reason) {
    case ParallelReason::Eligible:
      out << "candidate, " << loop.count << " elements; " << loop.reads.size()
          << " read arrays, " << loop.writes.size() << " write arrays";
      break;
    case ParallelReason::Shape:
      out << "serial: not a single canonical counted loop";
      break;
    case ParallelReason::Bounds:
      out << "serial: unproved fixed-shape bounds or same-index access";
      break;
    case ParallelReason::Effects:
      out << "serial: operation outside independent arithmetic subset";
      break;
    case ParallelReason::Alias:
      out << "serial: array ownership or read/write independence unproved";
      break;
    }
    out << '\n';
  }
}
} // namespace ax::ir

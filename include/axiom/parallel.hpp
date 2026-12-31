#pragma once
#include "axiom/ir.hpp"
#include <cstdint>

namespace ax::ir {
enum class ParallelReason : std::uint8_t { Eligible, Shape, Bounds, Effects, Alias };
struct ParallelLoop {
  std::string function;
  size_t header = 0;
  Loc loc{};
  ParallelReason reason = ParallelReason::Shape;
  uint64_t count = 0;
  std::vector<size_t> reads, writes;
};
/// Inspect verified graphs for a deliberately narrow independent-loop subset.
/// This is a proof candidate only; it never changes a graph or emits code.
std::vector<ParallelLoop> parallelLoops(const Graphs &program, Diagnostics &d);
/// Print the read-only analysis of a type-checked source program.
void dumpParallel(std::ostream &out, const Program &program, Diagnostics &d,
                  bool dse = false, bool cprop = false);
} // namespace ax::ir

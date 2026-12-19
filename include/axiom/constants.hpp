#pragma once
#include "axiom/ir.hpp"

namespace ax::ir {
struct ConstantStats {
  // Facts remaining at block entries after the analysis reaches a fixed point.
  size_t totalEntryFacts = 0, maxEntryFacts = 0;
};
/// Replace loads with a literal only when every incoming path agrees.
bool propagateConstants(Function &fn, Diagnostics &d, ConstantStats *stats = nullptr);
} // namespace ax::ir

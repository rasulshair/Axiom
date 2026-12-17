#pragma once
#include "axiom/ir.hpp"

namespace ax::ir {
/// Replace loads with a literal only when every incoming path agrees.
bool propagateConstants(Function &fn, Diagnostics &d);
} // namespace ax::ir

#pragma once
#include "axiom/ast.hpp"
namespace ax {
/// Validate all signatures and bodies, assigning stable binding IDs and expression types.
void analyze(Program &program, Diagnostics &d);
} // namespace ax

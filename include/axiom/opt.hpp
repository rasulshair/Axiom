#pragma once
#include "axiom/ast.hpp"
namespace ax {
/// Apply integer identities and evaluate literal-only subexpressions.
void fold(Program &program);
/// Remove dead statements while preserving all potentially observable behavior.
void eliminate(Program &program);
} // namespace ax

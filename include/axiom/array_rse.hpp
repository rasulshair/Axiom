#pragma once
#include "axiom/ir.hpp"
#include <set>

namespace ax::ir {
/// Find only redundant writes established by a single-block counted initialization
/// loop and its immediate exit. Unknown facts never justify deleting a store.
std::optional<std::set<size_t>> redundantArrayStores(const Function &fn, Diagnostics &d);
/// Remove proven writes, preserving index checks, operands, effects and CFG.
bool eliminateRedundantArrayStores(Function &fn, Diagnostics &d);
} // namespace ax::ir

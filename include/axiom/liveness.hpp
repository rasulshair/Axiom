#pragma once
#include "axiom/ir.hpp"
#include <set>

namespace ax::ir {
using Ids = std::set<size_t>;
struct Liveness {
  // Block boundaries contain slot IDs. The other sets name instruction sites.
  std::vector<Ids> in, out;
  Ids deadStores, mayTrap, prints, calls;
};
/// Compute conservative slot liveness on a verified graph, without rewriting it.
std::optional<Liveness> liveness(const Function &fn, Diagnostics &d);
/// Remove only dead writes. Leave the original graph intact on failure.
bool eliminateDeadStores(Function &fn, Diagnostics &d);
void dumpLiveness(std::ostream &out, const Program &program, Diagnostics &d);
} // namespace ax::ir

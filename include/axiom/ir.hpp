#pragma once
#include "axiom/ast.hpp"
#include <optional>
namespace ax::ir {
enum class Op : uint8_t {
  Param,
  Constant,
  Negate,
  Not,
  ToF64,
  Add,
  Sub,
  Mul,
  Div,
  Rem,
  Equal,
  NotEqual,
  Less,
  Greater,
  LessEqual,
  GreaterEqual,
  Branch,
  Jump,
  Join,
  Goto,
  Back,
  Slot,
  Load,
  Store,
  Print,
  Sqrt,
  Abs,
  Min,
  Max,
  Clock,
  Call,
  CallVoid,
  ArrayLocal,
  ArrayEnd,
  CheckIndex,
  ArrayLoad,
  ArrayStore,
  Return
};

// A value, array reference or scalar storage slot is identified by the zero-based position
// of its defining instruction.
struct Instruction {
  Op op;
  Type type;
  Loc loc;
  std::vector<size_t> operands;
  std::string literal; // Constant spelling, or callee name for Call or CallVoid.
  std::vector<size_t> targets{};
  bool writable = false;  // Array reference capability.
  unsigned dimension = 0; // CheckIndex: row versus column.
};
struct Function {
  std::string name;
  Type result;
  Loc loc;
  std::vector<Instruction> code;
  // First instruction of each nonempty block. Block 0 is the entry.
  std::vector<size_t> starts{0};
};

using Graphs = std::vector<Function>;

/// Identify scalar math built-ins and the runtime clock; print is a separate effect.
std::optional<Op> builtin(std::string_view name);

/// Verify structured control flow, dominance, local definitions and operand types.
/// Call targets and signatures require whole-program verification below.
bool verify(const Function &fn, Diagnostics &d);
/// Verify all functions and the signatures of their calls.
bool verify(const Graphs &program, Diagnostics &d);
/// Lower a type-checked scalar function, returning a locally verified graph.
std::optional<Function> lower(const ax::Function &source, Diagnostics &d, bool dse = false,
                              bool cprop = false, bool arrayRSE = false);
/// Lower and verify all functions, including cross-function call signatures.
std::optional<Graphs> lower(const ax::Program &source, Diagnostics &d, bool dse = false,
                            bool cprop = false, bool arrayRSE = false);
/// Print an analyzed program only if all functions lower and verify successfully.
void dump(std::ostream &out, const Program &program, Diagnostics &d, bool dse = false,
          bool cprop = false, bool arrayRSE = false);
} // namespace ax::ir

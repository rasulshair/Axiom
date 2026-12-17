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
  Return
};

// A value or scalar storage slot is identified by the zero-based position of its defining
// instruction.
struct Instruction {
  Op op;
  Type type;
  Loc loc;
  std::vector<size_t> operands;
  std::string literal;
  std::vector<size_t> targets{};
};
struct Function {
  std::string name;
  Type result;
  Loc loc;
  std::vector<Instruction> code;
  // First instruction of each nonempty block. Block 0 is the entry.
  std::vector<size_t> starts{0};
};

/// Verify structured control flow, dominance, definitions and operand types before use.
bool verify(const Function &fn, Diagnostics &d);
/// Lower a type-checked scalar function, returning only a verified graph.
std::optional<Function> lower(const ax::Function &source, Diagnostics &d, bool dse = false,
                              bool cprop = false);
/// Print an analyzed program only if all functions lower and verify successfully.
void dump(std::ostream &out, const Program &program, Diagnostics &d, bool dse = false,
          bool cprop = false);
} // namespace ax::ir

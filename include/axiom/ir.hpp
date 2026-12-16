#pragma once
#include "axiom/ast.hpp"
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
  Return
};

// A value is identified by the zero-based position of its defining instruction.
struct Instruction {
  Op op;
  Type type;
  Loc loc;
  std::vector<size_t> operands;
  std::string literal;
};
struct Function {
  std::string name;
  Type result;
  Loc loc;
  std::vector<Instruction> code;
};

/// Check definitions, scalar operand types and the final return before use.
bool verify(const Function &fn, Diagnostics &d);
/// Print an analyzed program only if all functions lower and verify successfully.
void dump(std::ostream &out, const Program &program, Diagnostics &d);
} // namespace ax::ir

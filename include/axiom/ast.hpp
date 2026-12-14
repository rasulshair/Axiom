#pragma once
#include "axiom/lexer.hpp"
#include <cstdint>
#include <memory>
namespace ax {
enum class Base : std::uint8_t { Unknown, Void, I64, F64, Bool, Array };
struct Type {
  Base base = Base::Unknown;
  uint64_t rows = 0, cols = 0;
  bool operator==(const Type &) const = default;
  /// Return the source spelling of this type.
  std::string str() const;
  /// All arithmetic operations require a scalar number.
  bool numeric() const { return base == Base::I64 || base == Base::F64; }
  /// Return element count after shape validation.
  uint64_t count() const { return rows * (cols == 0 ? 1 : cols); }
};
inline constexpr Type I64{Base::I64}, F64{Base::F64}, Bool{Base::Bool}, Void{Base::Void};
enum class Tag : std::uint8_t {
  Block,
  Let,
  Assign,
  If,
  While,
  For,
  Return,
  Eval,
  Name,
  Int,
  Real,
  Boolean,
  Index,
  Call,
  Unary,
  Binary,
  Cast
};
struct Node;
using Ptr = std::unique_ptr<Node>;
struct Node {
  Tag tag;
  Loc loc;
  std::string text;
  std::vector<Ptr> kids;
  Type type{};
  bool mut = false;
  unsigned id = 0;
  /// Allocate a syntax node with spelling owned independently of the source.
  Node(Tag t, Loc where, std::string_view spelling = {})
      : tag(t), loc(where), text(spelling) {}
  /// Access a required child.
  Node &at(size_t i) { return *kids.at(i); }
  /// Access a required child without mutating the tree.
  const Node &at(size_t i) const { return *kids.at(i); }
  /// Transfer ownership of a subtree.
  void add(Ptr child) { kids.push_back(std::move(child)); }
};
struct Function {
  std::string name;
  Loc loc;
  std::vector<Node> params;
  Type result = Void;
  Ptr body;
};
using Program = std::vector<Function>;
/// Parse the full token stream, synchronizing at statement boundaries.
Program parse(const std::vector<Token> &tokens, Diagnostics &d);
/// Print the syntax tree before or after type annotation.
void dumpAST(std::ostream &out, const Program &p);
} // namespace ax

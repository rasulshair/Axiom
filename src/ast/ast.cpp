#include "axiom/ast.hpp"
namespace ax {
std::string Type::str() const {
  if (base == Base::Array)
    return "[f64; " + std::to_string(rows) + (cols ? ", " + std::to_string(cols) : "") +
           "]";
  constexpr const char *names[] = {"unknown", "void", "i64", "f64", "bool"};
  return names[static_cast<int>(base)];
}
namespace {
void show(std::ostream &out, const Node &node, size_t indent) {
  constexpr const char *labels[] = {"block",  "let",  "assign", "if",     "while", "for",
                                    "return", "eval", "name",   "int",    "real",  "bool",
                                    "index",  "call", "unary",  "binary", "cast"};
  out << std::string(indent, ' ') << labels[static_cast<int>(node.tag)];
  if (node.mut)
    out << " mut";
  if (!node.text.empty())
    out << ' ' << node.text;
  if (node.type.base != Base::Unknown)
    out << " : " << node.type.str();
  out << '\n';
  for (const auto &child : node.kids)
    show(out, *child, indent + 2);
}
} // namespace
void dumpAST(std::ostream &out, const Program &p) {
  for (const auto &f : p) {
    out << "fn " << f.name << " -> " << f.result.str() << '\n';
    for (const auto &param : f.params)
      out << "  param " << (param.mut ? "mut " : "") << param.text << " : "
          << param.type.str() << '\n';
    show(out, *f.body, 2);
  }
}
} // namespace ax

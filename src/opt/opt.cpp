#include "axiom/opt.hpp"
#include <algorithm>
#include <bit>
#include <charconv>
#include <ranges>
#include <unordered_set>
namespace ax {
namespace {
// Even a value nobody reads can trigger a call, a bounds failure or a divide trap.
bool discardable(const Node &n) {
  if (n.tag == Tag::Call || n.tag == Tag::Index)
    return false;
  if (n.tag == Tag::Binary && (n.text == "/" || n.text == "%"))
    return false;
  return std::ranges::all_of(n.kids, [](const auto &ptr) { return discardable(*ptr); });
}
void replace(Ptr &parent, size_t index) {
  auto child = std::move(parent->kids[index]);
  parent = std::move(child);
}
int64_t value(const Node &n) {
  int64_t v = 0;
  std::from_chars(n.text.data(), n.text.data() + n.text.size(), v);
  return v;
}
void number(Node &n, uint64_t bits) {
  n.kids.clear();
  n.tag = Tag::Int;
  n.type = I64;
  n.text = std::to_string(std::bit_cast<int64_t>(bits));
}
void boolean(Node &n, bool v) {
  n.kids.clear();
  n.tag = Tag::Boolean;
  n.type = Bool;
  n.text = v ? "true" : "false";
}
void foldNode(Ptr &node) {
  Node &n = *node;
  for (auto &k : n.kids)
    foldNode(k);
  if (n.tag == Tag::Unary) {
    if (n.at(0).tag == Tag::Int)
      number(n, 0ULL - static_cast<uint64_t>(value(n.at(0))));
    else if (n.at(0).tag == Tag::Boolean)
      boolean(n, n.at(0).text == "false");
    return;
  }
  if (n.tag != Tag::Binary)
    return;
  const auto &left = n.at(0);
  const auto &right = n.at(1);
  const auto &op = n.text;
  if (left.tag == Tag::Boolean && (op == "&&" || op == "||")) {
    bool takeRight = (left.text == "true") == (op == "&&");
    replace(node, takeRight ? 1 : 0);
    return;
  }
  if (left.type != I64)
    return;
  if (left.tag == Tag::Int && right.tag == Tag::Int) {
    int64_t x = value(left), y = value(right);
    // Unsigned intermediates implement wrapping arithmetic without host UB.
    uint64_t a = x, b = y;
    if (op == "+")
      number(n, a + b);
    else if (op == "-")
      number(n, a - b);
    else if (op == "*")
      number(n, a * b);
    else if (op == "/" || op == "%") {
      if (y != 0 && !(x == INT64_MIN && y == -1))
        number(n, op == "/" ? x / y : x % y);
    } else if (op == "==")
      boolean(n, x == y);
    else if (op == "!=")
      boolean(n, x != y);
    else if (op == "<")
      boolean(n, x < y);
    else if (op == "<=")
      boolean(n, x <= y);
    else if (op == ">")
      boolean(n, x > y);
    else if (op == ">=")
      boolean(n, x >= y);
    return;
  }
  for (size_t i = 0; i < 2; ++i) {
    const auto &k = n.at(i);
    if (k.tag != Tag::Int)
      continue;
    auto v = value(k);
    if ((op == "+" && v == 0) || (op == "*" && v == 1) || (i == 1 && op == "-" && v == 0)) {
      replace(node, 1 - i);
      return;
    }
    if (op == "*" && v == 0 && discardable(n.at(1 - i))) {
      number(n, 0);
      return;
    }
  }
}
bool prune(Ptr &node) {
  if (node->tag == Tag::If && node->at(0).tag == Tag::Boolean) {
    if (node->at(0).text == "true")
      replace(node, 1);
    else if (node->kids.size() == 3)
      replace(node, 2);
    else
      node = std::make_unique<Node>(Tag::Block, node->loc);
    return prune(node);
  }
  auto &n = *node;
  if (n.tag == Tag::Return)
    return true;
  if (n.tag == Tag::Block) {
    for (size_t i = 0; i < n.kids.size(); ++i) {
      if (prune(n.kids[i])) {
        n.kids.resize(i + 1);
        return true;
      }
    }
  } else if (n.tag == Tag::If) {
    bool yes = prune(n.kids[1]);
    bool no = n.kids.size() == 3 && prune(n.kids[2]);
    return yes && no;
  } else if (n.tag == Tag::While || n.tag == Tag::For)
    prune(n.kids.back());
  return false;
}
// Walk backwards. Dropped initializers never keep earlier bindings alive.
void removeUnused(Node &n, std::unordered_set<unsigned> &used) {
  if (n.tag == Tag::Name || n.tag == Tag::Index)
    used.insert(n.id);
  for (auto &ptr : std::views::reverse(n.kids)) {
    if (ptr->tag == Tag::Let && !ptr->kids.empty() && !used.contains(ptr->id) &&
        discardable(ptr->at(0)))
      ptr.reset();
    else
      removeUnused(*ptr, used);
  }
  std::erase(n.kids, nullptr);
}
} // namespace
void fold(Program &p) {
  for (auto &f : p)
    foldNode(f.body);
}
void eliminate(Program &p) {
  for (auto &f : p) {
    prune(f.body);
    std::unordered_set<unsigned> used;
    removeUnused(*f.body, used);
  }
}
} // namespace ax

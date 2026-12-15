#include "axiom/lexer.hpp"
#include <gtest/gtest.h>
using namespace ax;
TEST(Lexer, Tokens) {
  Diagnostics d;
  auto words = lex("fn let mut if else while for in return as i64 f64 bool true false _ab4 "
                   "0 123.4 7E-2 1.5e+1 3..4 // tail",
                   d);
  ASSERT_FALSE(d.failed());
  ASSERT_EQ(words.size(), 24U);
  for (size_t i = 0; i < 15; i++)
    EXPECT_EQ(words[i].kind, Kind::Keyword);
  EXPECT_EQ(words[15].kind, Kind::Name);
  EXPECT_EQ(words[16].kind, Kind::Integer);
  for (size_t i = 17; i < 20; i++)
    EXPECT_EQ(words[i].kind, Kind::Float);
  EXPECT_EQ(words[21].text, "..");
  EXPECT_EQ(words.back().kind, Kind::End);
}
TEST(Lexer, Symbols) {
  Diagnostics d;
  auto t = lex("+ - * / % ( ) [ ] { } , ; : = ! < > -> .. == != <= >= && ||", d);
  EXPECT_FALSE(d.failed());
  ASSERT_EQ(t.size(), 27U);
  for (size_t i = 0; i < 26; i++)
    EXPECT_EQ(t[i].kind, Kind::Symbol);
}
TEST(Lexer, BadBytesAndExponent) {
  Diagnostics d;
  auto t = lex("//x\n  @ & | . 4e+", d);
  ASSERT_EQ(d.errors.size(), 5U);
  EXPECT_EQ(d.errors[0].loc.line, 2U);
  EXPECT_EQ(d.errors[0].loc.column, 3U);
  EXPECT_EQ(t.back().kind, Kind::End);
}
TEST(Lexer, EmbeddedNul) {
  Diagnostics d;
  lex(std::string_view("a\0b", 3), d);
  EXPECT_TRUE(d.failed());
}

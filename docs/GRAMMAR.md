# Axiom v0.1 grammar

Whitespace and // line comments separate tokens. Identifiers use ASCII letters,
digits and underscore and cannot start with a digit. All keywords are reserved.
The lexer recognizes decimal integers and floats with a fraction or exponent.
Signs are operators. A range ends before its upper bound.

~~~ebnf
program   = { function } EOF ;
function  = "fn" name "(" [ param { "," param } ] ")" [ "->" scalar ] block ;
param     = name ":" [ "mut" ] type ;
scalar    = "i64" | "f64" | "bool" ;
type      = scalar | "[" "f64" ";" integer [ "," integer ] "]" ;
block     = "{" { stmt } "}" ;
stmt      = "let" ["mut"] name [ ":" type ] [ "=" expr ] ";"
          | "return" [ expr ] ";"
          | "if" expr block [ "else" (block | "if" expr block) ]
          | "while" expr block
          | "for" name "in" expr ".." expr block
          | expr [ "=" expr ] ";" ;
expr      = and { "||" and } ;
and       = equal { "&&" equal } ;
equal     = relation { ("==" | "!=") relation } ;
relation  = sum { ("<" | ">" | "<=" | ">=") sum } ;
sum       = product { ("+" | "-") product } ;
product   = cast { ("*" | "/" | "%") cast } ;
cast      = unary [ "as" "f64" ] ;
unary     = ("!" | "-") unary | atom ;
atom      = integer | float | "true" | "false" | "(" expr ")"
          | name [ "(" [expr {"," expr}] ")" | "[" expr ["," expr] "]" ] ;
integer   = digit {digit} ;
float     = integer ("." integer [exponent] | exponent) ;
exponent  = ("e" | "E") ["+" | "-"] integer ;
~~~

Type checking restricts assignment to mutable names and indexed elements.
A scalar binding needs an initializer. Fixed arrays are declared with an explicit
shape. Only arrays take a mut parameter qualifier. The return arrow can be
omitted for procedures such as matmul. The entry point is fn main() -> i64.

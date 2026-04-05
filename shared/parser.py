from __future__ import annotations

from dataclasses import dataclass

from .ast_nodes import Assignment, BinaryExpr, Expr, UnaryExpr, Variable
from .tokenizer import Token, tokenize


class ParseError(ValueError):
    pass


@dataclass
class Parser:
    tokens: list[Token]
    index: int = 0

    @property
    def current(self) -> Token:
        return self.tokens[self.index]

    def advance(self) -> Token:
        token = self.current
        self.index += 1
        return token

    def expect(self, kind: str, value: str | None = None) -> Token:
        token = self.current
        if token.kind != kind or (value is not None and token.value != value):
            wanted = f"{kind} {value}" if value is not None else kind
            got = f"{token.kind} {token.value!r}".strip()
            raise ParseError(
                f"Expected {wanted} at column {token.position + 1}, found {got}"
            )
        return self.advance()

    def parse_assignment(self) -> Assignment:
        output = self.expect("IDENT").value
        self.expect("EQUALS")
        expr = self.parse_or()
        self.expect("EOF")
        return Assignment(output_name=output, expression=expr)

    def parse_or(self) -> Expr:
        expr = self.parse_xor()
        while self.current.kind == "OP" and self.current.value == "OR":
            op = self.advance().value
            right = self.parse_xor()
            expr = BinaryExpr(op=op, left=expr, right=right)
        return expr

    def parse_xor(self) -> Expr:
        expr = self.parse_and()
        while self.current.kind == "OP" and self.current.value == "XOR":
            op = self.advance().value
            right = self.parse_and()
            expr = BinaryExpr(op=op, left=expr, right=right)
        return expr

    def parse_and(self) -> Expr:
        expr = self.parse_unary()
        while self.current.kind == "OP" and self.current.value == "AND":
            op = self.advance().value
            right = self.parse_unary()
            expr = BinaryExpr(op=op, left=expr, right=right)
        return expr

    def parse_unary(self) -> Expr:
        if self.current.kind == "OP" and self.current.value == "NOT":
            op = self.advance().value
            return UnaryExpr(op=op, operand=self.parse_unary())
        return self.parse_primary()

    def parse_primary(self) -> Expr:
        token = self.current
        if token.kind == "IDENT":
            self.advance()
            return Variable(token.value)
        if token.kind == "LPAREN":
            self.advance()
            expr = self.parse_or()
            self.expect("RPAREN")
            return expr
        raise ParseError(
            f"Unexpected token {token.kind} {token.value!r} at column {token.position + 1}"
        )


def parse_expression(text: str) -> Assignment:
    parser = Parser(tokens=tokenize(text))
    return parser.parse_assignment()


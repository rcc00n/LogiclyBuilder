from __future__ import annotations

from dataclasses import dataclass


class Expr:
    def evaluate(self, context: dict[str, int]) -> int:
        raise NotImplementedError

    def variables(self) -> set[str]:
        raise NotImplementedError


@dataclass(frozen=True, slots=True)
class Variable(Expr):
    name: str

    def evaluate(self, context: dict[str, int]) -> int:
        if self.name not in context:
            raise KeyError(f"Missing variable '{self.name}' in evaluation context")
        return 1 if context[self.name] else 0

    def variables(self) -> set[str]:
        return {self.name}


@dataclass(frozen=True, slots=True)
class UnaryExpr(Expr):
    op: str
    operand: Expr

    def evaluate(self, context: dict[str, int]) -> int:
        value = self.operand.evaluate(context)
        if self.op == "NOT":
            return 0 if value else 1
        raise ValueError(f"Unsupported unary op {self.op}")

    def variables(self) -> set[str]:
        return self.operand.variables()


@dataclass(frozen=True, slots=True)
class BinaryExpr(Expr):
    op: str
    left: Expr
    right: Expr

    def evaluate(self, context: dict[str, int]) -> int:
        left_value = self.left.evaluate(context)
        right_value = self.right.evaluate(context)
        if self.op == "AND":
            return 1 if left_value and right_value else 0
        if self.op == "OR":
            return 1 if left_value or right_value else 0
        if self.op == "XOR":
            return left_value ^ right_value
        raise ValueError(f"Unsupported binary op {self.op}")

    def variables(self) -> set[str]:
        return self.left.variables() | self.right.variables()


@dataclass(frozen=True, slots=True)
class Assignment:
    output_name: str
    expression: Expr

    def evaluate(self, context: dict[str, int]) -> int:
        return self.expression.evaluate(context)

    def variables(self) -> list[str]:
        return sorted(self.expression.variables())


def format_expr(expr: Expr) -> str:
    if isinstance(expr, Variable):
        return expr.name
    if isinstance(expr, UnaryExpr):
        return f"{expr.op}({format_expr(expr.operand)})"
    if isinstance(expr, BinaryExpr):
        return f"({format_expr(expr.left)} {expr.op} {format_expr(expr.right)})"
    raise TypeError(f"Unsupported expression node: {type(expr)!r}")


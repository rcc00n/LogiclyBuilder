from shared.ast_nodes import BinaryExpr, UnaryExpr, Variable
from shared.parser import parse_expression
from shared.tokenizer import tokenize


def test_tokenizer_supports_words_and_symbols():
    tokens = tokenize("OUT = (A AND B) | !C XOR D")
    assert [token.kind for token in tokens[:8]] == [
        "IDENT",
        "EQUALS",
        "LPAREN",
        "IDENT",
        "OP",
        "IDENT",
        "RPAREN",
        "OP",
    ]
    assert [token.value for token in tokens if token.kind == "OP"] == ["AND", "OR", "NOT", "XOR"]


def test_parser_precedence():
    assignment = parse_expression("OUT=A|B^C&D")
    root = assignment.expression
    assert isinstance(root, BinaryExpr)
    assert root.op == "OR"
    assert isinstance(root.right, BinaryExpr)
    assert root.right.op == "XOR"
    assert isinstance(root.right.right, BinaryExpr)
    assert root.right.right.op == "AND"


def test_parser_parentheses_and_not():
    assignment = parse_expression("Y=!(A^B)")
    root = assignment.expression
    assert isinstance(root, UnaryExpr)
    assert root.op == "NOT"
    assert isinstance(root.operand, BinaryExpr)
    assert root.operand.op == "XOR"
    assert isinstance(root.operand.left, Variable)


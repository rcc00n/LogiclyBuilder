from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Token:
    kind: str
    value: str
    position: int


WORD_OPERATORS = {
    "NOT": "NOT",
    "AND": "AND",
    "OR": "OR",
    "XOR": "XOR",
}

SYMBOL_OPERATORS = {
    "!": "NOT",
    "&": "AND",
    "|": "OR",
    "^": "XOR",
}


class TokenizeError(ValueError):
    pass


def tokenize(text: str) -> list[Token]:
    tokens: list[Token] = []
    index = 0
    while index < len(text):
        char = text[index]
        if char.isspace():
            index += 1
            continue
        if char.isalpha() or char == "_":
            start = index
            index += 1
            while index < len(text) and (text[index].isalnum() or text[index] == "_"):
                index += 1
            word = text[start:index]
            upper = word.upper()
            if upper in WORD_OPERATORS:
                tokens.append(Token("OP", WORD_OPERATORS[upper], start))
            else:
                tokens.append(Token("IDENT", word, start))
            continue
        if char in SYMBOL_OPERATORS:
            tokens.append(Token("OP", SYMBOL_OPERATORS[char], index))
            index += 1
            continue
        if char == "(":
            tokens.append(Token("LPAREN", char, index))
            index += 1
            continue
        if char == ")":
            tokens.append(Token("RPAREN", char, index))
            index += 1
            continue
        if char == "=":
            tokens.append(Token("EQUALS", char, index))
            index += 1
            continue
        raise TokenizeError(f"Unexpected character '{char}' at column {index + 1}")
    tokens.append(Token("EOF", "", len(text)))
    return tokens


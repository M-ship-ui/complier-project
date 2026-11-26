"""Lexical analyzer (scanner) for the source language."""

from __future__ import annotations

from .errors import LexerError
from .tokens import KEYWORDS, Token, TokenType


class Lexer:
    """Converts source text into a stream of Tokens with line/column info."""

    def __init__(self, source: str) -> None:
        self.source = source
        self.pos = 0
        self.line = 1
        self.column = 1
        self.tokens: list[Token] = []

    def tokenize(self) -> list[Token]:
        while not self._at_end():
            ch = self._peek()

            # Skip whitespace
            if ch in (" ", "\t", "\r"):
                self._advance()
                continue
            if ch == "\n":
                self._advance_line()
                continue

            # Single-line comments: // or #
            if (ch == "/" and self._peek_next() == "/") or ch == "#":
                while not self._at_end() and self._peek() != "\n":
                    self._advance()
                continue

            # Multi-line comments: /* ... */
            if ch == "/" and self._peek_next() == "*":
                start_line, start_col = self.line, self.column
                self._advance()
                self._advance()
                closed = False
                while not self._at_end():
                    if self._peek() == "*" and self._peek_next() == "/":
                        self._advance()
                        self._advance()
                        closed = True
                        break
                    if self._peek() == "\n":
                        self._advance_line()
                    else:
                        self._advance()
                if not closed:
                    raise LexerError(
                        "Unterminated multi-line comment",
                        start_line,
                        start_col,
                        self.source,
                    )
                continue

            start_line, start_col = self.line, self.column

            # String literals
            if ch == '"':
                self.tokens.append(self._scan_string())
                continue

            # Number literals (int or float)
            if ch.isdigit():
                self.tokens.append(self._scan_number())
                continue

            # Identifiers and keywords
            if ch.isalpha() or ch == "_":
                self.tokens.append(self._scan_identifier())
                continue

            # Two-character operators
            two = ch + self._peek_next()
            two_char_map = {
                "==": TokenType.EQ,
                "!=": TokenType.NEQ,
                "<=": TokenType.LTE,
                ">=": TokenType.GTE,
                "->": TokenType.ARROW,
                "&&": TokenType.AND,
                "||": TokenType.OR,
            }
            if two in two_char_map:
                self._advance()
                self._advance()
                self.tokens.append(
                    Token(two_char_map[two], two, None, start_line, start_col)
                )
                continue

            # Single-character operators and delimiters
            one_char_map = {
                "+": TokenType.PLUS,
                "-": TokenType.MINUS,
                "*": TokenType.STAR,
                "/": TokenType.SLASH,
                "%": TokenType.PERCENT,
                "=": TokenType.ASSIGN,
                "<": TokenType.LT,
                ">": TokenType.GT,
                "!": TokenType.NOT,
                "(": TokenType.LPAREN,
                ")": TokenType.RPAREN,
                "{": TokenType.LBRACE,
                "}": TokenType.RBRACE,
                ",": TokenType.COMMA,
                ":": TokenType.COLON,
                ";": TokenType.SEMICOLON,
            }
            if ch in one_char_map:
                self._advance()
                self.tokens.append(
                    Token(one_char_map[ch], ch, None, start_line, start_col)
                )
                continue

            raise LexerError(
                f"Unexpected character '{ch}'",
                start_line,
                start_col,
                self.source,
            )

        self.tokens.append(Token(TokenType.EOF, "", None, self.line, self.column))
        return self.tokens

    def _scan_string(self) -> Token:
        start_line, start_col = self.line, self.column
        self._advance()  # opening quote
        chars: list[str] = []
        raw_chars: list[str] = ['"']

        escapes = {"n": "\n", "t": "\t", "r": "\r", '"': '"', "\\": "\\"}
        while not self._at_end():
            ch = self._peek()
            if ch == '"':
                self._advance()
                raw_chars.append('"')
                return Token(
                    TokenType.STRING_LIT,
                    "".join(raw_chars),
                    "".join(chars),
                    start_line,
                    start_col,
                )
            if ch == "\n":
                raise LexerError(
                    "Unterminated string literal",
                    start_line,
                    start_col,
                    self.source,
                )
            if ch == "\\":
                self._advance()
                raw_chars.append("\\")
                if self._at_end():
                    break
                esc = self._advance()
                raw_chars.append(esc)
                if esc not in escapes:
                    raise LexerError(
                        f"Invalid escape sequence '\\{esc}'",
                        self.line,
                        self.column - 1,
                        self.source,
                    )
                chars.append(escapes[esc])
                continue
            chars.append(self._advance())
            raw_chars.append(chars[-1])

        raise LexerError(
            "Unterminated string literal",
            start_line,
            start_col,
            self.source,
        )

    def _scan_number(self) -> Token:
        start_line, start_col = self.line, self.column
        digits: list[str] = []
        is_float = False

        while not self._at_end() and self._peek().isdigit():
            digits.append(self._advance())

        if (
            not self._at_end()
            and self._peek() == "."
            and self._peek_next().isdigit()
        ):
            is_float = True
            digits.append(self._advance())
            while not self._at_end() and self._peek().isdigit():
                digits.append(self._advance())

        lexeme = "".join(digits)
        if is_float:
            return Token(
                TokenType.FLOAT_LIT, lexeme, float(lexeme), start_line, start_col
            )
        return Token(TokenType.INT_LIT, lexeme, int(lexeme), start_line, start_col)

    def _scan_identifier(self) -> Token:
        start_line, start_col = self.line, self.column
        chars: list[str] = []
        while not self._at_end() and (self._peek().isalnum() or self._peek() == "_"):
            chars.append(self._advance())

        lexeme = "".join(chars)
        tok_type = KEYWORDS.get(lexeme, TokenType.IDENTIFIER)
        literal: object = None
        if tok_type == TokenType.BOOL_LIT:
            literal = lexeme == "true"
        return Token(tok_type, lexeme, literal, start_line, start_col)

    def _at_end(self) -> bool:
        return self.pos >= len(self.source)

    def _peek(self) -> str:
        if self._at_end():
            return "\0"
        return self.source[self.pos]

    def _peek_next(self) -> str:
        if self.pos + 1 >= len(self.source):
            return "\0"
        return self.source[self.pos + 1]

    def _advance(self) -> str:
        ch = self.source[self.pos]
        self.pos += 1
        self.column += 1
        return ch

    def _advance_line(self) -> None:
        self.pos += 1
        self.line += 1
        self.column = 1

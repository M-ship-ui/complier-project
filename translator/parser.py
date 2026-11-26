"""Recursive Descent Parser producing an Abstract Syntax Tree (AST)."""

from __future__ import annotations

from typing import Optional

from .ast_nodes import (
    Assign,
    ASTNode,
    BinaryOp,
    Block,
    CallExpr,
    ElifBranch,
    ExprStmt,
    ForStmt,
    FunctionDecl,
    Identifier,
    IfStmt,
    Literal,
    Param,
    PrintStmt,
    Program,
    ReturnStmt,
    UnaryOp,
    VarDecl,
    WhileStmt,
)
from .errors import ParserError
from .tokens import Token, TokenType

TYPE_TOKENS = {
    TokenType.TYPE_INT: "int",
    TokenType.TYPE_FLOAT: "float",
    TokenType.TYPE_BOOL: "bool",
    TokenType.TYPE_STRING: "string",
    TokenType.TYPE_VOID: "void",
}


class Parser:
    """Parses a token stream into a Program AST."""

    def __init__(self, tokens: list[Token], source: str = "") -> None:
        self.tokens = tokens
        self.source = source
        self.idx = 0

    def parse(self) -> Program:
        statements: list[ASTNode] = []
        while not self._check(TokenType.EOF):
            statements.append(self._parse_declaration())
        return Program(statements=statements, line=1, column=1)

    def _parse_declaration(self) -> ASTNode:
        if self._check(TokenType.FN):
            return self._parse_function()
        return self._parse_statement()

    def _parse_function(self) -> FunctionDecl:
        fn_tok = self._advance()
        name_tok = self._consume(TokenType.IDENTIFIER, "Expected function name")
        self._consume(TokenType.LPAREN, "Expected '(' after function name")

        params: list[Param] = []
        if not self._check(TokenType.RPAREN):
            while True:
                p_name = self._consume(TokenType.IDENTIFIER, "Expected parameter name")
                self._consume(TokenType.COLON, "Expected ':' before parameter type")
                p_type = self._parse_type_name(allow_void=False)
                params.append(
                    Param(
                        name=p_name.lexeme,
                        type_name=p_type,
                        line=p_name.line,
                        column=p_name.column,
                    )
                )
                if not self._match(TokenType.COMMA):
                    break

        self._consume(TokenType.RPAREN, "Expected ')' after parameters")
        return_type = "void"
        if self._match(TokenType.ARROW):
            return_type = self._parse_type_name(allow_void=True)

        body = self._parse_block()
        return FunctionDecl(
            name=name_tok.lexeme,
            params=params,
            return_type=return_type,
            body=body,
            line=fn_tok.line,
            column=fn_tok.column,
        )

    def _parse_type_name(self, allow_void: bool) -> str:
        tok = self._peek()
        if tok.type in TYPE_TOKENS:
            type_name = TYPE_TOKENS[tok.type]
            if type_name == "void" and not allow_void:
                raise ParserError(
                    "Type 'void' is only valid as a function return type",
                    tok.line,
                    tok.column,
                    self.source,
                )
            self._advance()
            return type_name
        raise ParserError(
            f"Expected type name (int, float, bool, string), got '{tok.lexeme or tok.type.name}'",
            tok.line,
            tok.column,
            self.source,
        )

    def _parse_statement(self) -> ASTNode:
        if self._check(TokenType.LET):
            return self._parse_var_decl(consume_semicolon=True)
        if self._check(TokenType.IF):
            return self._parse_if()
        if self._check(TokenType.WHILE):
            return self._parse_while()
        if self._check(TokenType.FOR):
            return self._parse_for()
        if self._check(TokenType.PRINT):
            return self._parse_print()
        if self._check(TokenType.RETURN):
            return self._parse_return()
        if self._check(TokenType.LBRACE):
            return self._parse_block()
        return self._parse_assign_or_expr(consume_semicolon=True)

    def _parse_var_decl(self, consume_semicolon: bool) -> VarDecl:
        let_tok = self._advance()
        name_tok = self._consume(TokenType.IDENTIFIER, "Expected variable name")
        declared_type: Optional[str] = None
        if self._match(TokenType.COLON):
            declared_type = self._parse_type_name(allow_void=False)
        self._consume(TokenType.ASSIGN, "Expected '=' in variable declaration")
        init = self._parse_expression()
        if consume_semicolon:
            self._consume(TokenType.SEMICOLON, "Expected ';' after variable declaration")
        return VarDecl(
            name=name_tok.lexeme,
            declared_type=declared_type,
            initializer=init,
            line=let_tok.line,
            column=let_tok.column,
        )

    def _parse_assign_or_expr(self, consume_semicolon: bool) -> ASTNode:
        if (
            self._check(TokenType.IDENTIFIER)
            and self._peek_next().type == TokenType.ASSIGN
        ):
            name_tok = self._advance()
            self._advance()  # '='
            val = self._parse_expression()
            if consume_semicolon:
                self._consume(TokenType.SEMICOLON, "Expected ';' after assignment")
            return Assign(
                name=name_tok.lexeme,
                value=val,
                line=name_tok.line,
                column=name_tok.column,
            )

        expr = self._parse_expression()
        if consume_semicolon:
            self._consume(TokenType.SEMICOLON, "Expected ';' after expression")
        return ExprStmt(expression=expr, line=expr.line, column=expr.column)

    def _parse_block(self) -> Block:
        lbrace = self._consume(TokenType.LBRACE, "Expected '{' to start block")
        stmts: list[ASTNode] = []
        while not self._check(TokenType.RBRACE) and not self._check(TokenType.EOF):
            stmts.append(self._parse_statement())
        self._consume(TokenType.RBRACE, "Expected '}' to close block")
        return Block(statements=stmts, line=lbrace.line, column=lbrace.column)

    def _parse_if(self) -> IfStmt:
        if_tok = self._advance()
        self._consume(TokenType.LPAREN, "Expected '(' after 'if'")
        cond = self._parse_expression()
        self._consume(TokenType.RPAREN, "Expected ')' after if condition")
        then_block = self._parse_block()

        elif_branches: list[ElifBranch] = []
        while self._match(TokenType.ELIF):
            elif_tok = self._previous()
            self._consume(TokenType.LPAREN, "Expected '(' after 'elif'")
            elif_cond = self._parse_expression()
            self._consume(TokenType.RPAREN, "Expected ')' after elif condition")
            elif_body = self._parse_block()
            elif_branches.append(
                ElifBranch(
                    condition=elif_cond,
                    body=elif_body,
                    line=elif_tok.line,
                    column=elif_tok.column,
                )
            )

        else_block: Optional[Block] = None
        if self._match(TokenType.ELSE):
            else_block = self._parse_block()

        return IfStmt(
            condition=cond,
            then_block=then_block,
            elif_branches=elif_branches,
            else_block=else_block,
            line=if_tok.line,
            column=if_tok.column,
        )

    def _parse_while(self) -> WhileStmt:
        while_tok = self._advance()
        self._consume(TokenType.LPAREN, "Expected '(' after 'while'")
        cond = self._parse_expression()
        self._consume(TokenType.RPAREN, "Expected ')' after while condition")
        body = self._parse_block()
        return WhileStmt(
            condition=cond,
            body=body,
            line=while_tok.line,
            column=while_tok.column,
        )

    def _parse_for(self) -> ForStmt:
        for_tok = self._advance()
        self._consume(TokenType.LPAREN, "Expected '(' after 'for'")

        init: Optional[ASTNode] = None
        if not self._check(TokenType.SEMICOLON):
            if self._check(TokenType.LET):
                init = self._parse_var_decl(consume_semicolon=False)
            else:
                init = self._parse_assign_or_expr(consume_semicolon=False)
        self._consume(TokenType.SEMICOLON, "Expected ';' after for-loop initializer")

        condition: Optional[ASTNode] = None
        if not self._check(TokenType.SEMICOLON):
            condition = self._parse_expression()
        self._consume(TokenType.SEMICOLON, "Expected ';' after for-loop condition")

        update: Optional[ASTNode] = None
        if not self._check(TokenType.RPAREN):
            update = self._parse_assign_or_expr(consume_semicolon=False)
        self._consume(TokenType.RPAREN, "Expected ')' after for-loop clauses")

        body = self._parse_block()
        return ForStmt(
            init=init,
            condition=condition,
            update=update,
            body=body,
            line=for_tok.line,
            column=for_tok.column,
        )

    def _parse_print(self) -> PrintStmt:
        print_tok = self._advance()
        self._consume(TokenType.LPAREN, "Expected '(' after 'print'")
        exprs: list[ASTNode] = []
        if not self._check(TokenType.RPAREN):
            while True:
                exprs.append(self._parse_expression())
                if not self._match(TokenType.COMMA):
                    break
        self._consume(TokenType.RPAREN, "Expected ')' after print arguments")
        self._consume(TokenType.SEMICOLON, "Expected ';' after print statement")
        return PrintStmt(
            expressions=exprs,
            line=print_tok.line,
            column=print_tok.column,
        )

    def _parse_return(self) -> ReturnStmt:
        ret_tok = self._advance()
        val: Optional[ASTNode] = None
        if not self._check(TokenType.SEMICOLON):
            val = self._parse_expression()
        self._consume(TokenType.SEMICOLON, "Expected ';' after return statement")
        return ReturnStmt(value=val, line=ret_tok.line, column=ret_tok.column)

    # --- Expressions (precedence climbing) ---

    def _parse_expression(self) -> ASTNode:
        return self._parse_or()

    def _parse_or(self) -> ASTNode:
        expr = self._parse_and()
        while self._match(TokenType.OR):
            tok = self._previous()
            right = self._parse_and()
            expr = BinaryOp(
                op="or", left=expr, right=right, line=tok.line, column=tok.column
            )
        return expr

    def _parse_and(self) -> ASTNode:
        expr = self._parse_equality()
        while self._match(TokenType.AND):
            tok = self._previous()
            right = self._parse_equality()
            expr = BinaryOp(
                op="and", left=expr, right=right, line=tok.line, column=tok.column
            )
        return expr

    def _parse_equality(self) -> ASTNode:
        expr = self._parse_comparison()
        while self._match(TokenType.EQ, TokenType.NEQ):
            tok = self._previous()
            right = self._parse_comparison()
            expr = BinaryOp(
                op=tok.lexeme, left=expr, right=right, line=tok.line, column=tok.column
            )
        return expr

    def _parse_comparison(self) -> ASTNode:
        expr = self._parse_term()
        while self._match(TokenType.LT, TokenType.LTE, TokenType.GT, TokenType.GTE):
            tok = self._previous()
            right = self._parse_term()
            expr = BinaryOp(
                op=tok.lexeme, left=expr, right=right, line=tok.line, column=tok.column
            )
        return expr

    def _parse_term(self) -> ASTNode:
        expr = self._parse_factor()
        while self._match(TokenType.PLUS, TokenType.MINUS):
            tok = self._previous()
            right = self._parse_factor()
            expr = BinaryOp(
                op=tok.lexeme, left=expr, right=right, line=tok.line, column=tok.column
            )
        return expr

    def _parse_factor(self) -> ASTNode:
        expr = self._parse_unary()
        while self._match(TokenType.STAR, TokenType.SLASH, TokenType.PERCENT):
            tok = self._previous()
            right = self._parse_unary()
            expr = BinaryOp(
                op=tok.lexeme, left=expr, right=right, line=tok.line, column=tok.column
            )
        return expr

    def _parse_unary(self) -> ASTNode:
        if self._match(TokenType.MINUS, TokenType.NOT):
            tok = self._previous()
            op = "not" if tok.type == TokenType.NOT else "-"
            operand = self._parse_unary()
            return UnaryOp(op=op, operand=operand, line=tok.line, column=tok.column)
        return self._parse_primary()

    def _parse_primary(self) -> ASTNode:
        tok = self._peek()
        if self._match(TokenType.INT_LIT):
            return Literal(
                value=tok.literal, type_name="int", line=tok.line, column=tok.column
            )
        if self._match(TokenType.FLOAT_LIT):
            return Literal(
                value=tok.literal, type_name="float", line=tok.line, column=tok.column
            )
        if self._match(TokenType.STRING_LIT):
            return Literal(
                value=tok.literal, type_name="string", line=tok.line, column=tok.column
            )
        if self._match(TokenType.BOOL_LIT):
            return Literal(
                value=tok.literal, type_name="bool", line=tok.line, column=tok.column
            )

        if self._match(TokenType.IDENTIFIER):
            if self._match(TokenType.LPAREN):
                args: list[ASTNode] = []
                if not self._check(TokenType.RPAREN):
                    while True:
                        args.append(self._parse_expression())
                        if not self._match(TokenType.COMMA):
                            break
                self._consume(TokenType.RPAREN, "Expected ')' after function arguments")
                return CallExpr(
                    callee=tok.lexeme,
                    arguments=args,
                    line=tok.line,
                    column=tok.column,
                )
            return Identifier(name=tok.lexeme, line=tok.line, column=tok.column)

        if self._match(TokenType.LPAREN):
            expr = self._parse_expression()
            self._consume(TokenType.RPAREN, "Expected ')' after expression")
            return expr

        raise ParserError(
            f"Unexpected token '{tok.lexeme or tok.type.name}'",
            tok.line,
            tok.column,
            self.source,
        )

    # --- Token helpers ---

    def _match(self, *types: TokenType) -> bool:
        for t in types:
            if self._check(t):
                self._advance()
                return True
        return False

    def _check(self, token_type: TokenType) -> bool:
        return self._peek().type == token_type

    def _advance(self) -> Token:
        tok = self.tokens[self.idx]
        if self.idx + 1 < len(self.tokens):
            self.idx += 1
        return tok

    def _peek(self) -> Token:
        return self.tokens[self.idx]

    def _peek_next(self) -> Token:
        if self.idx + 1 >= len(self.tokens):
            return self.tokens[-1]
        return self.tokens[self.idx + 1]

    def _previous(self) -> Token:
        return self.tokens[self.idx - 1]

    def _consume(self, token_type: TokenType, message: str) -> Token:
        if self._check(token_type):
            return self._advance()
        tok = self._peek()
        raise ParserError(
            f"{message} (got '{tok.lexeme or tok.type.name}')",
            tok.line,
            tok.column,
            self.source,
        )

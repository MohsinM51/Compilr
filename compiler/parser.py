"""
Recursive Descent Parser
=========================
Parses a stream of tokens from the Lexer into an Abstract Syntax Tree (AST).
Implements the full grammar of the Pascal-like language with error recovery.

Grammar (simplified):
  program -> PROGRAM id ; declarations subprogram_declarations compound_statement .
  declarations -> VAR identifier_list : type ; declarations | ε
  ...
"""

from .lexer import TokenType
from .ast_nodes import (
    ProgramNode, VarDeclNode, TypeNode, SubprogramNode, ParamNode,
    CompoundStatementNode, AssignNode, IfNode, WhileNode,
    ReadNode, WriteNode, CallNode, BinOpNode, UnaryOpNode,
    NumberNode, StringNode, IdentifierNode, ArrayAccessNode, NoOpNode
)
from .symbol_table import SymbolTable


class ParseError(Exception):
    """Raised when a parsing error occurs."""
    def __init__(self, message, line=0, column=0):
        self.message = message
        self.line = line
        self.column = column
        super().__init__(f"Line {line}, Col {column}: {message}")


class Parser:
    """
    Recursive Descent Parser for the Pascal-like language.

    Usage:
        parser = Parser(tokens)
        ast = parser.parse()
        errors = parser.errors
    """

    def __init__(self, tokens):
        self.tokens = tokens
        self.pos = 0
        self.errors = []
        self.symbol_table = SymbolTable()

    @property
    def current_token(self):
        if self.pos < len(self.tokens):
            return self.tokens[self.pos]
        return self.tokens[-1]  # EOF

    def peek(self, offset=1):
        idx = self.pos + offset
        if idx < len(self.tokens):
            return self.tokens[idx]
        return self.tokens[-1]

    def advance(self):
        """Advance to the next token."""
        token = self.current_token
        if self.pos < len(self.tokens) - 1:
            self.pos += 1
        return token

    def error(self, message, line=None, column=None):
        """Record a parse error and continue.

        By default the error is anchored at the current token; pass explicit
        line/column for checks that fire after the offending token has already
        been consumed (e.g. duplicate declarations).
        """
        tok = self.current_token
        err = {
            'line': tok.line if line is None else line,
            'column': tok.column if column is None else column,
            'message': message
        }
        self.errors.append(err)

    def expect(self, token_type, value=None):
        """
        Expect the current token to match type (and optionally value).
        Consumes the token if matched; records error and advances if not.
        """
        tok = self.current_token
        if tok.type == token_type and (value is None or tok.value == value):
            return self.advance()
        else:
            expected = f"'{value}'" if value else token_type
            got = f"'{tok.value}'" if tok.value else tok.type
            self.error(f"Expected {expected}, got {got}")
            # Advance past the bad token to prevent infinite loops,
            # unless it's a synchronization token we don't want to skip
            if tok.type != TokenType.EOF and tok.value not in ('end', 'begin', '.', ';'):
                self.advance()
            return tok

    def synchronize(self):
        """
        Panic-mode error recovery: skip tokens until a synchronization point.
        Synchronization tokens: ';', 'end', 'begin', '.', EOF
        """
        sync_values = {';', 'end', 'begin', '.'}
        while self.current_token.type != TokenType.EOF:
            if self.current_token.value in sync_values:
                return
            self.advance()

    def match(self, token_type, value=None):
        """Check if current token matches without consuming."""
        tok = self.current_token
        if tok.type == token_type and (value is None or tok.value == value):
            return True
        return False

    def match_any_value(self, token_type, values):
        """Check if current token type matches and value is in a set of values."""
        tok = self.current_token
        return tok.type == token_type and tok.value in values

    # ─────────────────── GRAMMAR RULES ───────────────────

    def parse(self):
        """
        Entry point: parse the entire program.
        program -> PROGRAM id ; declarations subprogram_declarations compound_statement .
        """
        self.symbol_table.enter_scope('global')
        node = self.parse_program()
        self.symbol_table.exit_scope()
        return node

    def parse_program(self):
        """program -> PROGRAM id ; declarations subprogram_declarations compound_statement ."""
        line = self.current_token.line
        self.expect(TokenType.RESERVED_WORD, 'program')

        name_tok = self.expect(TokenType.IDENTIFIER)
        name = name_tok.value if name_tok else 'unknown'

        self.symbol_table.define(name, 'program')

        self.expect(TokenType.DELIMITER, ';')

        declarations = self.parse_declarations()
        subprograms = self.parse_subprogram_declarations()
        body = self.parse_compound_statement()

        self.expect(TokenType.DELIMITER, '.')

        return ProgramNode(name, declarations, subprograms, body, line)

    def parse_declarations(self):
        """declarations -> VAR identifier_list : type ; declarations | ε"""
        declarations = []

        while self.match(TokenType.RESERVED_WORD, 'var'):
            self.advance()  # consume 'var'

            # Can have multiple declarations after a single VAR
            while True:
                line = self.current_token.line
                col = self.current_token.column
                names = self.parse_identifier_list()
                self.expect(TokenType.DELIMITER, ':')
                var_type = self.parse_type()

                # Register in symbol table
                for n in names:
                    _, is_dup = self.symbol_table.define(
                        n, 'variable',
                        data_type=var_type.base_type,
                        is_array=var_type.is_array,
                        array_size=var_type.array_size
                    )
                    if is_dup:
                        self.error(f"Duplicate declaration of '{n}' in this scope",
                                   line=line, column=col)

                declarations.append(VarDeclNode(names, var_type, line))
                self.expect(TokenType.DELIMITER, ';')

                # Check if next is another identifier list (another declaration under same VAR)
                if self.match(TokenType.IDENTIFIER):
                    # Peek ahead to see if this is id : type pattern
                    # We need to check if after identifiers there's a colon
                    saved_pos = self.pos
                    try:
                        # Try to see if this looks like another declaration
                        temp_pos = self.pos
                        while self.tokens[temp_pos].type == TokenType.IDENTIFIER:
                            temp_pos += 1
                            if temp_pos < len(self.tokens) and self.tokens[temp_pos].value == ',':
                                temp_pos += 1
                            else:
                                break
                        if temp_pos < len(self.tokens) and self.tokens[temp_pos].value == ':':
                            continue  # Another declaration
                        else:
                            break
                    except (IndexError, AttributeError):
                        break
                else:
                    break

        return declarations

    def parse_type(self):
        """type -> standard_type | ARRAY [ num ] OF standard_type"""
        line = self.current_token.line

        if self.match(TokenType.RESERVED_WORD, 'array'):
            self.advance()  # consume 'array'
            self.expect(TokenType.DELIMITER, '[')
            size_tok = self.expect(TokenType.INTEGER)
            size = int(size_tok.value) if size_tok and size_tok.type == TokenType.INTEGER else 0
            self.expect(TokenType.DELIMITER, ']')
            if self.match(TokenType.RESERVED_WORD, 'of'):
                self.advance()
            base = self.parse_standard_type()
            return TypeNode(base, is_array=True, array_size=size, line=line)
        else:
            base = self.parse_standard_type()
            return TypeNode(base, line=line)

    def parse_standard_type(self):
        """standard_type -> INTEGER"""
        if self.match(TokenType.RESERVED_WORD, 'integer'):
            self.advance()
            return 'integer'
        else:
            self.error(f"Expected type, got '{self.current_token.value}'")
            self.advance()
            return 'integer'

    def parse_subprogram_declarations(self):
        """subprogram_declarations -> subprogram_declaration ; subprogram_declarations | ε"""
        subprograms = []

        while self.match(TokenType.RESERVED_WORD, 'function') or \
              self.match(TokenType.RESERVED_WORD, 'procedure'):
            sub = self.parse_subprogram_declaration()
            subprograms.append(sub)
            self.expect(TokenType.DELIMITER, ';')

        return subprograms

    def parse_subprogram_declaration(self):
        """subprogram_declaration -> subprogram_head declarations compound_statement"""
        head_info = self.parse_subprogram_head()
        kind, name, params, return_type, line = head_info

        self.symbol_table.enter_scope(name)

        # Register parameters in new scope
        for param in params:
            ptype = param.param_type
            for pname in param.names:
                _, is_dup = self.symbol_table.define(
                    pname, 'parameter',
                    data_type=ptype.base_type if ptype else None,
                    is_array=ptype.is_array if ptype else False,
                    array_size=ptype.array_size if ptype else None
                )
                if is_dup:
                    self.error(f"Duplicate parameter '{pname}'", line=param.line)

        declarations = self.parse_declarations()
        body = self.parse_compound_statement()

        self.symbol_table.exit_scope()

        return SubprogramNode(kind, name, params, return_type, declarations, body, line)

    def parse_subprogram_head(self):
        """
        subprogram_head -> FUNCTION id arguments : standard_type ;
                        | PROCEDURE id arguments ;
        """
        line = self.current_token.line

        if self.match(TokenType.RESERVED_WORD, 'function'):
            self.advance()
            name_tok = self.expect(TokenType.IDENTIFIER)
            name = name_tok.value if name_tok else 'unknown'

            params = self.parse_arguments()

            self.expect(TokenType.DELIMITER, ':')
            ret_type_str = self.parse_standard_type()
            ret_type = TypeNode(ret_type_str, line=line)

            _, is_dup = self.symbol_table.define(
                name, 'function',
                data_type=ret_type_str,
                return_type=ret_type_str,
                params=params
            )
            if is_dup:
                self.error(f"Duplicate declaration of function '{name}'", line=line)

            self.expect(TokenType.DELIMITER, ';')
            return ('function', name, params, ret_type, line)

        elif self.match(TokenType.RESERVED_WORD, 'procedure'):
            self.advance()
            name_tok = self.expect(TokenType.IDENTIFIER)
            name = name_tok.value if name_tok else 'unknown'

            params = self.parse_arguments()

            _, is_dup = self.symbol_table.define(
                name, 'procedure',
                params=params
            )
            if is_dup:
                self.error(f"Duplicate declaration of procedure '{name}'", line=line)

            self.expect(TokenType.DELIMITER, ';')
            return ('procedure', name, params, None, line)

        else:
            self.error("Expected 'function' or 'procedure'")
            return ('procedure', 'unknown', [], None, line)

    def parse_arguments(self):
        """arguments -> ( parameter_list ) | ε"""
        if self.match(TokenType.DELIMITER, '('):
            self.advance()
            if self.match(TokenType.DELIMITER, ')'):
                self.advance()
                return []
            params = self.parse_parameter_list()
            self.expect(TokenType.DELIMITER, ')')
            return params
        return []

    def parse_parameter_list(self):
        """parameter_list -> identifier_list : type | identifier_list : type ; parameter_list"""
        params = []

        while True:
            line = self.current_token.line
            names = self.parse_identifier_list()
            self.expect(TokenType.DELIMITER, ':')
            param_type = self.parse_type()
            params.append(ParamNode(names, param_type, line))

            if self.match(TokenType.DELIMITER, ';'):
                self.advance()
            else:
                break

        return params

    def parse_compound_statement(self):
        """compound_statement -> BEGIN statement_list END"""
        line = self.current_token.line
        self.expect(TokenType.RESERVED_WORD, 'begin')
        stmts = self.parse_statement_list()
        self.expect(TokenType.RESERVED_WORD, 'end')
        return CompoundStatementNode(stmts, line)

    def parse_statement_list(self):
        """statement_list -> statement | statement ; statement_list"""
        statements = []
        stmt = self.parse_statement()
        statements.append(stmt)

        while self.match(TokenType.DELIMITER, ';'):
            self.advance()
            # Don't parse a statement if next is END
            if self.match(TokenType.RESERVED_WORD, 'end'):
                break
            stmt = self.parse_statement()
            statements.append(stmt)

        # Check for missing semicolons: if the next token starts a statement
        # but isn't 'end' or '.', we likely have a missing semicolon
        stmt_starters = {'if', 'while', 'begin', 'read', 'write'}
        while (self.match(TokenType.IDENTIFIER) or
               self.match_any_value(TokenType.RESERVED_WORD, stmt_starters)):
            self.error(f"Missing ';' before '{self.current_token.value}'")
            stmt = self.parse_statement()
            statements.append(stmt)
            # Consume optional semicolons after recovery
            while self.match(TokenType.DELIMITER, ';'):
                self.advance()
                if self.match(TokenType.RESERVED_WORD, 'end'):
                    break

        return statements

    def parse_statement(self):
        """
        statement -> variable := expression
                  | procedure_statement
                  | compound_statement
                  | IF expression THEN statement ELSE statement
                  | IF expression THEN statement
                  | WHILE expression DO statement
                  | read_statement
                  | write_statement
                  | ε (empty statement)
        """
        tok = self.current_token

        # compound_statement
        if self.match(TokenType.RESERVED_WORD, 'begin'):
            return self.parse_compound_statement()

        # if statement
        if self.match(TokenType.RESERVED_WORD, 'if'):
            return self.parse_if_statement()

        # while statement
        if self.match(TokenType.RESERVED_WORD, 'while'):
            return self.parse_while_statement()

        # read statement
        if self.match(TokenType.RESERVED_WORD, 'read'):
            return self.parse_read_statement()

        # write statement
        if self.match(TokenType.RESERVED_WORD, 'write'):
            return self.parse_write_statement()

        # assignment or procedure call (both start with identifier)
        if self.match(TokenType.IDENTIFIER):
            return self.parse_assignment_or_call()

        # Empty statement
        if self.match(TokenType.RESERVED_WORD, 'end') or \
           self.match(TokenType.RESERVED_WORD, 'else') or \
           self.match(TokenType.DELIMITER, ';') or \
           self.match(TokenType.DELIMITER, '.') or \
           self.match(TokenType.EOF, None):
            return NoOpNode(tok.line)

        # Error recovery: skip token and try to synchronize
        self.error(f"Unexpected token '{tok.value}' in statement")
        self.synchronize()
        return NoOpNode(tok.line)

    def parse_assignment_or_call(self):
        """
        Disambiguate:
          variable := expression  (assignment)
          id                      (procedure call with no args)
          id ( expression_list )  (procedure call with args)
          id [ expression ] := expression  (array assignment)
        """
        line = self.current_token.line
        name_tok = self.advance()
        name = name_tok.value

        # Array assignment: id [ expr ] := expr
        if self.match(TokenType.DELIMITER, '['):
            self.advance()
            index_expr = self.parse_expression()
            self.expect(TokenType.DELIMITER, ']')
            self.expect(TokenType.COMPOUND_SYMBOL, ':=')
            expr = self.parse_expression()
            target = ArrayAccessNode(name, index_expr, line)
            return AssignNode(target, expr, line)

        # Assignment: id := expression
        if self.match(TokenType.COMPOUND_SYMBOL, ':='):
            self.advance()
            expr = self.parse_expression()
            target = IdentifierNode(name, line)
            return AssignNode(target, expr, line)

        # Procedure call with arguments: id ( expression_list )
        if self.match(TokenType.DELIMITER, '('):
            self.advance()
            args = []
            if not self.match(TokenType.DELIMITER, ')'):
                args = self.parse_expression_list()
            self.expect(TokenType.DELIMITER, ')')
            return CallNode(name, args, line)

        # Procedure call with no arguments: id
        return CallNode(name, [], line)

    def parse_if_statement(self):
        """if expression then statement [else statement]"""
        line = self.current_token.line
        self.advance()  # consume 'if'
        condition = self.parse_expression()
        self.expect(TokenType.RESERVED_WORD, 'then')
        then_branch = self.parse_statement()

        else_branch = None
        if self.match(TokenType.RESERVED_WORD, 'else'):
            self.advance()
            else_branch = self.parse_statement()

        return IfNode(condition, then_branch, else_branch, line)

    def parse_while_statement(self):
        """while expression do statement"""
        line = self.current_token.line
        self.advance()  # consume 'while'
        condition = self.parse_expression()
        self.expect(TokenType.RESERVED_WORD, 'do')
        body = self.parse_statement()

        return WhileNode(condition, body, line)

    def parse_read_statement(self):
        """read ( variable_list )  where variable is id or id[expr]"""
        line = self.current_token.line
        self.advance()  # consume 'read'
        self.expect(TokenType.DELIMITER, '(')
        variables = self.parse_variable_list()
        self.expect(TokenType.DELIMITER, ')')
        return ReadNode(variables, line)

    def parse_variable_list(self):
        """variable_list -> variable | variable , variable_list"""
        variables = []
        variables.append(self.parse_variable())

        while self.match(TokenType.DELIMITER, ','):
            self.advance()
            variables.append(self.parse_variable())

        return variables

    def parse_variable(self):
        """variable -> id | id [ expression ]"""
        line = self.current_token.line
        tok = self.expect(TokenType.IDENTIFIER)
        name = tok.value if tok and tok.type == TokenType.IDENTIFIER else 'unknown'

        if self.match(TokenType.DELIMITER, '['):
            self.advance()
            index_expr = self.parse_expression()
            self.expect(TokenType.DELIMITER, ']')
            return ArrayAccessNode(name, index_expr, line)

        return IdentifierNode(name, line)

    def parse_write_statement(self):
        """write ( output_list )"""
        line = self.current_token.line
        self.advance()  # consume 'write'
        self.expect(TokenType.DELIMITER, '(')
        items = self.parse_output_list()
        self.expect(TokenType.DELIMITER, ')')
        return WriteNode(items, line)

    def parse_output_list(self):
        """output_list -> output_item | output_item , output_list"""
        items = []
        items.append(self.parse_output_item())

        while self.match(TokenType.DELIMITER, ','):
            self.advance()
            items.append(self.parse_output_item())

        return items

    def parse_output_item(self):
        """output_item -> string | expression"""
        if self.match(TokenType.STRING):
            tok = self.advance()
            return StringNode(tok.value, tok.line)
        return self.parse_expression()

    def parse_expression_list(self):
        """expression_list -> expression | expression , expression_list"""
        exprs = [self.parse_expression()]
        while self.match(TokenType.DELIMITER, ','):
            self.advance()
            exprs.append(self.parse_expression())
        return exprs

    def parse_identifier_list(self):
        """identifier_list -> id | id , identifier_list"""
        names = []
        tok = self.expect(TokenType.IDENTIFIER)
        names.append(tok.value if tok and tok.type == TokenType.IDENTIFIER else 'unknown')

        while self.match(TokenType.DELIMITER, ','):
            self.advance()
            tok = self.expect(TokenType.IDENTIFIER)
            names.append(tok.value if tok and tok.type == TokenType.IDENTIFIER else 'unknown')

        return names

    # ─────────────────── EXPRESSIONS ───────────────────

    def parse_expression(self):
        """expression -> simple_expression relop simple_expression | simple_expression"""
        line = self.current_token.line
        left = self.parse_simple_expression()

        relops = {'<', '>', '=', '<=', '>=', '<>'}
        if self.current_token.value in relops:
            op = self.advance().value
            right = self.parse_simple_expression()
            return BinOpNode(op, left, right, line)

        return left

    def parse_simple_expression(self):
        """simple_expression -> [sign] term { addop term }"""
        line = self.current_token.line

        # Optional leading sign
        sign = None
        if self.current_token.value in ('+', '-'):
            sign = self.advance().value

        left = self.parse_term()

        if sign == '-':
            left = UnaryOpNode('-', left, line)
        elif sign == '+':
            pass  # unary plus is a no-op

        addops = {'+', '-', 'or'}
        while self.current_token.value in addops:
            op = self.advance().value
            right = self.parse_term()
            left = BinOpNode(op, left, right, line)

        return left

    def parse_term(self):
        """term -> factor { mulop factor }"""
        line = self.current_token.line
        left = self.parse_factor()

        mulops = {'*', '/', 'div', 'mod', 'and'}
        while self.current_token.value in mulops:
            op = self.advance().value
            right = self.parse_factor()
            left = BinOpNode(op, left, right, line)

        return left

    def parse_factor(self):
        """
        factor -> id
               | id ( expression_list )   -- function call
               | id [ expression ]         -- array access
               | num
               | ( expression )
               | NOT factor
               | string
        """
        tok = self.current_token
        line = tok.line

        # Number
        if self.match(TokenType.INTEGER):
            self.advance()
            return NumberNode(int(tok.value), line)

        # String
        if self.match(TokenType.STRING):
            self.advance()
            return StringNode(tok.value, line)

        # NOT factor
        if self.match(TokenType.RESERVED_WORD, 'not'):
            self.advance()
            operand = self.parse_factor()
            return UnaryOpNode('not', operand, line)

        # Parenthesized expression
        if self.match(TokenType.DELIMITER, '('):
            self.advance()
            expr = self.parse_expression()
            self.expect(TokenType.DELIMITER, ')')
            return expr

        # Identifier, function call, or array access
        if self.match(TokenType.IDENTIFIER):
            self.advance()
            name = tok.value

            # Function call: id ( expression_list )
            if self.match(TokenType.DELIMITER, '('):
                self.advance()
                args = []
                if not self.match(TokenType.DELIMITER, ')'):
                    args = self.parse_expression_list()
                self.expect(TokenType.DELIMITER, ')')
                return CallNode(name, args, line)

            # Array access: id [ expression ]
            if self.match(TokenType.DELIMITER, '['):
                self.advance()
                index_expr = self.parse_expression()
                self.expect(TokenType.DELIMITER, ']')
                return ArrayAccessNode(name, index_expr, line)

            # Simple identifier
            return IdentifierNode(name, line)

        # Error
        self.error(f"Unexpected token in expression: '{tok.value}'")
        self.advance()
        return NumberNode(0, line)

    def get_ast_display(self, node, indent=0):
        """Return a pretty-printed string representation of the AST."""
        if node is None:
            return '  ' * indent + 'None\n'

        prefix = '  ' * indent
        result = ''

        if isinstance(node, ProgramNode):
            result += f"{prefix}Program: {node.name}\n"
            if node.declarations:
                result += f"{prefix}  Declarations:\n"
                for d in node.declarations:
                    result += self.get_ast_display(d, indent + 2)
            if node.subprograms:
                result += f"{prefix}  Subprograms:\n"
                for s in node.subprograms:
                    result += self.get_ast_display(s, indent + 2)
            result += f"{prefix}  Body:\n"
            result += self.get_ast_display(node.body, indent + 2)

        elif isinstance(node, VarDeclNode):
            type_str = node.var_type.base_type if node.var_type else '?'
            if node.var_type and node.var_type.is_array:
                type_str = f"array[{node.var_type.array_size}] of {type_str}"
            result += f"{prefix}VarDecl: {', '.join(node.names)} : {type_str}\n"

        elif isinstance(node, SubprogramNode):
            result += f"{prefix}{node.kind.title()}: {node.name}\n"
            if node.params:
                result += f"{prefix}  Params:\n"
                for p in node.params:
                    type_str = p.param_type.base_type if p.param_type else '?'
                    result += f"{prefix}    {', '.join(p.names)} : {type_str}\n"
            if node.return_type:
                result += f"{prefix}  Returns: {node.return_type.base_type}\n"
            if node.declarations:
                result += f"{prefix}  Local Vars:\n"
                for d in node.declarations:
                    result += self.get_ast_display(d, indent + 2)
            result += f"{prefix}  Body:\n"
            result += self.get_ast_display(node.body, indent + 2)

        elif isinstance(node, CompoundStatementNode):
            result += f"{prefix}Begin\n"
            for s in node.statements:
                result += self.get_ast_display(s, indent + 1)
            result += f"{prefix}End\n"

        elif isinstance(node, AssignNode):
            result += f"{prefix}Assign:\n"
            result += f"{prefix}  Target:\n"
            result += self.get_ast_display(node.target, indent + 2)
            result += f"{prefix}  Value:\n"
            result += self.get_ast_display(node.expression, indent + 2)

        elif isinstance(node, IfNode):
            result += f"{prefix}If:\n"
            result += f"{prefix}  Condition:\n"
            result += self.get_ast_display(node.condition, indent + 2)
            result += f"{prefix}  Then:\n"
            result += self.get_ast_display(node.then_branch, indent + 2)
            if node.else_branch:
                result += f"{prefix}  Else:\n"
                result += self.get_ast_display(node.else_branch, indent + 2)

        elif isinstance(node, WhileNode):
            result += f"{prefix}While:\n"
            result += f"{prefix}  Condition:\n"
            result += self.get_ast_display(node.condition, indent + 2)
            result += f"{prefix}  Body:\n"
            result += self.get_ast_display(node.body, indent + 2)

        elif isinstance(node, ReadNode):
            vars_str = ', '.join(v.name for v in node.variables)
            result += f"{prefix}Read: {vars_str}\n"

        elif isinstance(node, WriteNode):
            result += f"{prefix}Write:\n"
            for item in node.items:
                result += self.get_ast_display(item, indent + 1)

        elif isinstance(node, CallNode):
            result += f"{prefix}Call: {node.name}\n"
            if node.arguments:
                result += f"{prefix}  Args:\n"
                for a in node.arguments:
                    result += self.get_ast_display(a, indent + 2)

        elif isinstance(node, BinOpNode):
            result += f"{prefix}BinOp: {node.op}\n"
            result += self.get_ast_display(node.left, indent + 1)
            result += self.get_ast_display(node.right, indent + 1)

        elif isinstance(node, UnaryOpNode):
            result += f"{prefix}UnaryOp: {node.op}\n"
            result += self.get_ast_display(node.operand, indent + 1)

        elif isinstance(node, NumberNode):
            result += f"{prefix}Number: {node.value}\n"

        elif isinstance(node, StringNode):
            result += f"{prefix}String: {node.value!r}\n"

        elif isinstance(node, IdentifierNode):
            result += f"{prefix}Id: {node.name}\n"

        elif isinstance(node, ArrayAccessNode):
            result += f"{prefix}ArrayAccess: {node.name}\n"
            result += f"{prefix}  Index:\n"
            result += self.get_ast_display(node.index, indent + 2)

        elif isinstance(node, NoOpNode):
            result += f"{prefix}NoOp\n"

        else:
            result += f"{prefix}{node}\n"

        return result

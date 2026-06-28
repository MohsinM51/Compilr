"""
Lexical Analyzer (Lexer/Scanner)
================================
Tokenizes source code into a stream of tokens.

Token types:
  IDENTIFIER, INTEGER, STRING, RESERVED_WORD,
  DELIMITER, COMPOUND_SYMBOL, EOF, ERROR

Features:
  - Case-insensitive reserved word matching
  - 32-character identifier distinguishability
  - String escape sequences: \n, \t, \'
  - Comments starting with ! to end of line
  - Compound symbols: :=, <=, >=, <>
"""


class TokenType:
    """Enumeration of all token types."""
    IDENTIFIER = 'IDENTIFIER'
    INTEGER = 'INTEGER'
    STRING = 'STRING'
    RESERVED_WORD = 'RESERVED_WORD'
    DELIMITER = 'DELIMITER'
    COMPOUND_SYMBOL = 'COMPOUND_SYMBOL'
    EOF = 'EOF'
    ERROR = 'ERROR'


class Token:
    """Represents a single lexical token."""

    def __init__(self, token_type, value, line, column):
        self.type = token_type
        self.value = value
        self.line = line
        self.column = column

    def __repr__(self):
        return f"Token({self.type}, {self.value!r}, line={self.line}, col={self.column})"

    def to_dict(self):
        return {
            'type': self.type,
            'value': self.value,
            'line': self.line,
            'column': self.column
        }


# Reserved words of the language (stored lowercase for case-insensitive matching)
RESERVED_WORDS = {
    'and', 'array', 'begin', 'integer', 'do', 'else', 'end',
    'function', 'if', 'of', 'or', 'not', 'procedure', 'program',
    'read', 'then', 'var', 'while', 'write'
}

# Single-character delimiters
DELIMITERS = set('()[];:.,*-+/<=>') 

# Characters that can start a compound symbol
COMPOUND_STARTERS = {'<', '>', ':', '!'}


class Lexer:
    """
    Lexical Analyzer for the Pascal-like language.
    
    Usage:
        lexer = Lexer(source_code)
        tokens = lexer.tokenize()
    """

    def __init__(self, source):
        self.source = source
        self.pos = 0
        self.line = 1
        self.column = 1
        self.tokens = []
        self.errors = []
        self._identifier_map = {}  # For 32-char distinguishability

    @property
    def current_char(self):
        if self.pos < len(self.source):
            return self.source[self.pos]
        return None

    def advance(self):
        """Advance position by one character."""
        if self.pos < len(self.source):
            if self.source[self.pos] == '\n':
                self.line += 1
                self.column = 1
            else:
                self.column += 1
            self.pos += 1

    def peek(self, offset=1):
        """Look ahead by offset characters."""
        idx = self.pos + offset
        if idx < len(self.source):
            return self.source[idx]
        return None

    def skip_whitespace(self):
        """Skip spaces, tabs. Newlines are handled separately."""
        while self.current_char is not None and self.current_char in ' \t':
            self.advance()

    def skip_newlines(self):
        """Skip newline characters."""
        while self.current_char is not None and self.current_char in '\r\n':
            self.advance()

    def skip_comment(self):
        """Skip a comment: from ! to end of line."""
        while self.current_char is not None and self.current_char != '\n':
            self.advance()

    def read_identifier(self):
        """Read an identifier or reserved word."""
        start_line = self.line
        start_col = self.column
        result = []

        while self.current_char is not None and (self.current_char.isalnum() or self.current_char == '_'):
            result.append(self.current_char)
            self.advance()

        name = ''.join(result)
        lower_name = name.lower()

        # Check if it's a reserved word
        if lower_name in RESERVED_WORDS:
            return Token(TokenType.RESERVED_WORD, lower_name, start_line, start_col)

        # 32-character distinguishability: truncate to 32 chars for comparison
        canonical = lower_name[:32]
        if canonical in self._identifier_map:
            # Use the first occurrence's name
            stored_name = self._identifier_map[canonical]
            if stored_name.lower() != lower_name:
                # Names are indistinguishable but different — produce warning
                self.errors.append({
                    'line': start_line,
                    'column': start_col,
                    'message': f"Identifier '{name}' is indistinguishable from '{stored_name}' (first 32 chars match)"
                })
        else:
            self._identifier_map[canonical] = name

        return Token(TokenType.IDENTIFIER, canonical, start_line, start_col)

    def read_number(self):
        """Read an integer literal."""
        start_line = self.line
        start_col = self.column
        result = []

        while self.current_char is not None and self.current_char.isdigit():
            result.append(self.current_char)
            self.advance()

        # Check that the number isn't immediately followed by a letter (invalid token)
        if self.current_char is not None and self.current_char.isalpha():
            # Read the rest as an error token
            while self.current_char is not None and self.current_char.isalnum():
                result.append(self.current_char)
                self.advance()
            value = ''.join(result)
            self.errors.append({
                'line': start_line,
                'column': start_col,
                'message': f"Invalid token '{value}': numbers cannot be followed by letters"
            })
            return Token(TokenType.ERROR, value, start_line, start_col)

        value = ''.join(result)
        return Token(TokenType.INTEGER, value, start_line, start_col)

    def read_string(self):
        """Read a string literal delimited by apostrophes with escape sequences."""
        start_line = self.line
        start_col = self.column
        result = []
        self.advance()  # Skip opening apostrophe

        while self.current_char is not None:
            if self.current_char == '\n':
                # Strings cannot span multiple lines
                self.errors.append({
                    'line': start_line,
                    'column': start_col,
                    'message': "Unterminated string: newline in string literal"
                })
                return Token(TokenType.ERROR, ''.join(result), start_line, start_col)

            if self.current_char == '\\':
                # Escape sequence
                next_char = self.peek()
                if next_char == 'n':
                    result.append('\n')
                    self.advance()
                    self.advance()
                elif next_char == 't':
                    result.append('\t')
                    self.advance()
                    self.advance()
                elif next_char == "'":
                    result.append("'")
                    self.advance()
                    self.advance()
                elif next_char == '\\':
                    result.append('\\')
                    self.advance()
                    self.advance()
                else:
                    # Unknown escape — keep as is
                    result.append(self.current_char)
                    self.advance()
            elif self.current_char == "'":
                # End of string
                self.advance()  # Skip closing apostrophe
                return Token(TokenType.STRING, ''.join(result), start_line, start_col)
            else:
                result.append(self.current_char)
                self.advance()

        # Reached end of file without closing apostrophe
        self.errors.append({
            'line': start_line,
            'column': start_col,
            'message': "Unterminated string: reached end of file"
        })
        return Token(TokenType.ERROR, ''.join(result), start_line, start_col)

    def read_symbol(self):
        """Read a delimiter or compound symbol."""
        start_line = self.line
        start_col = self.column
        char = self.current_char

        # Check for compound symbols
        if char == '<':
            next_ch = self.peek()
            if next_ch == '=':
                self.advance()
                self.advance()
                return Token(TokenType.COMPOUND_SYMBOL, '<=', start_line, start_col)
            elif next_ch == '>':
                self.advance()
                self.advance()
                return Token(TokenType.COMPOUND_SYMBOL, '<>', start_line, start_col)
            else:
                self.advance()
                return Token(TokenType.DELIMITER, '<', start_line, start_col)

        elif char == '>':
            next_ch = self.peek()
            if next_ch == '=':
                self.advance()
                self.advance()
                return Token(TokenType.COMPOUND_SYMBOL, '>=', start_line, start_col)
            else:
                self.advance()
                return Token(TokenType.DELIMITER, '>', start_line, start_col)

        elif char == ':':
            next_ch = self.peek()
            if next_ch == '=':
                self.advance()
                self.advance()
                return Token(TokenType.COMPOUND_SYMBOL, ':=', start_line, start_col)
            else:
                self.advance()
                return Token(TokenType.DELIMITER, ':', start_line, start_col)

        elif char in DELIMITERS:
            self.advance()
            return Token(TokenType.DELIMITER, char, start_line, start_col)

        else:
            # Unknown character
            self.advance()
            self.errors.append({
                'line': start_line,
                'column': start_col,
                'message': f"Unexpected character: '{char}'"
            })
            return Token(TokenType.ERROR, char, start_line, start_col)

    def tokenize(self):
        """
        Tokenize the entire source code.
        Returns a list of Token objects.
        """
        self.tokens = []
        self.errors = []
        self.pos = 0
        self.line = 1
        self.column = 1
        self._identifier_map = {}

        while self.current_char is not None:
            # Skip whitespace
            if self.current_char in ' \t':
                self.skip_whitespace()
                continue

            # Skip newlines (they act as spaces except in comments and strings)
            if self.current_char in '\r\n':
                self.skip_newlines()
                continue

            # Comments
            if self.current_char == '!':
                self.skip_comment()
                continue

            # Identifiers and reserved words
            if self.current_char.isalpha():
                token = self.read_identifier()
                self.tokens.append(token)
                continue

            # Numbers
            if self.current_char.isdigit():
                token = self.read_number()
                self.tokens.append(token)
                continue

            # Strings
            if self.current_char == "'":
                token = self.read_string()
                self.tokens.append(token)
                continue

            # Delimiters and compound symbols
            if self.current_char in DELIMITERS or self.current_char in COMPOUND_STARTERS:
                token = self.read_symbol()
                self.tokens.append(token)
                continue

            # Unknown character
            start_line = self.line
            start_col = self.column
            char = self.current_char
            self.errors.append({
                'line': start_line,
                'column': start_col,
                'message': f"Unexpected character: '{char}'"
            })
            self.tokens.append(Token(TokenType.ERROR, char, start_line, start_col))
            self.advance()

        # Add EOF token
        self.tokens.append(Token(TokenType.EOF, '', self.line, self.column))
        return self.tokens

    def get_errors(self):
        """Return list of lexer errors."""
        return self.errors

    def get_token_summary(self):
        """Return a formatted summary of tokens for display."""
        lines = []
        lines.append(f"{'Type':<20} {'Value':<25} {'Line':<6} {'Col':<6}")
        lines.append('-' * 57)
        for tok in self.tokens:
            val_display = repr(tok.value) if tok.type == TokenType.STRING else tok.value
            lines.append(f"{tok.type:<20} {val_display:<25} {tok.line:<6} {tok.column:<6}")
        return '\n'.join(lines)

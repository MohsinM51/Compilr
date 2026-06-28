"""
Symbol Table
=============
Manages scoped symbol tables for variables, functions, and procedures.
Supports nested scopes for subprogram declarations.
"""


class Symbol:
    """Represents a symbol in the symbol table."""

    def __init__(self, name, kind, data_type=None, scope_level=0, **kwargs):
        self.name = name
        self.kind = kind              # 'variable', 'function', 'procedure', 'parameter', 'program'
        self.data_type = data_type    # TypeNode or type string
        self.scope_level = scope_level
        self.is_array = kwargs.get('is_array', False)
        self.array_size = kwargs.get('array_size', None)
        self.params = kwargs.get('params', [])          # For functions/procedures
        self.return_type = kwargs.get('return_type', None)  # For functions

    def __repr__(self):
        return f"Symbol({self.name!r}, kind={self.kind!r}, type={self.data_type!r}, level={self.scope_level})"

    def to_dict(self):
        d = {
            'name': self.name,
            'kind': self.kind,
            'data_type': str(self.data_type) if self.data_type else None,
            'scope_level': self.scope_level
        }
        if self.is_array:
            d['is_array'] = True
            d['array_size'] = self.array_size
        if self.params:
            d['params'] = [p.to_dict() if hasattr(p, 'to_dict') else str(p) for p in self.params]
        if self.return_type:
            d['return_type'] = str(self.return_type)
        return d


class Scope:
    """Represents a single scope level."""

    def __init__(self, name, level, parent=None):
        self.name = name
        self.level = level
        self.parent = parent
        self.symbols = {}

    def define(self, symbol):
        """Define a symbol in this scope."""
        self.symbols[symbol.name.lower()] = symbol

    def lookup(self, name):
        """Look up a symbol in this scope only."""
        return self.symbols.get(name.lower())

    def __repr__(self):
        return f"Scope({self.name!r}, level={self.level}, symbols={list(self.symbols.keys())})"


class SymbolTable:
    """
    Scoped symbol table manager.
    
    Supports nested scopes for program, functions, and procedures.
    """

    def __init__(self):
        self.scopes = []
        self.current_scope = None
        self.scope_level = 0
        self.all_symbols = []  # Flat list for reporting

    def enter_scope(self, name=''):
        """Enter a new scope level."""
        new_scope = Scope(name, self.scope_level, self.current_scope)
        self.scopes.append(new_scope)
        self.current_scope = new_scope
        self.scope_level += 1

    def exit_scope(self):
        """Exit the current scope level."""
        if self.current_scope and self.current_scope.parent:
            self.current_scope = self.current_scope.parent
            self.scope_level -= 1
        elif self.current_scope:
            self.current_scope = None
            self.scope_level -= 1

    def define(self, name, kind, data_type=None, **kwargs):
        """
        Define a symbol in the current scope.
        Returns (symbol, is_duplicate) tuple. If a symbol with the same name
        already exists in the current scope, returns (existing_symbol, True).
        """
        if self.current_scope is None:
            self.enter_scope('global')

        # Check for duplicate in current scope
        existing = self.current_scope.lookup(name)
        if existing is not None:
            return existing, True

        symbol = Symbol(
            name=name,
            kind=kind,
            data_type=data_type,
            scope_level=self.current_scope.level,
            **kwargs
        )
        self.current_scope.define(symbol)
        self.all_symbols.append(symbol)
        return symbol, False

    def lookup(self, name):
        """Look up a symbol, searching from current scope up to global."""
        scope = self.current_scope
        while scope is not None:
            symbol = scope.lookup(name)
            if symbol is not None:
                return symbol
            scope = scope.parent
        return None

    def lookup_current_scope(self, name):
        """Look up a symbol in the current scope only."""
        if self.current_scope:
            return self.current_scope.lookup(name)
        return None

    def get_all_symbols(self):
        """Return all defined symbols for display."""
        return self.all_symbols

    def get_symbol_table_display(self):
        """Return a formatted display of all symbols."""
        lines = []
        lines.append(f"{'Name':<20} {'Kind':<15} {'Type':<15} {'Scope':<6}")
        lines.append('-' * 56)
        for sym in self.all_symbols:
            type_str = str(sym.data_type) if sym.data_type else '-'
            if sym.is_array:
                type_str = f"array[{sym.array_size}] of {type_str}"
            lines.append(f"{sym.name:<20} {sym.kind:<15} {type_str:<15} {sym.scope_level:<6}")
        return '\n'.join(lines)

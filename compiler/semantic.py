"""
Semantic Analyzer
==================
Performs semantic validation by walking the AST after parsing.

Checks performed:
  - Undeclared variable/function/procedure usage
  - Invalid function/procedure calls (calling a variable, etc.)
  - Wrong argument count in calls
  - Type mismatches (string assigned to integer variable, etc.)
  - Invalid array access (indexing a non-array variable)
  - Using array variable without index
"""

from .ast_nodes import (
    ProgramNode, VarDeclNode, SubprogramNode, CompoundStatementNode,
    AssignNode, IfNode, WhileNode, ReadNode, WriteNode, CallNode,
    BinOpNode, UnaryOpNode, NumberNode, StringNode, IdentifierNode,
    ArrayAccessNode, NoOpNode
)
from .symbol_table import SymbolTable


class SemanticAnalyzer:
    """
    Walks the AST and performs semantic checks.

    Usage:
        analyzer = SemanticAnalyzer(symbol_table)
        analyzer.analyze(ast)
        errors = analyzer.errors
    """

    def __init__(self, symbol_table):
        self.symbol_table = symbol_table
        self.errors = []
        # Rebuild scoped lookups — we'll use a simpler approach:
        # maintain a stack of declared names per scope level
        self._scope_stack = []
        self._declared = {}  # name -> Symbol mapping for lookup
        self._builtins = {'read', 'write'}  # built-in procedures

    def error(self, message, line=0):
        """Record a semantic error."""
        self.errors.append({
            'line': line,
            'column': 0,
            'message': f"Semantic: {message}"
        })

    def analyze(self, ast):
        """Analyze the AST for semantic errors."""
        self.errors = []
        if ast is None:
            return
        self._visit(ast)
        return self.errors

    def _visit(self, node):
        """Dispatch to the appropriate visitor method."""
        if node is None:
            return None

        method_name = f'_visit_{type(node).__name__}'
        method = getattr(self, method_name, None)
        if method:
            return method(node)
        return None

    # ─────────────────── VISITORS ───────────────────

    def _visit_ProgramNode(self, node):
        # Enter global scope with all symbols from parser
        self._enter_scope()

        # Register program name
        self._declare(node.name, 'program', line=node.line)

        # Register global declarations
        for decl in node.declarations:
            self._visit(decl)

        # Register subprograms in global scope
        for sub in node.subprograms:
            self._declare_subprogram(sub)

        # Check subprogram bodies
        for sub in node.subprograms:
            self._visit_subprogram_body(sub)

        # Check main body
        self._visit(node.body)

        self._exit_scope()

    def _visit_VarDeclNode(self, node):
        # Declarations are registered — just record them for lookup
        for name in node.names:
            sym_info = {
                'kind': 'variable',
                'data_type': node.var_type.base_type if node.var_type else None,
                'is_array': node.var_type.is_array if node.var_type else False,
                'array_size': node.var_type.array_size if node.var_type else None,
                'line': node.line
            }
            self._declare(name, 'variable', sym_info=sym_info, line=node.line)

    def _declare_subprogram(self, node):
        """Register a subprogram in the current scope (before visiting its body)."""
        param_count = sum(len(p.names) for p in node.params)
        sym_info = {
            'kind': node.kind,
            'param_count': param_count,
            'params': node.params,
            'return_type': node.return_type,
            'line': node.line
        }
        self._declare(node.name, node.kind, sym_info=sym_info, line=node.line)

    def _visit_subprogram_body(self, node):
        """Visit the body of a subprogram in its own scope."""
        self._enter_scope()

        # Register function name in its own scope (for recursive calls and return assignment)
        if node.kind == 'function':
            sym_info = {
                'kind': 'function',
                'param_count': sum(len(p.names) for p in node.params),
                'params': node.params,
                'return_type': node.return_type,
                'line': node.line,
                'is_self': True  # marks that this is the function itself (for return assignment)
            }
            self._declare(node.name, 'function', sym_info=sym_info, line=node.line)

        # Register parameters
        for param in node.params:
            ptype = param.param_type
            for pname in param.names:
                sym_info = {
                    'kind': 'parameter',
                    'data_type': ptype.base_type if ptype else None,
                    'is_array': ptype.is_array if ptype else False,
                    'array_size': ptype.array_size if ptype else None,
                    'line': node.line
                }
                self._declare(pname, 'parameter', sym_info=sym_info, line=node.line)

        # Register local declarations
        for decl in node.declarations:
            self._visit(decl)

        # Check body
        self._visit(node.body)

        self._exit_scope()

    def _visit_CompoundStatementNode(self, node):
        for stmt in node.statements:
            self._visit(stmt)

    def _visit_AssignNode(self, node):
        # Check target
        if isinstance(node.target, IdentifierNode):
            sym = self._lookup(node.target.name)
            if sym is None:
                self.error(f"Undeclared variable '{node.target.name}'", node.line)
            elif sym.get('kind') in ('procedure',):
                self.error(f"Cannot assign to procedure '{node.target.name}'", node.line)
        elif isinstance(node.target, ArrayAccessNode):
            self._check_array_access(node.target)

        # Check expression
        expr_type = self._visit(node.expression)

        # Type check: can't assign string to integer variable
        if isinstance(node.target, IdentifierNode):
            sym = self._lookup(node.target.name)
            if sym and sym.get('data_type') == 'integer' and expr_type == 'string':
                self.error(f"Type mismatch: cannot assign string to integer variable '{node.target.name}'", node.line)

        return None

    def _visit_IfNode(self, node):
        self._visit(node.condition)
        self._visit(node.then_branch)
        if node.else_branch:
            self._visit(node.else_branch)

    def _visit_WhileNode(self, node):
        self._visit(node.condition)
        self._visit(node.body)

    def _visit_ReadNode(self, node):
        for var in node.variables:
            if isinstance(var, IdentifierNode):
                sym = self._lookup(var.name)
                if sym is None:
                    self.error(f"Undeclared variable '{var.name}' in read statement", var.line)
            elif isinstance(var, ArrayAccessNode):
                self._check_array_access(var)

    def _visit_WriteNode(self, node):
        for item in node.items:
            self._visit(item)

    def _visit_CallNode(self, node):
        # Built-in calls don't need checking
        if node.name in self._builtins:
            return None

        sym = self._lookup(node.name)
        if sym is None:
            self.error(f"Undeclared function/procedure '{node.name}'", node.line)
        elif sym.get('kind') not in ('function', 'procedure'):
            self.error(f"'{node.name}' is not a function or procedure (it is a {sym.get('kind')})", node.line)
        else:
            # Check argument count
            expected_count = sym.get('param_count', 0)
            actual_count = len(node.arguments)
            if actual_count != expected_count:
                self.error(
                    f"Wrong number of arguments for '{node.name}': "
                    f"expected {expected_count}, got {actual_count}",
                    node.line
                )

        # Check argument expressions
        for arg in node.arguments:
            self._visit(arg)

        # Return type for function calls
        if sym and sym.get('kind') == 'function' and sym.get('return_type'):
            return 'integer'  # functions return integer in this language
        return None

    def _visit_BinOpNode(self, node):
        left_type = self._visit(node.left)
        right_type = self._visit(node.right)

        # String operands in arithmetic/comparison (except write)
        if node.op in ('+', '-', '*', '/') and (left_type == 'string' or right_type == 'string'):
            self.error(f"Type mismatch: cannot use string in arithmetic expression", node.line)

        return 'integer'

    def _visit_UnaryOpNode(self, node):
        self._visit(node.operand)
        return 'integer'

    def _visit_NumberNode(self, node):
        return 'integer'

    def _visit_StringNode(self, node):
        return 'string'

    def _visit_IdentifierNode(self, node):
        sym = self._lookup(node.name)
        if sym is None:
            self.error(f"Undeclared variable '{node.name}'", node.line)
            return None

        # Check if using an array without an index
        if sym.get('is_array'):
            self.error(f"Array variable '{node.name}' used without index", node.line)
            return None

        if sym.get('kind') in ('procedure',):
            # Procedures don't have a value
            return None

        return sym.get('data_type', 'integer')

    def _visit_ArrayAccessNode(self, node):
        self._check_array_access(node)
        return 'integer'

    def _visit_NoOpNode(self, node):
        return None

    # ─────────────────── HELPERS ───────────────────

    def _check_array_access(self, node):
        """Validate array access: name must be declared and be an array."""
        sym = self._lookup(node.name)
        if sym is None:
            self.error(f"Undeclared variable '{node.name}'", node.line)
        elif not sym.get('is_array'):
            self.error(f"'{node.name}' is not an array", node.line)

        # Check index expression
        self._visit(node.index)

    def _enter_scope(self):
        """Enter a new scope level."""
        self._scope_stack.append({})

    def _exit_scope(self):
        """Exit the current scope level."""
        if self._scope_stack:
            scope = self._scope_stack.pop()
            # Remove scope-local declarations from the flat lookup
            for name in scope:
                # Restore parent scope's version if it exists
                found = False
                for parent_scope in reversed(self._scope_stack):
                    if name in parent_scope:
                        self._declared[name] = parent_scope[name]
                        found = True
                        break
                if not found and name in self._declared:
                    del self._declared[name]

    def _declare(self, name, kind, sym_info=None, line=0):
        """Declare a symbol in the current scope."""
        if sym_info is None:
            sym_info = {'kind': kind, 'line': line}
        key = name.lower()
        if self._scope_stack:
            self._scope_stack[-1][key] = sym_info
        self._declared[key] = sym_info

    def _lookup(self, name):
        """Look up a symbol by name."""
        return self._declared.get(name.lower())

"""
Abstract Syntax Tree (AST) Node Definitions
=============================================
Defines all AST node types used by the parser to represent
the structure of the source program.
"""


class ASTNode:
    """Base class for all AST nodes."""

    def __init__(self, node_type, line=0):
        self.node_type = node_type
        self.line = line

    def to_dict(self):
        """Convert AST node to dictionary for JSON serialization."""
        return {'type': self.node_type, 'line': self.line}


class ProgramNode(ASTNode):
    """Root node: program id; declarations subprograms compound_statement."""

    def __init__(self, name, declarations, subprograms, body, line=0):
        super().__init__('Program', line)
        self.name = name
        self.declarations = declarations    # list of VarDeclNode
        self.subprograms = subprograms      # list of SubprogramNode
        self.body = body                    # CompoundStatementNode

    def to_dict(self):
        return {
            'type': self.node_type,
            'name': self.name,
            'declarations': [d.to_dict() for d in self.declarations],
            'subprograms': [s.to_dict() for s in self.subprograms],
            'body': self.body.to_dict() if self.body else None,
            'line': self.line
        }


class VarDeclNode(ASTNode):
    """Variable declaration: identifier_list : type"""

    def __init__(self, names, var_type, line=0):
        super().__init__('VarDecl', line)
        self.names = names        # list of strings
        self.var_type = var_type  # TypeNode

    def to_dict(self):
        return {
            'type': self.node_type,
            'names': self.names,
            'var_type': self.var_type.to_dict() if self.var_type else None,
            'line': self.line
        }


class TypeNode(ASTNode):
    """Type specification: integer or array[num] of integer"""

    def __init__(self, base_type, is_array=False, array_size=None, line=0):
        super().__init__('Type', line)
        self.base_type = base_type      # 'integer'
        self.is_array = is_array
        self.array_size = array_size    # int or None

    def to_dict(self):
        d = {
            'type': self.node_type,
            'base_type': self.base_type,
            'line': self.line
        }
        if self.is_array:
            d['is_array'] = True
            d['array_size'] = self.array_size
        return d


class SubprogramNode(ASTNode):
    """Function or Procedure declaration."""

    def __init__(self, kind, name, params, return_type, declarations, body, line=0):
        super().__init__('Subprogram', line)
        self.kind = kind              # 'function' or 'procedure'
        self.name = name
        self.params = params          # list of ParamNode
        self.return_type = return_type  # TypeNode or None (for procedures)
        self.declarations = declarations
        self.body = body              # CompoundStatementNode

    def to_dict(self):
        return {
            'type': self.node_type,
            'kind': self.kind,
            'name': self.name,
            'params': [p.to_dict() for p in self.params],
            'return_type': self.return_type.to_dict() if self.return_type else None,
            'declarations': [d.to_dict() for d in self.declarations],
            'body': self.body.to_dict() if self.body else None,
            'line': self.line
        }


class ParamNode(ASTNode):
    """Parameter in a subprogram."""

    def __init__(self, names, param_type, line=0):
        super().__init__('Param', line)
        self.names = names            # list of strings
        self.param_type = param_type  # TypeNode

    def to_dict(self):
        return {
            'type': self.node_type,
            'names': self.names,
            'param_type': self.param_type.to_dict() if self.param_type else None,
            'line': self.line
        }


class CompoundStatementNode(ASTNode):
    """begin statement_list end"""

    def __init__(self, statements, line=0):
        super().__init__('CompoundStatement', line)
        self.statements = statements  # list of statement nodes

    def to_dict(self):
        return {
            'type': self.node_type,
            'statements': [s.to_dict() for s in self.statements],
            'line': self.line
        }


class AssignNode(ASTNode):
    """variable := expression"""

    def __init__(self, target, expression, line=0):
        super().__init__('Assign', line)
        self.target = target          # IdentifierNode or ArrayAccessNode
        self.expression = expression  # expression node

    def to_dict(self):
        return {
            'type': self.node_type,
            'target': self.target.to_dict(),
            'expression': self.expression.to_dict(),
            'line': self.line
        }


class IfNode(ASTNode):
    """if expression then statement [else statement]"""

    def __init__(self, condition, then_branch, else_branch=None, line=0):
        super().__init__('If', line)
        self.condition = condition
        self.then_branch = then_branch
        self.else_branch = else_branch

    def to_dict(self):
        d = {
            'type': self.node_type,
            'condition': self.condition.to_dict(),
            'then': self.then_branch.to_dict(),
            'line': self.line
        }
        if self.else_branch:
            d['else'] = self.else_branch.to_dict()
        return d


class WhileNode(ASTNode):
    """while expression do statement"""

    def __init__(self, condition, body, line=0):
        super().__init__('While', line)
        self.condition = condition
        self.body = body

    def to_dict(self):
        return {
            'type': self.node_type,
            'condition': self.condition.to_dict(),
            'body': self.body.to_dict(),
            'line': self.line
        }


class ReadNode(ASTNode):
    """read(identifier_list)"""

    def __init__(self, variables, line=0):
        super().__init__('Read', line)
        self.variables = variables  # list of IdentifierNode / ArrayAccessNode

    def to_dict(self):
        return {
            'type': self.node_type,
            'variables': [v.to_dict() for v in self.variables],
            'line': self.line
        }


class WriteNode(ASTNode):
    """write(output_list)"""

    def __init__(self, items, line=0):
        super().__init__('Write', line)
        self.items = items  # list of expression nodes or StringNode

    def to_dict(self):
        return {
            'type': self.node_type,
            'items': [i.to_dict() for i in self.items],
            'line': self.line
        }


class CallNode(ASTNode):
    """Procedure/function call: id(expression_list)"""

    def __init__(self, name, arguments, line=0):
        super().__init__('Call', line)
        self.name = name
        self.arguments = arguments  # list of expression nodes

    def to_dict(self):
        return {
            'type': self.node_type,
            'name': self.name,
            'arguments': [a.to_dict() for a in self.arguments],
            'line': self.line
        }


class BinOpNode(ASTNode):
    """Binary operation: left op right"""

    def __init__(self, op, left, right, line=0):
        super().__init__('BinOp', line)
        self.op = op
        self.left = left
        self.right = right

    def to_dict(self):
        return {
            'type': self.node_type,
            'op': self.op,
            'left': self.left.to_dict(),
            'right': self.right.to_dict(),
            'line': self.line
        }


class UnaryOpNode(ASTNode):
    """Unary operation: op operand (NOT, unary minus, unary plus)"""

    def __init__(self, op, operand, line=0):
        super().__init__('UnaryOp', line)
        self.op = op
        self.operand = operand

    def to_dict(self):
        return {
            'type': self.node_type,
            'op': self.op,
            'operand': self.operand.to_dict(),
            'line': self.line
        }


class NumberNode(ASTNode):
    """Integer literal."""

    def __init__(self, value, line=0):
        super().__init__('Number', line)
        self.value = value  # int

    def to_dict(self):
        return {
            'type': self.node_type,
            'value': self.value,
            'line': self.line
        }


class StringNode(ASTNode):
    """String literal."""

    def __init__(self, value, line=0):
        super().__init__('String', line)
        self.value = value  # str

    def to_dict(self):
        return {
            'type': self.node_type,
            'value': self.value,
            'line': self.line
        }


class IdentifierNode(ASTNode):
    """Identifier reference."""

    def __init__(self, name, line=0):
        super().__init__('Identifier', line)
        self.name = name

    def to_dict(self):
        return {
            'type': self.node_type,
            'name': self.name,
            'line': self.line
        }


class ArrayAccessNode(ASTNode):
    """Array access: id[expression]"""

    def __init__(self, name, index, line=0):
        super().__init__('ArrayAccess', line)
        self.name = name
        self.index = index  # expression node

    def to_dict(self):
        return {
            'type': self.node_type,
            'name': self.name,
            'index': self.index.to_dict(),
            'line': self.line
        }


class NoOpNode(ASTNode):
    """Empty statement placeholder."""

    def __init__(self, line=0):
        super().__init__('NoOp', line)

    def to_dict(self):
        return {'type': self.node_type, 'line': self.line}

"""
Intermediate Code Generator (ICG)
===================================
Generates Three-Address Code (TAC) from the Abstract Syntax Tree.

TAC instructions:
  - t1 = a + b         (arithmetic/logical)
  - t1 = -a            (unary)
  - if t1 goto L1       (conditional jump)
  - goto L1             (unconditional jump)
  - param x             (push parameter)
  - call proc, n        (call procedure with n args)
  - t1 = call func, n   (call function with n args)
  - read x              (read input)
  - write x             (write output)
  - t1 = a[i]           (array load)
  - a[i] = t1           (array store)
  - label L1:           (label)
"""

from .ast_nodes import (
    ProgramNode, VarDeclNode, SubprogramNode, CompoundStatementNode,
    AssignNode, IfNode, WhileNode, ReadNode, WriteNode, CallNode,
    BinOpNode, UnaryOpNode, NumberNode, StringNode, IdentifierNode,
    ArrayAccessNode, NoOpNode
)


class TACInstruction:
    """Represents a single Three-Address Code instruction."""

    def __init__(self, op, arg1=None, arg2=None, result=None, label=None):
        self.op = op
        self.arg1 = arg1
        self.arg2 = arg2
        self.result = result
        self.label = label

    def __str__(self):
        if self.op == 'label':
            return f"{self.result}:"
        elif self.op == 'goto':
            return f"    goto {self.result}"
        elif self.op == 'if_goto':
            return f"    if {self.arg1} goto {self.result}"
        elif self.op == 'iffalse_goto':
            return f"    ifFalse {self.arg1} goto {self.result}"
        elif self.op == 'param':
            return f"    param {self.arg1}"
        elif self.op == 'call':
            if self.result:
                return f"    {self.result} = call {self.arg1}, {self.arg2}"
            else:
                return f"    call {self.arg1}, {self.arg2}"
        elif self.op == 'return':
            if self.arg1:
                return f"    return {self.arg1}"
            return f"    return"
        elif self.op == 'read':
            return f"    read {self.result}"
        elif self.op == 'write':
            return f"    write {self.arg1}"
        elif self.op == 'assign':
            return f"    {self.result} = {self.arg1}"
        elif self.op == 'array_load':
            return f"    {self.result} = {self.arg1}[{self.arg2}]"
        elif self.op == 'array_store':
            return f"    {self.result}[{self.arg1}] = {self.arg2}"
        elif self.op in ('negate', 'not'):
            return f"    {self.result} = {self.op} {self.arg1}"
        elif self.op == 'proc_begin':
            return f"\n{self.arg1}:"
        elif self.op == 'proc_end':
            return f"    end {self.arg1}"
        elif self.op == 'program_begin':
            return f"--- Program {self.arg1} ---"
        elif self.op == 'program_end':
            return f"--- End Program ---"
        else:
            # Binary operation
            return f"    {self.result} = {self.arg1} {self.op} {self.arg2}"

    def to_dict(self):
        return {
            'op': self.op,
            'arg1': str(self.arg1) if self.arg1 is not None else None,
            'arg2': str(self.arg2) if self.arg2 is not None else None,
            'result': str(self.result) if self.result is not None else None
        }


class IntermediateCodeGenerator:
    """
    Generates Three-Address Code from the AST.

    Usage:
        icg = IntermediateCodeGenerator()
        instructions = icg.generate(ast)
    """

    def __init__(self):
        self.instructions = []
        self.temp_count = 0
        self.label_count = 0
        self.errors = []

    def new_temp(self):
        """Generate a new temporary variable name.

        Prefixed with '_' so it can never collide with a user identifier
        (source identifiers must start with a letter).
        """
        self.temp_count += 1
        return f"_t{self.temp_count}"

    def new_label(self):
        """Generate a new label name.

        Prefixed with '_' so it can never collide with a user identifier.
        """
        self.label_count += 1
        return f"_L{self.label_count}"

    def emit(self, op, arg1=None, arg2=None, result=None, label=None):
        """Emit a new TAC instruction."""
        instr = TACInstruction(op, arg1, arg2, result, label)
        self.instructions.append(instr)
        return instr

    def generate(self, ast):
        """Generate TAC for the entire program AST."""
        self.instructions = []
        self.temp_count = 0
        self.label_count = 0
        self.errors = []

        if ast is None:
            self.errors.append({'line': 0, 'message': 'No AST to generate code from'})
            return self.instructions

        self.gen_node(ast)
        return self.instructions

    def gen_node(self, node):
        """Dispatch to the appropriate generation method based on node type."""
        if node is None:
            return None

        method_name = f'gen_{type(node).__name__}'
        method = getattr(self, method_name, None)

        if method:
            return method(node)
        else:
            self.errors.append({
                'line': getattr(node, 'line', 0),
                'message': f'ICG: No handler for node type {type(node).__name__}'
            })
            return None

    # ─────────────────── NODE HANDLERS ───────────────────

    def gen_ProgramNode(self, node):
        """Generate code for the entire program."""
        self.emit('program_begin', arg1=node.name)

        # Generate subprograms first
        for sub in node.subprograms:
            self.gen_node(sub)

        # Generate main body
        self.emit('label', result='main')
        self.gen_node(node.body)
        self.emit('program_end')

    def gen_SubprogramNode(self, node):
        """Generate code for a function/procedure."""
        self.emit('proc_begin', arg1=node.name)

        # Generate body
        self.gen_node(node.body)

        self.emit('proc_end', arg1=node.name)

    def gen_CompoundStatementNode(self, node):
        """Generate code for a compound statement (begin...end)."""
        for stmt in node.statements:
            self.gen_node(stmt)

    def gen_AssignNode(self, node):
        """Generate code for assignment: target := expression."""
        value = self.gen_node(node.expression)

        if isinstance(node.target, ArrayAccessNode):
            index = self.gen_node(node.target.index)
            self.emit('array_store', arg1=index, arg2=value, result=node.target.name)
        elif isinstance(node.target, IdentifierNode):
            self.emit('assign', arg1=value, result=node.target.name)
        else:
            self.errors.append({
                'line': node.line,
                'message': 'Invalid assignment target'
            })

    def gen_IfNode(self, node):
        """Generate code for if-then[-else] statement."""
        condition = self.gen_node(node.condition)

        if node.else_branch:
            else_label = self.new_label()
            end_label = self.new_label()

            self.emit('iffalse_goto', arg1=condition, result=else_label)
            self.gen_node(node.then_branch)
            self.emit('goto', result=end_label)
            self.emit('label', result=else_label)
            self.gen_node(node.else_branch)
            self.emit('label', result=end_label)
        else:
            end_label = self.new_label()
            self.emit('iffalse_goto', arg1=condition, result=end_label)
            self.gen_node(node.then_branch)
            self.emit('label', result=end_label)

    def gen_WhileNode(self, node):
        """Generate code for while-do statement."""
        start_label = self.new_label()
        end_label = self.new_label()

        self.emit('label', result=start_label)
        condition = self.gen_node(node.condition)
        self.emit('iffalse_goto', arg1=condition, result=end_label)
        self.gen_node(node.body)
        self.emit('goto', result=start_label)
        self.emit('label', result=end_label)

    def gen_ReadNode(self, node):
        """Generate code for read statement."""
        for var in node.variables:
            if isinstance(var, IdentifierNode):
                self.emit('read', result=var.name)
            elif isinstance(var, ArrayAccessNode):
                index = self.gen_node(var.index)
                temp = self.new_temp()
                self.emit('read', result=temp)
                self.emit('array_store', arg1=index, arg2=temp, result=var.name)

    def gen_WriteNode(self, node):
        """Generate code for write statement."""
        for item in node.items:
            value = self.gen_node(item)
            self.emit('write', arg1=value)

    def gen_CallNode(self, node):
        """Generate code for procedure/function call."""
        # Evaluate and push arguments
        arg_temps = []
        for arg in node.arguments:
            temp = self.gen_node(arg)
            arg_temps.append(temp)

        for temp in arg_temps:
            self.emit('param', arg1=temp)

        # Call the procedure/function
        result_temp = self.new_temp()
        self.emit('call', arg1=node.name, arg2=len(node.arguments), result=result_temp)
        return result_temp

    def gen_BinOpNode(self, node):
        """Generate code for binary operation."""
        left = self.gen_node(node.left)
        right = self.gen_node(node.right)
        result = self.new_temp()

        # Map operators
        op_map = {
            '+': '+', '-': '-', '*': '*', '/': '/',
            'div': '/', 'mod': 'mod',
            '<': '<', '>': '>', '=': '==', '<>': '!=',
            '<=': '<=', '>=': '>=',
            'and': 'and', 'or': 'or'
        }
        op = op_map.get(node.op, node.op)
        self.emit(op, arg1=left, arg2=right, result=result)
        return result

    def gen_UnaryOpNode(self, node):
        """Generate code for unary operation."""
        operand = self.gen_node(node.operand)
        result = self.new_temp()

        if node.op == '-':
            self.emit('negate', arg1=operand, result=result)
        elif node.op == 'not':
            self.emit('not', arg1=operand, result=result)
        else:
            self.emit(node.op, arg1=operand, result=result)

        return result

    def gen_NumberNode(self, node):
        """Return the integer literal as a string."""
        return str(node.value)

    def gen_StringNode(self, node):
        """Return the string literal."""
        return repr(node.value)

    def gen_IdentifierNode(self, node):
        """Return the identifier name."""
        return node.name

    def gen_ArrayAccessNode(self, node):
        """Generate code for array access: id[expr]."""
        index = self.gen_node(node.index)
        result = self.new_temp()
        self.emit('array_load', arg1=node.name, arg2=index, result=result)
        return result

    def gen_NoOpNode(self, node):
        """No-op: generate nothing."""
        return None

    def get_tac_display(self):
        """Return formatted TAC output."""
        return '\n'.join(str(instr) for instr in self.instructions)

    def get_errors(self):
        """Return ICG errors."""
        return self.errors

"""
Target Code Generator
======================
Generates x86-like assembly pseudocode from Three-Address Code (TAC).

Produces:
  - Register allocation (simple register pool)
  - Stack frame management for procedures/functions
  - Instructions: MOV, ADD, SUB, MUL, DIV, CMP, JMP, JE, JNE, JL, JG,
                  JLE, JGE, PUSH, POP, CALL, RET, READ, WRITE
"""

from .icg import TACInstruction


class Register:
    """Represents a CPU register."""
    def __init__(self, name):
        self.name = name
        self.in_use = False
        self.contents = None  # What variable/temp is stored here

    def __str__(self):
        return self.name


class CodeGenerator:
    """
    Generates x86-like assembly from TAC.
    
    Usage:
        codegen = CodeGenerator()
        assembly = codegen.generate(tac_instructions)
    """

    def __init__(self):
        self.output = []
        self.registers = [
            Register('EAX'), Register('EBX'), Register('ECX'), Register('EDX')
        ]
        self.var_locations = {}  # variable -> stack offset or register
        self.stack_offset = 0
        self.current_proc = None
        self.string_literals = {}
        self.string_count = 0
        self.errors = []
        self.data_section = []
        self.in_proc = False

    def emit(self, instruction):
        """Emit an assembly instruction."""
        self.output.append(instruction)

    def emit_comment(self, comment):
        """Emit a comment."""
        self.output.append(f"    ; {comment}")

    def get_register(self):
        """Allocate a free register."""
        for reg in self.registers:
            if not reg.in_use:
                reg.in_use = True
                return reg
        # All registers in use — spill the first one
        reg = self.registers[0]
        if reg.contents:
            loc = self.get_var_location(reg.contents)
            self.emit(f"    MOV     {loc}, {reg.name}")
        reg.in_use = True
        reg.contents = None
        return reg

    def free_register(self, reg):
        """Free a register."""
        if isinstance(reg, Register):
            reg.in_use = False
            reg.contents = None

    def free_all_registers(self):
        """Free all registers."""
        for reg in self.registers:
            reg.in_use = False
            reg.contents = None

    def get_var_location(self, var_name):
        """Get the memory location for a variable."""
        if var_name is None:
            return '0'
        # Check if it's a number
        try:
            int(var_name)
            return var_name  # immediate value
        except (ValueError, TypeError):
            pass
        # Check if it's a string literal
        if isinstance(var_name, str) and var_name.startswith("'"):
            label = self.add_string_literal(var_name)
            return label
        # Check if it's in a register
        for reg in self.registers:
            if reg.contents == var_name:
                return reg.name
        # It's a memory variable
        if var_name not in self.var_locations:
            self.stack_offset += 4
            self.var_locations[var_name] = f"[EBP-{self.stack_offset}]"
        return self.var_locations[var_name]

    def add_string_literal(self, value):
        """Add a string literal to the data section."""
        if value not in self.string_literals:
            self.string_count += 1
            label = f"STR{self.string_count}"
            self.string_literals[value] = label
            self.data_section.append(f"    {label}:  DB {value}, 0")
        return self.string_literals[value]

    def generate(self, tac_instructions):
        """Generate assembly from TAC instructions."""
        self.output = []
        self.data_section = []
        self.var_locations = {}
        self.stack_offset = 0
        self.string_literals = {}
        self.string_count = 0
        self.errors = []

        for instr in tac_instructions:
            self.gen_instruction(instr)

        return self.get_assembly()

    def gen_instruction(self, instr):
        """Generate assembly for a single TAC instruction."""
        op = instr.op

        if op == 'program_begin':
            self.emit(f"; ========================================")
            self.emit(f"; Program: {instr.arg1}")
            self.emit(f"; Target: x86 Assembly (32-bit)")
            self.emit(f"; ========================================")
            self.emit(f"")
            self.emit(f"section .data")

        elif op == 'program_end':
            # Output data section
            for ds in self.data_section:
                self.output.insert(self.output.index('section .data') + 1, ds)
            self.emit(f"")
            self.emit(f"    ; Exit program")
            self.emit(f"    MOV     EAX, 1          ; sys_exit")
            self.emit(f"    XOR     EBX, EBX        ; exit code 0")
            self.emit(f"    INT     0x80")

        elif op == 'label':
            self.emit(f"")
            if instr.result == 'main':
                self.emit(f"section .text")
                self.emit(f"    global _start")
                self.emit(f"")
                self.emit(f"_start:")
                self.emit(f"    ; Main program entry")
                self.emit(f"    PUSH    EBP")
                self.emit(f"    MOV     EBP, ESP")
            else:
                self.emit(f"{instr.result}:")

        elif op == 'proc_begin':
            self.in_proc = True
            self.current_proc = instr.arg1
            self.free_all_registers()
            self.var_locations = {}
            self.stack_offset = 0
            self.emit(f"")
            self.emit(f"; --- Procedure/Function: {instr.arg1} ---")
            self.emit(f"{instr.arg1}:")
            self.emit(f"    PUSH    EBP")
            self.emit(f"    MOV     EBP, ESP")

        elif op == 'proc_end':
            self.emit(f"    ; End of {instr.arg1}")
            self.emit(f"    MOV     ESP, EBP")
            self.emit(f"    POP     EBP")
            self.emit(f"    RET")
            self.in_proc = False
            self.current_proc = None
            self.free_all_registers()

        elif op == 'assign':
            src = self.get_var_location(instr.arg1)
            dst = self.get_var_location(instr.result)
            reg = self.get_register()
            self.emit_comment(f"{instr.result} = {instr.arg1}")
            self.emit(f"    MOV     {reg.name}, {src}")
            self.emit(f"    MOV     {dst}, {reg.name}")
            reg.contents = instr.result
            self.free_register(reg)

        elif op in ('+', '-', '*', '/', 'mod'):
            self.gen_arithmetic(instr)

        elif op in ('<', '>', '==', '!=', '<=', '>='):
            self.gen_comparison(instr)

        elif op == 'and':
            src1 = self.get_var_location(instr.arg1)
            src2 = self.get_var_location(instr.arg2)
            dst = self.get_var_location(instr.result)
            reg = self.get_register()
            self.emit_comment(f"{instr.result} = {instr.arg1} AND {instr.arg2}")
            self.emit(f"    MOV     {reg.name}, {src1}")
            self.emit(f"    AND     {reg.name}, {src2}")
            self.emit(f"    MOV     {dst}, {reg.name}")
            self.free_register(reg)

        elif op == 'or':
            src1 = self.get_var_location(instr.arg1)
            src2 = self.get_var_location(instr.arg2)
            dst = self.get_var_location(instr.result)
            reg = self.get_register()
            self.emit_comment(f"{instr.result} = {instr.arg1} OR {instr.arg2}")
            self.emit(f"    MOV     {reg.name}, {src1}")
            self.emit(f"    OR      {reg.name}, {src2}")
            self.emit(f"    MOV     {dst}, {reg.name}")
            self.free_register(reg)

        elif op == 'negate':
            src = self.get_var_location(instr.arg1)
            dst = self.get_var_location(instr.result)
            reg = self.get_register()
            self.emit_comment(f"{instr.result} = -{instr.arg1}")
            self.emit(f"    MOV     {reg.name}, {src}")
            self.emit(f"    NEG     {reg.name}")
            self.emit(f"    MOV     {dst}, {reg.name}")
            self.free_register(reg)

        elif op == 'not':
            src = self.get_var_location(instr.arg1)
            dst = self.get_var_location(instr.result)
            reg = self.get_register()
            self.emit_comment(f"{instr.result} = NOT {instr.arg1}")
            self.emit(f"    MOV     {reg.name}, {src}")
            self.emit(f"    NOT     {reg.name}")
            self.emit(f"    MOV     {dst}, {reg.name}")
            self.free_register(reg)

        elif op == 'goto':
            self.emit(f"    JMP     {instr.result}")

        elif op == 'if_goto':
            src = self.get_var_location(instr.arg1)
            reg = self.get_register()
            self.emit(f"    MOV     {reg.name}, {src}")
            self.emit(f"    CMP     {reg.name}, 0")
            self.emit(f"    JNE     {instr.result}")
            self.free_register(reg)

        elif op == 'iffalse_goto':
            src = self.get_var_location(instr.arg1)
            reg = self.get_register()
            self.emit_comment(f"if NOT {instr.arg1} goto {instr.result}")
            self.emit(f"    MOV     {reg.name}, {src}")
            self.emit(f"    CMP     {reg.name}, 0")
            self.emit(f"    JE      {instr.result}")
            self.free_register(reg)

        elif op == 'param':
            src = self.get_var_location(instr.arg1)
            self.emit_comment(f"param {instr.arg1}")
            self.emit(f"    PUSH    {src}")

        elif op == 'call':
            self.emit_comment(f"call {instr.arg1} with {instr.arg2} args")
            self.emit(f"    CALL    {instr.arg1}")
            if instr.arg2 and int(instr.arg2) > 0:
                self.emit(f"    ADD     ESP, {int(instr.arg2) * 4}  ; clean up {instr.arg2} args")
            if instr.result:
                dst = self.get_var_location(instr.result)
                self.emit(f"    MOV     {dst}, EAX      ; return value")

        elif op == 'return':
            if instr.arg1:
                src = self.get_var_location(instr.arg1)
                self.emit(f"    MOV     EAX, {src}      ; return value")
            self.emit(f"    MOV     ESP, EBP")
            self.emit(f"    POP     EBP")
            self.emit(f"    RET")

        elif op == 'read':
            dst = self.get_var_location(instr.result)
            self.emit_comment(f"read {instr.result}")
            self.emit(f"    ; --- Read integer into {instr.result} ---")
            self.emit(f"    PUSH    {dst}           ; address of variable")
            self.emit(f"    CALL    _read_int")
            self.emit(f"    ADD     ESP, 4")
            self.emit(f"    MOV     {dst}, EAX")

        elif op == 'write':
            src = self.get_var_location(instr.arg1)
            self.emit_comment(f"write {instr.arg1}")
            if isinstance(instr.arg1, str) and (instr.arg1.startswith("'") or instr.arg1.startswith('"')):
                label = self.add_string_literal(instr.arg1)
                self.emit(f"    ; --- Write string ---")
                self.emit(f"    PUSH    {label}")
                self.emit(f"    CALL    _write_str")
                self.emit(f"    ADD     ESP, 4")
            else:
                self.emit(f"    ; --- Write integer {instr.arg1} ---")
                self.emit(f"    PUSH    {src}")
                self.emit(f"    CALL    _write_int")
                self.emit(f"    ADD     ESP, 4")

        elif op == 'array_load':
            # result = arg1[arg2]
            idx = self.get_var_location(instr.arg2)
            dst = self.get_var_location(instr.result)
            reg1 = self.get_register()
            reg2 = self.get_register()
            self.emit_comment(f"{instr.result} = {instr.arg1}[{instr.arg2}]")
            self.emit(f"    MOV     {reg1.name}, {idx}")
            self.emit(f"    SHL     {reg1.name}, 2        ; multiply index by 4 (int size)")
            self.emit(f"    LEA     {reg2.name}, [{instr.arg1}]")
            self.emit(f"    ADD     {reg2.name}, {reg1.name}")
            self.emit(f"    MOV     {reg1.name}, [{reg2.name}]")
            self.emit(f"    MOV     {dst}, {reg1.name}")
            self.free_register(reg1)
            self.free_register(reg2)

        elif op == 'array_store':
            # result[arg1] = arg2
            idx = self.get_var_location(instr.arg1)
            val = self.get_var_location(instr.arg2)
            reg1 = self.get_register()
            reg2 = self.get_register()
            self.emit_comment(f"{instr.result}[{instr.arg1}] = {instr.arg2}")
            self.emit(f"    MOV     {reg1.name}, {idx}")
            self.emit(f"    SHL     {reg1.name}, 2        ; multiply index by 4")
            self.emit(f"    LEA     {reg2.name}, [{instr.result}]")
            self.emit(f"    ADD     {reg2.name}, {reg1.name}")
            self.emit(f"    MOV     {reg1.name}, {val}")
            self.emit(f"    MOV     [{reg2.name}], {reg1.name}")
            self.free_register(reg1)
            self.free_register(reg2)

    def gen_arithmetic(self, instr):
        """Generate assembly for arithmetic operations."""
        src1 = self.get_var_location(instr.arg1)
        src2 = self.get_var_location(instr.arg2)
        dst = self.get_var_location(instr.result)
        reg = self.get_register()

        op_name = {'+': 'ADD', '-': 'SUB', '*': 'IMUL', '/': 'DIV'}
        self.emit_comment(f"{instr.result} = {instr.arg1} {instr.op} {instr.arg2}")

        if instr.op in ('/', 'mod'):
            # IDIV uses EAX (dividend) and EDX (sign-extension/remainder),
            # so the divisor must live in a different register (EBX) — never
            # EAX or EDX, or it would clobber the dividend.
            self.emit(f"    MOV     EAX, {src1}")
            self.emit(f"    CDQ                     ; sign-extend EAX into EDX:EAX")
            self.emit(f"    MOV     EBX, {src2}")
            if instr.op == '/':
                self.emit(f"    IDIV    EBX             ; EAX = quotient")
                self.emit(f"    MOV     {dst}, EAX")
            else:
                self.emit(f"    IDIV    EBX             ; EDX = remainder")
                self.emit(f"    MOV     {dst}, EDX")
        elif instr.op == '*':
            self.emit(f"    MOV     {reg.name}, {src1}")
            self.emit(f"    IMUL    {reg.name}, {src2}")
            self.emit(f"    MOV     {dst}, {reg.name}")
        else:
            self.emit(f"    MOV     {reg.name}, {src1}")
            self.emit(f"    {op_name[instr.op]}     {reg.name}, {src2}")
            self.emit(f"    MOV     {dst}, {reg.name}")

        self.free_register(reg)

    def gen_comparison(self, instr):
        """Generate assembly for comparison operations."""
        src1 = self.get_var_location(instr.arg1)
        src2 = self.get_var_location(instr.arg2)
        dst = self.get_var_location(instr.result)

        jmp_map = {
            '<': 'JL', '>': 'JG', '==': 'JE', '!=': 'JNE',
            '<=': 'JLE', '>=': 'JGE'
        }
        jmp = jmp_map[instr.op]

        true_label = f"_cmp_true_{self.string_count}"
        end_label = f"_cmp_end_{self.string_count}"
        self.string_count += 1

        reg1 = self.get_register()
        reg2 = self.get_register()

        self.emit_comment(f"{instr.result} = {instr.arg1} {instr.op} {instr.arg2}")
        self.emit(f"    MOV     {reg1.name}, {src1}")
        self.emit(f"    MOV     {reg2.name}, {src2}")
        self.emit(f"    CMP     {reg1.name}, {reg2.name}")
        self.emit(f"    {jmp}     {true_label}")
        self.emit(f"    MOV     {reg1.name}, 0          ; false")
        self.emit(f"    JMP     {end_label}")
        self.emit(f"{true_label}:")
        self.emit(f"    MOV     {reg1.name}, 1          ; true")
        self.emit(f"{end_label}:")
        self.emit(f"    MOV     {dst}, {reg1.name}")

        self.free_register(reg1)
        self.free_register(reg2)

    def get_assembly(self):
        """Return the complete assembly output as a string."""
        return '\n'.join(self.output)

    def get_assembly_lines(self):
        """Return assembly as list of lines."""
        return self.output

    def get_errors(self):
        """Return code generation errors."""
        return self.errors

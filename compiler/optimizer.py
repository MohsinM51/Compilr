"""
TAC Optimizer
==============
Performs basic optimizations on Three-Address Code (TAC).

Optimizations implemented:
  1. Constant Folding — Evaluate constant expressions at compile time
  2. Dead Code Elimination — Remove assignments to temporaries never used
  3. Redundant Assignment Removal — Remove x = x patterns and duplicate assignments

Each optimization is applied as a separate pass, producing
a log of transformations for display.
"""

from .icg import TACInstruction


class TACOptimizer:
    """
    Performs optimization passes on TAC instructions.

    Usage:
        optimizer = TACOptimizer()
        optimized = optimizer.optimize(tac_instructions)
        log = optimizer.get_optimization_log()
    """

    def __init__(self):
        self.log = []          # Human-readable log of optimizations
        self.stats = {
            'constant_folds': 0,
            'dead_code_removed': 0,
            'redundant_removed': 0,
            'total_before': 0,
            'total_after': 0
        }

    def optimize(self, instructions):
        """Run all optimization passes and return optimized instructions."""
        self.log = []
        self.stats = {
            'constant_folds': 0,
            'dead_code_removed': 0,
            'redundant_removed': 0,
            'total_before': len(instructions),
            'total_after': 0
        }

        result = list(instructions)

        # Pass 1: Constant Folding
        result = self._constant_folding(result)

        # Pass 2: Redundant Assignment Removal
        result = self._redundant_assignment_removal(result)

        # Pass 3: Dead Code Elimination
        result = self._dead_code_elimination(result)

        self.stats['total_after'] = len(result)
        removed = self.stats['total_before'] - self.stats['total_after']

        self.log.append("")
        self.log.append(f"═══ Optimization Summary ═══")
        self.log.append(f"  Constant folds:        {self.stats['constant_folds']}")
        self.log.append(f"  Dead code removed:     {self.stats['dead_code_removed']}")
        self.log.append(f"  Redundant removed:     {self.stats['redundant_removed']}")
        self.log.append(f"  Instructions before:   {self.stats['total_before']}")
        self.log.append(f"  Instructions after:    {self.stats['total_after']}")
        self.log.append(f"  Total eliminated:      {removed}")

        return result

    def _is_constant(self, val):
        """Check if a value is an integer constant."""
        if val is None:
            return False
        try:
            int(str(val))
            return True
        except (ValueError, TypeError):
            return False

    @staticmethod
    def _trunc_div(a, b):
        """Integer division truncating toward zero, matching x86 IDIV
        (Python's // floors, which differs for negative operands)."""
        q = abs(a) // abs(b)
        return -q if (a < 0) != (b < 0) else q

    @staticmethod
    def _trunc_mod(a, b):
        """Remainder consistent with _trunc_div / IDIV: the sign of the
        result follows the dividend (Python's % follows the divisor)."""
        return a - b * TACOptimizer._trunc_div(a, b)

    def _constant_folding(self, instructions):
        """
        Pass 1: Constant Folding
        Evaluate binary operations on two constants at compile time.
        e.g., t1 = 3 + 5  →  t1 = 8
        """
        result = []
        folded_values = {}  # Track folded constants: temp -> value

        for instr in instructions:
            if instr.op in ('+', '-', '*', '/', 'mod') and \
               self._is_constant(instr.arg1) and self._is_constant(instr.arg2):
                a = int(str(instr.arg1))
                b = int(str(instr.arg2))
                try:
                    if instr.op == '+':
                        val = a + b
                    elif instr.op == '-':
                        val = a - b
                    elif instr.op == '*':
                        val = a * b
                    elif instr.op == '/':
                        if b != 0:
                            val = self._trunc_div(a, b)
                        else:
                            result.append(instr)
                            continue
                    elif instr.op == 'mod':
                        if b != 0:
                            val = self._trunc_mod(a, b)
                        else:
                            result.append(instr)
                            continue
                    else:
                        result.append(instr)
                        continue

                    self.log.append(
                        f"[FOLD] {instr.result} = {instr.arg1} {instr.op} {instr.arg2}  →  "
                        f"{instr.result} = {val}"
                    )
                    new_instr = TACInstruction('assign', arg1=str(val), result=instr.result)
                    result.append(new_instr)
                    folded_values[instr.result] = str(val)
                    self.stats['constant_folds'] += 1
                except Exception:
                    result.append(instr)

            elif instr.op == 'negate' and self._is_constant(instr.arg1):
                val = -int(str(instr.arg1))
                self.log.append(
                    f"[FOLD] {instr.result} = negate {instr.arg1}  →  "
                    f"{instr.result} = {val}"
                )
                new_instr = TACInstruction('assign', arg1=str(val), result=instr.result)
                result.append(new_instr)
                folded_values[instr.result] = str(val)
                self.stats['constant_folds'] += 1

            else:
                # Propagate folded constants into operands
                new_instr = instr
                changed = False

                if instr.arg1 and str(instr.arg1) in folded_values and \
                   instr.op not in ('label', 'proc_begin', 'proc_end',
                                     'program_begin', 'program_end', 'call'):
                    new_arg1 = folded_values[str(instr.arg1)]
                    if instr.op in ('+', '-', '*', '/', 'mod') or instr.op == 'assign':
                        new_instr = TACInstruction(
                            instr.op, arg1=new_arg1, arg2=instr.arg2,
                            result=instr.result, label=instr.label
                        )
                        changed = True

                if instr.arg2 and str(instr.arg2) in folded_values and \
                   instr.op in ('+', '-', '*', '/', 'mod'):
                    new_arg2 = folded_values[str(instr.arg2)]
                    new_instr = TACInstruction(
                        new_instr.op, arg1=new_instr.arg1, arg2=new_arg2,
                        result=new_instr.result, label=new_instr.label
                    )
                    changed = True

                # If after propagation both are constants, fold again
                if changed and new_instr.op in ('+', '-', '*', '/', 'mod') and \
                   self._is_constant(new_instr.arg1) and self._is_constant(new_instr.arg2):
                    a = int(str(new_instr.arg1))
                    b = int(str(new_instr.arg2))
                    try:
                        if new_instr.op == '+':
                            val = a + b
                        elif new_instr.op == '-':
                            val = a - b
                        elif new_instr.op == '*':
                            val = a * b
                        elif new_instr.op == '/' and b != 0:
                            val = self._trunc_div(a, b)
                        elif new_instr.op == 'mod' and b != 0:
                            val = self._trunc_mod(a, b)
                        else:
                            result.append(new_instr)
                            continue
                        self.log.append(
                            f"[FOLD+PROP] {new_instr.result} = {new_instr.arg1} {new_instr.op} "
                            f"{new_instr.arg2}  →  {new_instr.result} = {val}"
                        )
                        new_instr = TACInstruction('assign', arg1=str(val), result=new_instr.result)
                        folded_values[new_instr.result] = str(val)
                        self.stats['constant_folds'] += 1
                    except Exception:
                        pass

                result.append(new_instr)

        return result

    def _redundant_assignment_removal(self, instructions):
        """
        Pass 2: Redundant Assignment Removal
        Remove: x = x (self-assignment)
        Remove consecutive: x = a; x = b  →  x = b (if x not used between)
        """
        result = []

        for i, instr in enumerate(instructions):
            # Remove self-assignments: x = x
            if instr.op == 'assign' and instr.arg1 == instr.result:
                self.log.append(
                    f"[REDUNDANT] Removed self-assignment: {instr.result} = {instr.arg1}"
                )
                self.stats['redundant_removed'] += 1
                continue

            # Check for consecutive assignment override (same target, no use between)
            if instr.op == 'assign' and i + 1 < len(instructions):
                next_instr = instructions[i + 1]
                if next_instr.op == 'assign' and next_instr.result == instr.result:
                    # Check if the value is not used by the next instruction
                    if str(instr.result) != str(next_instr.arg1):
                        self.log.append(
                            f"[REDUNDANT] Removed overwritten assignment: "
                            f"{instr.result} = {instr.arg1} (overwritten by next)"
                        )
                        self.stats['redundant_removed'] += 1
                        continue

            result.append(instr)

        return result

    def _dead_code_elimination(self, instructions):
        """
        Pass 3: Dead Code Elimination
        Remove assignments to temporaries (t1, t2, ...) that are never
        subsequently referenced.
        """
        # Build use set: all variable names that appear as arg1, arg2, or in control flow
        used = set()
        for instr in instructions:
            if instr.arg1 is not None:
                used.add(str(instr.arg1))
            if instr.arg2 is not None:
                used.add(str(instr.arg2))

        result = []
        for instr in instructions:
            # Only eliminate temp assignments (_t1, _t2...) that are never used
            if instr.op == 'assign' and instr.result and \
               instr.result.startswith('_t') and instr.result[2:].isdigit():
                if instr.result not in used:
                    self.log.append(
                        f"[DEAD] Removed dead assignment: {instr.result} = {instr.arg1}"
                    )
                    self.stats['dead_code_removed'] += 1
                    continue

            # Also eliminate dead binary ops to unused temps
            if instr.op in ('+', '-', '*', '/', 'mod', 'negate', 'not',
                            '<', '>', '==', '!=', '<=', '>=', 'and', 'or'):
                if instr.result and instr.result.startswith('_t') and \
                   instr.result[2:].isdigit() and instr.result not in used:
                    self.log.append(
                        f"[DEAD] Removed dead computation: {instr.result} = ..."
                    )
                    self.stats['dead_code_removed'] += 1
                    continue

            result.append(instr)

        return result

    def get_optimization_log(self):
        """Return the optimization log as a formatted string."""
        return '\n'.join(self.log) if self.log else 'No optimizations applied.'

    def get_optimized_tac_display(self, instructions):
        """Return formatted optimized TAC output."""
        return '\n'.join(str(instr) for instr in instructions)

    def get_stats(self):
        """Return optimization statistics."""
        return self.stats

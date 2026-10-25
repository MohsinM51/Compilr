"""
Compiler Pipeline — Automated Test Suite
==========================================
Tests all phases of the compiler: Lexer, Parser, Semantic Analyzer,
Intermediate Code Generator (ICG), and Code Generator.

Run with:
    python -m pytest tests/test_compiler.py -v
"""

import os
import sys
import pytest

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from compiler.lexer import Lexer, TokenType
from compiler.parser import Parser
from compiler.semantic import SemanticAnalyzer
from compiler.icg import IntermediateCodeGenerator
from compiler.codegen import CodeGenerator
from compiler.listing import ListingGenerator


# ═══════════════════════════════════════════════════════════
# HELPERS
# ═══════════════════════════════════════════════════════════

def compile_full(source):
    """Run the full pipeline and return (all_errors, has_tac, has_asm)."""
    all_errors = []

    lexer = Lexer(source)
    tokens = lexer.tokenize()
    all_errors.extend(lexer.get_errors())

    parser = Parser(tokens)
    ast = parser.parse()
    all_errors.extend(parser.errors)

    has_tac = False
    has_asm = False

    if len(all_errors) == 0:
        analyzer = SemanticAnalyzer(parser.symbol_table)
        sem_errors = analyzer.analyze(ast)
        all_errors.extend(sem_errors)

    if len(all_errors) == 0 and ast:
        icg = IntermediateCodeGenerator()
        tac = icg.generate(ast)
        all_errors.extend(icg.get_errors())
        has_tac = len(tac) > 0

        if len(all_errors) == 0 and tac:
            codegen = CodeGenerator()
            asm = codegen.generate(tac)
            all_errors.extend(codegen.get_errors())
            has_asm = len(asm.strip()) > 0

    return all_errors, has_tac, has_asm


def get_sample_path(name):
    """Get path to a sample program."""
    return os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        'samples', name
    )


def load_sample(name):
    """Load a sample program source."""
    path = get_sample_path(name)
    with open(path) as f:
        return f.read()


# ═══════════════════════════════════════════════════════════
# TEST: VALID SAMPLE PROGRAMS COMPILE SUCCESSFULLY
# ═══════════════════════════════════════════════════════════

class TestValidSamples:
    """All valid sample programs should compile with zero errors."""

    def test_hello(self):
        source = load_sample('valid_hello.src')
        errors, has_tac, has_asm = compile_full(source)
        assert len(errors) == 0, f"Expected 0 errors, got {errors}"
        assert has_tac, "Should produce TAC"
        assert has_asm, "Should produce assembly"

    def test_factorial(self):
        source = load_sample('valid_factorial.src')
        errors, has_tac, has_asm = compile_full(source)
        assert len(errors) == 0, f"Expected 0 errors, got {errors}"
        assert has_tac
        assert has_asm

    def test_fibonacci(self):
        source = load_sample('valid_fibonacci.src')
        errors, has_tac, has_asm = compile_full(source)
        assert len(errors) == 0, f"Expected 0 errors, got {errors}"
        assert has_tac
        assert has_asm

    def test_gcd(self):
        source = load_sample('valid_gcd.src')
        errors, has_tac, has_asm = compile_full(source)
        assert len(errors) == 0, f"Expected 0 errors, got {errors}"
        assert has_tac
        assert has_asm

    def test_arrays(self):
        source = load_sample('valid_arrays.src')
        errors, has_tac, has_asm = compile_full(source)
        assert len(errors) == 0, f"Expected 0 errors, got {errors}"
        assert has_tac
        assert has_asm


# ═══════════════════════════════════════════════════════════
# TEST: ERROR SAMPLE CATCHES ERRORS
# ═══════════════════════════════════════════════════════════

class TestErrorSample:
    """The err_semantic.src sample should produce errors and NO code gen."""

    def test_errors_src_has_errors(self):
        source = load_sample('err_semantic.src')
        errors, has_tac, has_asm = compile_full(source)
        assert len(errors) > 0, "err_semantic.src should produce errors"

    def test_errors_src_no_tac(self):
        source = load_sample('err_semantic.src')
        errors, has_tac, has_asm = compile_full(source)
        assert not has_tac, "err_semantic.src should NOT produce TAC"

    def test_errors_src_no_asm(self):
        source = load_sample('err_semantic.src')
        errors, has_tac, has_asm = compile_full(source)
        assert not has_asm, "err_semantic.src should NOT produce assembly"


# ═══════════════════════════════════════════════════════════
# TEST: LEXER
# ═══════════════════════════════════════════════════════════

class TestLexer:
    """Lexer tokenization tests."""

    def test_keywords(self):
        source = "program begin end var if then else while do"
        lexer = Lexer(source)
        tokens = lexer.tokenize()
        keywords = [t for t in tokens if t.type == TokenType.RESERVED_WORD]
        assert len(keywords) == 9

    def test_compound_symbols(self):
        source = ":= <= >= <>"
        lexer = Lexer(source)
        tokens = lexer.tokenize()
        compounds = [t for t in tokens if t.type == TokenType.COMPOUND_SYMBOL]
        assert len(compounds) == 4
        assert compounds[0].value == ':='
        assert compounds[1].value == '<='
        assert compounds[2].value == '>='
        assert compounds[3].value == '<>'

    def test_string_literal(self):
        source = "'Hello, World!'"
        lexer = Lexer(source)
        tokens = lexer.tokenize()
        strings = [t for t in tokens if t.type == TokenType.STRING]
        assert len(strings) == 1
        assert strings[0].value == 'Hello, World!'

    def test_unterminated_string(self):
        source = "'missing close"
        lexer = Lexer(source)
        tokens = lexer.tokenize()
        assert len(lexer.get_errors()) > 0

    def test_integer_literal(self):
        source = "42 0 1234"
        lexer = Lexer(source)
        tokens = lexer.tokenize()
        ints = [t for t in tokens if t.type == TokenType.INTEGER]
        assert len(ints) == 3

    def test_invalid_token(self):
        source = "123abc"
        lexer = Lexer(source)
        tokens = lexer.tokenize()
        assert len(lexer.get_errors()) > 0

    def test_comment_skipped(self):
        source = "! this is a comment\nprogram"
        lexer = Lexer(source)
        tokens = lexer.tokenize()
        non_eof = [t for t in tokens if t.type != TokenType.EOF]
        assert len(non_eof) == 1
        assert non_eof[0].value == 'program'

    def test_case_insensitive_keywords(self):
        source = "PROGRAM BEGIN END"
        lexer = Lexer(source)
        tokens = lexer.tokenize()
        keywords = [t for t in tokens if t.type == TokenType.RESERVED_WORD]
        assert len(keywords) == 3
        assert keywords[0].value == 'program'


# ═══════════════════════════════════════════════════════════
# TEST: PARSER SYNTAX ERRORS
# ═══════════════════════════════════════════════════════════

class TestParserSyntaxErrors:
    """Parser should catch syntax errors."""

    def test_missing_program_keyword(self):
        source = "hello; begin end."
        errors, _, _ = compile_full(source)
        assert any("Expected 'program'" in e['message'] for e in errors)

    def test_missing_semicolon_after_program(self):
        source = "program test begin end."
        errors, _, _ = compile_full(source)
        assert any("Expected ';'" in e['message'] for e in errors)

    def test_missing_end(self):
        source = "program test; begin write(1) ."
        errors, _, _ = compile_full(source)
        assert any("Expected 'end'" in e['message'] for e in errors)

    def test_missing_dot(self):
        source = "program test; begin write(1) end"
        errors, _, _ = compile_full(source)
        assert any("Expected '.'" in e['message'] for e in errors)

    def test_missing_semicolon_between_statements(self):
        source = """program test;
var x : integer;
begin
  x := 5
  write(x)
end.
"""
        errors, _, _ = compile_full(source)
        assert any("Missing ';'" in e['message'] for e in errors)

    def test_missing_then(self):
        source = """program test;
var x : integer;
begin
  if x > 5
    write(x)
end.
"""
        errors, _, _ = compile_full(source)
        assert any("Expected 'then'" in e['message'] for e in errors)

    def test_incomplete_expression(self):
        source = """program test;
var x : integer;
begin
  x := 10 +;
  write(x)
end.
"""
        errors, _, _ = compile_full(source)
        assert len(errors) > 0


# ═══════════════════════════════════════════════════════════
# TEST: SEMANTIC ANALYSIS
# ═══════════════════════════════════════════════════════════

class TestSemanticAnalysis:
    """Semantic analyzer should catch semantic errors."""

    def test_undeclared_variable(self):
        source = """program test;
begin
  y := 5
end.
"""
        errors, _, _ = compile_full(source)
        assert any("Undeclared variable 'y'" in e['message'] for e in errors)

    def test_duplicate_declaration(self):
        source = """program test;
var x : integer;
var x : integer;
begin
  x := 1
end.
"""
        errors, _, _ = compile_full(source)
        assert any("Duplicate" in e['message'] for e in errors)

    def test_wrong_arg_count(self):
        source = """program test;
var n : integer;
function fact(x : integer) : integer;
begin
  fact := x
end;
begin
  n := fact(1, 2)
end.
"""
        errors, _, _ = compile_full(source)
        assert any("Wrong number of arguments" in e['message'] for e in errors)

    def test_calling_variable_as_function(self):
        source = """program test;
var x : integer;
begin
  x(5)
end.
"""
        errors, _, _ = compile_full(source)
        assert any("not a function or procedure" in e['message'] for e in errors)

    def test_type_mismatch_string_to_integer(self):
        source = """program test;
var x : integer;
begin
  x := 'hello'
end.
"""
        errors, _, _ = compile_full(source)
        assert any("Type mismatch" in e['message'] for e in errors)

    def test_invalid_array_access(self):
        source = """program test;
var x : integer;
begin
  x[0] := 5
end.
"""
        errors, _, _ = compile_full(source)
        assert any("not an array" in e['message'] for e in errors)

    def test_array_used_without_index(self):
        source = """program test;
var arr : array[10] of integer;
begin
  write(arr)
end.
"""
        errors, _, _ = compile_full(source)
        assert any("without index" in e['message'] for e in errors)

    def test_duplicate_parameter(self):
        source = """program test;
function f(x : integer; x : integer) : integer;
begin
  f := x
end;
begin
  write(f(1, 2))
end.
"""
        errors, _, _ = compile_full(source)
        assert any("Duplicate" in e['message'] for e in errors)

    def test_array_parameter_is_indexable(self):
        # An array parameter must be usable with an index inside the body.
        source = """program p;
procedure q(a : array[5] of integer);
begin
  a[0] := 1
end;
begin
end.
"""
        errors, _, _ = compile_full(source)
        assert len(errors) == 0, f"Expected 0 errors, got {errors}"

    def test_scalar_parameter_not_indexable(self):
        source = """program p;
procedure q(a : integer);
begin
  a[0] := 1
end;
begin
end.
"""
        errors, _, _ = compile_full(source)
        assert any("not an array" in e['message'] for e in errors)

    def test_duplicate_declaration_location(self):
        # The duplicate must be reported on its own line, not the following ';'.
        source = """program p;
var x : integer;
var x : integer;
begin
  x := 1
end.
"""
        errors, _, _ = compile_full(source)
        dups = [e for e in errors if "Duplicate declaration of 'x'" in e['message']]
        assert dups, "duplicate not detected"
        assert dups[0]['line'] == 3, f"expected line 3, got {dups[0]['line']}"

    def test_undeclared_in_read(self):
        source = """program test;
begin
  read(z)
end.
"""
        errors, _, _ = compile_full(source)
        assert any("Undeclared" in e['message'] for e in errors)


# ═══════════════════════════════════════════════════════════
# TEST: PIPELINE GATING
# ═══════════════════════════════════════════════════════════

class TestPipelineGating:
    """Code generation should NOT occur when errors exist."""

    def test_no_tac_with_parse_errors(self):
        source = """program test;
begin
  x := 10 +
end.
"""
        errors, has_tac, has_asm = compile_full(source)
        assert len(errors) > 0
        assert not has_tac, "TAC should NOT be generated when errors exist"
        assert not has_asm, "Assembly should NOT be generated when errors exist"

    def test_no_asm_with_semantic_errors(self):
        source = """program test;
begin
  y := 5
end.
"""
        errors, has_tac, has_asm = compile_full(source)
        assert len(errors) > 0
        assert not has_tac
        assert not has_asm

    def test_valid_produces_all_phases(self):
        source = """program test;
var x : integer;
begin
  x := 42;
  write(x)
end.
"""
        errors, has_tac, has_asm = compile_full(source)
        assert len(errors) == 0
        assert has_tac
        assert has_asm


# ═══════════════════════════════════════════════════════════
# TEST: ERROR RECOVERY
# ═══════════════════════════════════════════════════════════

class TestErrorRecovery:
    """Parser should recover from errors and continue collecting more."""

    def test_multiple_errors_collected(self):
        source = """program test;
var x : integer;
begin
  x := 10 +;
  y := 5;
  write(x)
  if x > 5
    write('big')
end.
"""
        errors, _, _ = compile_full(source)
        # Should find multiple errors, not just the first one
        assert len(errors) >= 2, f"Expected at least 2 errors, got {len(errors)}: {errors}"


# ═══════════════════════════════════════════════════════════
# TEST: LISTING FILE
# ═══════════════════════════════════════════════════════════

class TestListingFile:
    """Listing file should include errors and source lines."""

    def test_listing_with_errors(self):
        source = """program test;
begin
  y := 5
end.
"""
        errors, _, _ = compile_full(source)
        listing_gen = ListingGenerator(source, errors)
        listing = listing_gen.generate()
        assert "ERROR" in listing
        assert listing_gen.get_error_count() > 0

    def test_listing_no_errors(self):
        source = """program test;
var x : integer;
begin
  x := 42
end.
"""
        errors, _, _ = compile_full(source)
        listing_gen = ListingGenerator(source, errors)
        listing = listing_gen.generate()
        assert "no errors" in listing.lower() or "successful" in listing.lower()
        assert listing_gen.get_error_count() == 0


# ═══════════════════════════════════════════════════════════
# TEST: FEATURE - READ WITH ARRAY ACCESS
# ═══════════════════════════════════════════════════════════

class TestReadArrayAccess:
    """read(arr[i]) should work correctly."""

    def test_read_array_element(self):
        source = """program test;
var arr : array[10] of integer;
var i : integer;
begin
  i := 0;
  read(arr[i])
end.
"""
        errors, has_tac, has_asm = compile_full(source)
        assert len(errors) == 0, f"Expected 0 errors, got {errors}"
        assert has_tac
        assert has_asm

    def test_read_multiple_vars(self):
        source = """program test;
var x, y : integer;
begin
  read(x, y)
end.
"""
        errors, has_tac, has_asm = compile_full(source)
        assert len(errors) == 0, f"Expected 0 errors, got {errors}"


# ═══════════════════════════════════════════════════════════
# TEST: DIV / MOD OPERATORS
# ═══════════════════════════════════════════════════════════

class TestDivMod:
    """'div' and 'mod' are reserved operators and must compile end-to-end."""

    def test_div_compiles(self):
        source = """program p;
var a, b, c : integer;
begin
  read(a); read(b);
  c := a div b;
  write(c)
end.
"""
        errors, has_tac, has_asm = compile_full(source)
        assert len(errors) == 0, f"Expected 0 errors, got {errors}"
        assert has_tac and has_asm

    def test_mod_compiles(self):
        source = """program p;
var a, b, c : integer;
begin
  read(a); read(b);
  c := a mod b;
  write(c)
end.
"""
        errors, has_tac, has_asm = compile_full(source)
        assert len(errors) == 0, f"Expected 0 errors, got {errors}"
        assert has_tac and has_asm

    def test_div_mod_constant_fold(self):
        from compiler.optimizer import TACOptimizer
        opt = TACOptimizer()
        # truncate-toward-zero, matching x86 IDIV
        assert opt._trunc_div(17, 5) == 3
        assert opt._trunc_mod(17, 5) == 2
        assert opt._trunc_div(-7, 2) == -3   # not -4 (Python floor)
        assert opt._trunc_mod(-7, 2) == -1   # sign follows dividend


# ═══════════════════════════════════════════════════════════
# TEST: TEMP NAMES DO NOT COLLIDE WITH USER IDENTIFIERS
# ═══════════════════════════════════════════════════════════

class TestTempCollision:
    """A user variable named like a temporary must not be clobbered."""

    def test_user_var_named_t1(self):
        source = """program p;
var t1, x : integer;
begin
  t1 := 5;
  x := t1 + 3;
  write(t1)
end.
"""
        errors, has_tac, has_asm = compile_full(source)
        assert len(errors) == 0, f"Expected 0 errors, got {errors}"

        # The ICG must not emit a temporary literally named 't1'.
        icg = IntermediateCodeGenerator()
        lexer = Lexer(source)
        parser = Parser(lexer.tokenize())
        ast = parser.parse()
        tac = icg.generate(ast)
        names = set()
        for ins in tac:
            for v in (ins.arg1, ins.arg2, ins.result):
                if v is not None:
                    names.add(str(v))
        assert any(n.startswith('_t') for n in names), "temps should be '_t'-prefixed"


if __name__ == '__main__':
    pytest.main([__file__, '-v'])

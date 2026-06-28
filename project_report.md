# COMPILR — Compiler Pipeline IDE

## Project Report

---

## 1. Abstract

COMPILR is a complete, web-based compiler pipeline for a Pascal-like source language, built as an educational tool to demonstrate the full compilation process from source code to target assembly. The system implements all seven classical phases of a compiler — Lexical Analysis, Syntax Analysis, Semantic Analysis, Intermediate Code Generation, Optimization, Code Generation, and Listing/Error Reporting — within a modern, interactive IDE accessible through a web browser. The frontend employs a terminal-inspired green-on-black aesthetic, with a clickable pipeline progress bar that visually guides the user through each compiler phase. The backend is written in Python using Flask, with each compiler phase implemented as a modular, independently testable component. The project is validated against 40 automated tests covering valid programs, error detection across all phases, pipeline gating, and error recovery. COMPILR demonstrates that even a pedagogical compiler can incorporate professional-grade engineering practices such as panic-mode error recovery, scope-aware semantic analysis, and multi-pass TAC optimization.

---

## 2. Introduction

Compilers are among the most fundamental pieces of software in computer science. They translate high-level source code into low-level machine or assembly instructions through a carefully orchestrated series of transformations. Understanding these transformations is a core objective of any Compiler Design course.

This project, **COMPILR**, was developed to provide a hands-on demonstration of the complete compiler pipeline. Unlike traditional command-line compilers that produce a single output, COMPILR exposes every intermediate result — token streams, abstract syntax trees, symbol tables, semantic validation reports, three-address code (TAC), optimized TAC, and final x86 assembly — through an interactive web interface.

### Objectives

- Implement a **complete 7-phase compiler pipeline** for a Pascal-like language.
- Build an **interactive web IDE** that visualizes the output of each compiler phase.
- Ensure **strict error handling**: invalid programs must be rejected with meaningful error messages, and no target code should be generated when errors exist.
- Implement **semantic analysis** including undeclared variable detection, type checking, duplicate declaration handling, and argument validation.
- Implement **optimization passes** on intermediate code (constant folding, dead code elimination, redundant assignment removal).
- Validate correctness through an **automated test suite**.

### Technology Stack

| Component | Technology |
|-----------|-----------|
| Backend / Compiler | Python 3 |
| Web Framework | Flask |
| Frontend | HTML, CSS, JavaScript (vanilla) |
| Testing | pytest (40 test cases) |
| Architecture | Modular — each phase is a separate Python module |

---

## 3. Description of the Implemented Compiler

### 3.1 Architecture Overview

The compiler is organized as a strict pipeline. Each phase receives input from the previous phase, performs its transformation, and passes results to the next phase. If any phase detects errors, subsequent code-generating phases are **gated** — they do not execute, preventing invalid code from being generated.

```
      Source Code
           │
           ▼
┌──────────────────────┐
│  Phase 1: Lexer      │  → Token Stream
│  (lexer.py)          │
└──────────┬───────────┘
           ▼
┌──────────────────────┐
│  Phase 2: Parser     │  → Abstract Syntax Tree (AST)
│  (parser.py)         │
└──────────┬───────────┘
           ▼
┌──────────────────────┐
│  Phase 3: Semantic   │  → Validated AST + Symbol Table
│  (semantic.py)       │
└──────────┬───────────┘
           ▼
┌──────────────────────┐
│  Phase 4: ICG        │  → Three-Address Code (TAC)
│  (icg.py)            │
└──────────┬───────────┘
           ▼
┌──────────────────────┐
│  Phase 5: Optimizer  │  → Optimized TAC
│  (optimizer.py)      │
└──────────┬───────────┘
           ▼
┌──────────────────────┐
│  Phase 6: CodeGen    │  → x86 Assembly (NASM)
│  (codegen.py)        │
└──────────┬───────────┘
           ▼
┌──────────────────────┐
│  Phase 7: Listing    │  → Source Listing + Error Report
│  (listing.py)        │
└──────────────────────┘
```

### 3.2 Phase 1 — Lexical Analysis (`lexer.py`)

The lexer (scanner) converts raw source text into a sequence of tokens. It handles:

- **Reserved words**: `program`, `var`, `begin`, `end`, `if`, `then`, `else`, `while`, `do`, `function`, `procedure`, `integer`, `real`, `array`, `of`, `read`, `write`, `not`, `or`, `and`, `div`, `mod`
- **Identifiers**: Case-insensitive names starting with a letter
- **Integer literals**: Sequences of digits
- **String literals**: Single-quoted strings (e.g., `'Hello, World!'`)
- **Delimiters**: `;`, `,`, `.`, `:`, `(`, `)`, `[`, `]`
- **Compound symbols**: `:=`, `<=`, `>=`, `<>`
- **Operators**: `+`, `-`, `*`, `/`, `<`, `>`, `=`
- **Comments**: Lines beginning with `!` are ignored
- **Error detection**: Unterminated strings, invalid characters

Each token records its type, value, line number, and column number for precise error reporting.

### 3.3 Phase 2 — Syntax Analysis (`parser.py`)

The parser is a **recursive descent parser** that enforces the Pascal-like grammar and constructs an **Abstract Syntax Tree (AST)**. Key features:

- **Grammar productions** for: programs, declarations, subprograms (functions and procedures), compound statements, assignments, if-then-else, while-do, read, write, expressions, and terms
- **Panic-mode error recovery**: When a syntax error is encountered, the parser skips tokens until it finds a synchronization point (`;`, `end`, `begin`, `.`), allowing it to continue parsing and collect multiple errors in a single pass
- **Missing semicolon detection**: Reports "Missing ';' before ..." when statement boundaries are violated
- **AST node types**: `ProgramNode`, `VarDeclNode`, `SubprogramNode`, `CompoundStatementNode`, `AssignNode`, `IfNode`, `WhileNode`, `ReadNode`, `WriteNode`, `CallNode`, `BinOpNode`, `UnaryOpNode`, `NumberNode`, `StringNode`, `IdentifierNode`, `ArrayAccessNode`, `NoOpNode`

### 3.4 Phase 3 — Semantic Analysis (`semantic.py`)

The semantic analyzer performs a post-parse walk of the AST to validate meaning beyond syntax. It maintains its own **scope stack** for tracking declarations. Checks include:

| Check | Description |
|-------|-------------|
| Undeclared variables | Using a variable that was never declared |
| Duplicate declarations | Declaring the same name twice in one scope |
| Duplicate parameters | Two function parameters with the same name |
| Type mismatch | Assigning a string to an integer variable |
| Invalid array access | Indexing a non-array variable (e.g., `x[5]` where `x` is integer) |
| Array without index | Using an array name without an index (e.g., `write(arr)`) |
| Invalid calls | Calling a variable as a function (e.g., `x(5)`) |
| Wrong argument count | Passing the wrong number of arguments to a function |

### 3.5 Phase 4 — Intermediate Code Generation (`icg.py`)

The ICG walks the validated AST and produces **Three-Address Code (TAC)** — a linear, platform-independent intermediate representation. Features:

- Temporary variables (`t1`, `t2`, ...) for sub-expression results
- Labels (`L1`, `L2`, ...) for control flow
- Instructions: `assign`, arithmetic (`+`, `-`, `*`, `/`), comparisons (`<`, `>`, `<=`, `>=`, `=`, `<>`), `goto`, `ifFalse`, `param`, `call`, `return`, `read`, `write`, procedure/function boundaries
- Separate handling of array access (index computation)

### 3.6 Phase 5 — Optimization (`optimizer.py`)

The optimizer performs **three passes** on the TAC:

1. **Constant Folding** — Evaluates constant arithmetic at compile time (e.g., `t1 = 3 + 5` → `t1 = 8`). Includes constant propagation to cascade folds.
2. **Redundant Assignment Removal** — Eliminates self-assignments (`x = x`) and overwrites where a variable is assigned and then immediately reassigned without being read.
3. **Dead Code Elimination** — Removes assignments to temporary variables (`t1`, `t2`, ...) that are never referenced by any subsequent instruction.

Each optimization is logged, and statistics are reported (folds applied, dead code removed, instructions eliminated).

### 3.7 Phase 6 — Code Generation (`codegen.py`)

The code generator translates optimized TAC into **32-bit x86 assembly** (NASM syntax). Features:

- `.data` section for string constants
- `.text` section with `_start` entry point
- Function/procedure prologue and epilogue (`PUSH EBP`, `MOV EBP, ESP`, `POP EBP`, `RET`)
- Arithmetic using `EAX`/`EBX` registers
- Comparison with conditional jumps (`JE`, `JNE`, `JL`, `JG`, `JLE`, `JGE`)
- Linux `INT 0x80` system calls for I/O
- Stack-based parameter passing for function calls

### 3.8 Phase 7 — Listing & Error Report (`listing.py`)

The listing generator produces a numbered source listing with error messages interleaved at the relevant line positions. It reports:

- Each source line with its line number
- `*** ERROR` markers on lines where errors were detected
- A summary line indicating success or the total error count

### 3.9 Symbol Table (`symbol_table.py`)

A scope-aware symbol table supporting:

- **Nested scopes**: Global scope + one scope per function/procedure
- **Symbol kinds**: `program`, `variable`, `parameter`, `function`, `procedure`
- **Attributes**: Data type, return type, array properties, scope level
- **Duplicate detection**: `define()` returns `(symbol, is_duplicate)` tuple
- **Hierarchical lookup**: Searches current scope, then parent scopes

### 3.10 Web IDE (`app.py`, `templates/index.html`)

The web interface features:

- **Code editor** with line numbers, tab support, and keyboard shortcuts (Ctrl+Enter to compile)
- **Pipeline progress bar** showing all 7 phases with ✓ / ✗ / — status indicators
- **Phase-specific output panels** with proper compiler terminology
- **Token table** with color-coded token types
- **Syntax-highlighted output** for TAC, assembly, and optimization logs
- **Error console** with expandable diagnostic panel
- **Sample programs** dropdown (5 valid + 5 error samples)

### 3.11 Pipeline Gating

A critical design decision: if **any error** is detected in Phases 1–3, Phases 4–6 are **completely skipped**. This prevents:

- Generating invalid intermediate code from a malformed AST
- Producing meaningless assembly from incorrect TAC
- Giving the user a false impression that their program compiled successfully

The pipeline bar visually reflects this by showing skipped phases with a `—` indicator.

---

## 4. Results — Snapshots of Compiler Operation

### 4.1 Successful Compilation

The following snapshots demonstrate the compiler processing a **valid program** through all 7 phases successfully.

**Input Program**: *(Factorial)*

![Source code editor with the factorial program loaded](Figures/figure1.png)

**Phase 1 — Lexical Analysis (Token Stream)**:

![Token table showing RESERVED_WORD, IDENTIFIER, INTEGER, and DELIMITER tokens](Figures/figure2.png)

**Phase 2 — Syntax Analysis (AST)**:

![Abstract Syntax Tree output for the program](Figures/figure3.png)

**Phase 3 — Semantic Analysis (Symbol Table + Validation)**:

![Symbol table and green checkmarks for all semantic checks](Figures/figure4.png)

**Phase 4 — Intermediate Code Generation (TAC)**:

![Three-Address Code with highlighted keywords and temporaries](Figures/figure5.png)

**Phase 5 — Optimization (Stats + Optimized TAC)**:

![Optimization statistics cards and optimized TAC](Figures/figure6.png)

**Phase 6 — Code Generation (x86 Assembly)**:

![Generated assembly with syntax-highlighted instructions and registers](Figures/figure7.png)

**Phase 7 — Source Listing**:

![Numbered source listing showing compilation successful with no errors](Figures/figure8.png)

---

### 4.2 Error Detection

The following snapshots demonstrate the compiler correctly **rejecting invalid programs** and reporting meaningful errors at each phase.

#### 4.2.1 Lexical Errors

**Input**: Program with unterminated string and invalid character (`@`)

![Lexical error sample showing unterminated string and unexpected character errors](Figures/figure9.png)

#### 4.2.2 Syntax Errors

**Input**: Program with missing semicolons, missing `then`, missing `end`

![Parser errors showing missing semicolon, expected then, and expected end](Figures/figure10.png)

#### 4.2.3 Semantic Errors

**Input**: Program with undeclared variable, type mismatch, wrong arg count

![Semantic errors in Phase 3 — undeclared variable, type mismatch, and wrong number of arguments](Figures/figure11.png)

#### 4.2.4 Declaration Errors

**Input**: Program with duplicate variable and duplicate parameter

![Duplicate declaration and duplicate parameter errors](Figures/figure12.png)

#### 4.2.5 Type & Array Errors

**Input**: Program indexing a non-array and calling a variable as a function

![Type and array errors — not an array, and not a function or procedure](Figures/figure13.png)

#### 4.2.6 Pipeline Gating in Action

![Pipeline bar showing checks for Lexical and Syntax, a cross for Semantic, and dashes for ICG, Optimization, and Code Generation — demonstrating that no code was generated](Figures/figure14.png)

---

## 5. Discussion

### 5.1 Novelties

1. **Interactive Visualization**: Unlike traditional compilers that produce a single output, COMPILR exposes every intermediate result through a browser-based IDE with a clickable pipeline progress bar. This makes the compilation process tangible and easy to understand for students and professors.

2. **7-Phase Pipeline**: The project implements all classical compiler phases including optimization, which is often omitted in academic projects. The optimization phase includes three distinct passes (constant folding, dead code elimination, redundant assignment removal) with detailed logging.

3. **Strict Pipeline Gating**: The compiler enforces a zero-error policy before code generation phases. This was a deliberate architectural decision — many student compilers allow partial code generation even with errors, leading to confusing or incorrect output.

4. **Panic-Mode Error Recovery**: The parser does not stop at the first syntax error. Instead, it synchronizes to safe points (`;`, `end`, `begin`, `.`) and continues parsing, reporting multiple errors in a single compilation pass. This is the same approach used in production compilers like GCC and Clang.

5. **Comprehensive Semantic Analysis**: A dedicated semantic analysis module (separate from the parser) performs 8 categories of validation including type checking, scope analysis, duplicate detection, and argument count verification.

6. **Terminal-Style Aesthetic**: The UI features a hacker-terminal green-on-black theme with scanline overlay, syntax highlighting for TAC and assembly output, and animated elements — making the tool visually engaging for demonstrations.

7. **Automated Test Suite**: 40 test cases validate the compiler across all phases, ensuring correctness is maintained as changes are made. Tests cover valid programs, error detection, pipeline gating, and edge cases.

### 5.2 Limitations

1. **Target Code Not Executable**: The generated x86 assembly targets a 32-bit Linux environment with `INT 0x80` system calls. It is not directly executable on macOS or Windows without an appropriate environment (e.g., a Linux VM with NASM assembler).

2. **Limited Type System**: The language supports only `integer` and `array of integer` types. There is no support for `real` (floating point), `boolean`, records/structs, or user-defined types.

3. **No Register Allocation**: The code generator uses a simple approach with hardcoded registers (`EAX`, `EBX`). A production compiler would use graph-coloring or linear-scan register allocation for better performance.

4. **Basic Optimization**: While three optimization passes are implemented, more advanced techniques such as loop-invariant code motion, common sub-expression elimination, and strength reduction are not included.

5. **Single-File Programs**: The compiler does not support multi-file compilation, modules, or separate compilation units.

6. **No Runtime**: There is no runtime library or garbage collector. I/O is handled through direct system calls in the generated assembly.

7. **Flat Scope Model**: While nested scopes exist for functions/procedures, the semantic analyzer uses a simplified scope stack rather than a full hierarchical scope tree. This means nested function definitions (functions inside functions) may not be perfectly handled.

---

## 6. Conclusion

COMPILR successfully implements a complete, 7-phase compiler pipeline for a Pascal-like language within an interactive web-based IDE. The project demonstrates that all classical stages of compilation — from lexical scanning to optimized target code generation — can be implemented in a modular, testable, and visually engaging manner.

The compiler correctly handles:
- **5 valid sample programs** (Hello World, Factorial, Fibonacci, GCD, Arrays) — all compile through all 7 phases with zero errors and produce valid x86 assembly.
- **5 error sample programs** — each targeting a different phase (lexical, syntax, semantic, declaration, type errors) — are correctly rejected with meaningful error messages and **no erroneous code generation**.

The automated test suite of **40 test cases** validates correctness across all phases, and the strict pipeline gating ensures that the compiler never produces output from invalid input.

The project demonstrates that a pedagogical compiler can incorporate professional-grade practices (error recovery, semantic validation, optimization logging) while remaining accessible through a visually compelling web interface that clearly maps to the theoretical concepts taught in a Compiler Design course.

---

*Report generated for the COMPILR project — Compiler Design Assignment*

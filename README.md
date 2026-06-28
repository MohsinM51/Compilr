<div align="center">

<img src="static/logo.png" alt="COMPILR logo" width="110" />

# COMPILR

**A complete 7-phase compiler pipeline for a Pascal-like language — in your browser.**

From source code to x86 assembly, with every intermediate result visualized in a terminal-styled web IDE.

![Python](https://img.shields.io/badge/Python-3-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-3.0-000000?logo=flask&logoColor=white)
![Tests](https://img.shields.io/badge/tests-40%20passing-00ff41)
![License](https://img.shields.io/badge/license-MIT-blue)

</div>

---

## Overview

COMPILR compiles a Pascal-like source language through all seven classical phases and exposes the output of **each** phase — tokens, AST, symbol table, three-address code, optimized TAC, and final x86 assembly — through an interactive IDE. If any phase fails, the code-generating phases are gated off so invalid programs never produce output.

<div align="center">

![COMPILR IDE with the factorial program loaded](Figures/figure1.png)

</div>

## Features

- **All 7 phases** — Lexical → Syntax → Semantic → ICG → Optimization → Code Generation → Listing
- **Live pipeline bar** — click any phase to inspect its output; ✓ / ✗ / — status per phase
- **Real optimization** — constant folding, dead-code elimination, redundant-assignment removal (with logs)
- **Strict gating** — a single error in phases 1–3 blocks all code generation
- **Panic-mode recovery** — the parser reports many syntax errors in one pass
- **40 automated tests** covering valid programs, every error class, and gating

## Quick start

```bash
pip install -r requirements.txt
python app.py
# open http://localhost:5000   (set PORT=xxxx to use another port)
```

Pick a program from the **Samples** menu (5 valid + 5 error cases) and hit **▶ Compile** (or `Ctrl+Enter`).

## The pipeline

| # | Phase | Module | Output |
|---|-------|--------|--------|
| 1 | Lexical Analysis | `lexer.py` | Token stream |
| 2 | Syntax Analysis | `parser.py` | Abstract Syntax Tree |
| 3 | Semantic Analysis | `semantic.py` | Validated AST + symbol table |
| 4 | Intermediate Code Gen | `icg.py` | Three-Address Code |
| 5 | Optimization | `optimizer.py` | Optimized TAC |
| 6 | Code Generation | `codegen.py` | 32-bit x86 (NASM) |
| 7 | Listing | `listing.py` | Numbered source + error report |

## Screenshots

**Tokens → AST → Semantic checks**

| Lexical | Syntax | Semantic |
|---|---|---|
| ![Token stream](Figures/figure2.png) | ![AST](Figures/figure3.png) | ![Symbol table](Figures/figure4.png) |

**Intermediate code → Optimization → x86 assembly**

| TAC | Optimization | Code Generation |
|---|---|---|
| ![TAC](Figures/figure5.png) | ![Optimization](Figures/figure6.png) | ![Assembly](Figures/figure7.png) |

**Error handling & pipeline gating**

A semantic error stops the pipeline — note Lexical ✓, Syntax ✓, Semantic ✗, and the downstream phases skipped (—):

![Pipeline gating on a semantic error](Figures/figure14.png)

<details>
<summary>More error examples</summary>

| Lexical errors | Syntax errors |
|---|---|
| ![Lexical errors](Figures/figure9.png) | ![Syntax errors](Figures/figure10.png) |

| Semantic errors | Declaration errors | Type & array errors |
|---|---|---|
| ![Semantic errors](Figures/figure11.png) | ![Declaration errors](Figures/figure12.png) | ![Type errors](Figures/figure13.png) |

</details>

## Testing

```bash
pytest -q
```

40 tests validate correct programs, error detection in every phase, pipeline gating, and error recovery.

## Project structure

```
app.py              Flask server + /compile endpoint
compiler/           One module per phase (lexer, parser, semantic, icg, optimizer, codegen, listing)
templates/          index.html — the web IDE
samples/            10 sample programs (5 valid, 5 error)
tests/              pytest suite
Figures/            Screenshots used in the report & this README
```

A full write-up is available in [`project_report.md`](project_report.md).

---

<div align="center">
<sub>Built for a Compiler Design course — demonstrating the full source-to-assembly pipeline.</sub>
</div>

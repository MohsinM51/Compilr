"""
Compiler Web IDE — Flask Application
======================================
Serves the web-based IDE and provides the /compile API endpoint.
Implements 7-phase compiler pipeline:
  1. Lexical Analysis
  2. Syntax Analysis (Parsing)
  3. Semantic Analysis
  4. Intermediate Code Generation
  5. Optimization
  6. Final Code Generation
  7. Listing / Error Report
"""

import os
import json
from flask import Flask, render_template, request, jsonify

from compiler.lexer import Lexer
from compiler.parser import Parser
from compiler.semantic import SemanticAnalyzer
from compiler.icg import IntermediateCodeGenerator
from compiler.optimizer import TACOptimizer
from compiler.codegen import CodeGenerator
from compiler.listing import ListingGenerator

app = Flask(__name__)

# Load sample programs
SAMPLES_DIR = os.path.join(os.path.dirname(__file__), 'samples')


def load_samples():
    """Load all sample programs from the samples directory."""
    samples = {}
    if os.path.exists(SAMPLES_DIR):
        for filename in sorted(os.listdir(SAMPLES_DIR)):
            if filename.endswith('.src'):
                filepath = os.path.join(SAMPLES_DIR, filename)
                with open(filepath, 'r') as f:
                    name = filename.replace('.src', '').replace('_', ' ').title()
                    samples[name] = f.read()
    return samples


@app.route('/')
def index():
    """Serve the web IDE."""
    samples = load_samples()
    return render_template('index.html', samples=json.dumps(samples))


@app.route('/compile', methods=['POST'])
def compile_code():
    """
    Compile source code through all 7 phases.
    Returns JSON with results from each phase.
    """
    data = request.get_json()
    source = data.get('source', '')

    if not source.strip():
        return jsonify({
            'success': False,
            'error': 'No source code provided',
            'phase_status': {},
            'tokens': [], 'ast': None, 'tac': '', 'assembly': '',
            'listing': '', 'errors': [],
            'symbol_table': '', 'semantic_info': '',
            'optimized_tac': '', 'optimization_log': ''
        })

    all_errors = []
    phase_status = {
        'lexical': 'pending',
        'syntax': 'pending',
        'semantic': 'pending',
        'icg': 'pending',
        'optimization': 'pending',
        'codegen': 'pending',
        'listing': 'pending'
    }
    result = {
        'success': True,
        'tokens': [],
        'token_summary': '',
        'ast': None,
        'ast_display': '',
        'tac': '',
        'optimized_tac': '',
        'optimization_log': '',
        'optimization_stats': {},
        'assembly': '',
        'listing': '',
        'errors': [],
        'symbol_table': '',
        'semantic_info': '',
        'phase_status': phase_status
    }

    # ─── Phase 1: Lexical Analysis ───
    try:
        lexer = Lexer(source)
        tokens = lexer.tokenize()
        lexer_errors = lexer.get_errors()
        all_errors.extend(lexer_errors)

        result['tokens'] = [t.to_dict() for t in tokens]
        result['token_summary'] = lexer.get_token_summary()
        phase_status['lexical'] = 'error' if lexer_errors else 'success'
    except Exception as e:
        all_errors.append({'line': 0, 'column': 0, 'message': f'Lexer error: {str(e)}'})
        result['success'] = False
        phase_status['lexical'] = 'error'

    # ─── Phase 2: Syntax Analysis (Parsing) ───
    ast = None
    if result['success']:
        try:
            parser = Parser(tokens)
            ast = parser.parse()
            parse_errors = parser.errors
            all_errors.extend(parse_errors)

            if ast:
                result['ast'] = ast.to_dict()
                result['ast_display'] = parser.get_ast_display(ast)
            result['symbol_table'] = parser.symbol_table.get_symbol_table_display()
            phase_status['syntax'] = 'error' if parse_errors else 'success'
        except Exception as e:
            all_errors.append({'line': 0, 'column': 0, 'message': f'Parser error: {str(e)}'})
            phase_status['syntax'] = 'error'

    # ─── Phase 3: Semantic Analysis ───
    semantic_info_lines = []
    if ast and len(all_errors) == 0:
        try:
            analyzer = SemanticAnalyzer(parser.symbol_table)
            semantic_errors = analyzer.analyze(ast)
            all_errors.extend(semantic_errors)

            if semantic_errors:
                semantic_info_lines.append("Semantic Errors Found:")
                for err in semantic_errors:
                    semantic_info_lines.append(f"  Line {err['line']}: {err['message']}")
                phase_status['semantic'] = 'error'
            else:
                semantic_info_lines.append("✓ All variables declared before use")
                semantic_info_lines.append("✓ No duplicate declarations")
                semantic_info_lines.append("✓ Function/procedure call arguments valid")
                semantic_info_lines.append("✓ Type compatibility verified")
                semantic_info_lines.append("✓ Array access validated")
                phase_status['semantic'] = 'success'

            result['semantic_info'] = '\n'.join(semantic_info_lines)
        except Exception as e:
            all_errors.append({'line': 0, 'column': 0, 'message': f'Semantic error: {str(e)}'})
            phase_status['semantic'] = 'error'
    elif all_errors:
        phase_status['semantic'] = 'skipped'
        result['semantic_info'] = 'Skipped — previous phase had errors.'

    # ─── Phase 4: Intermediate Code Generation ───
    tac_instructions = []
    if ast and len(all_errors) == 0:
        try:
            icg = IntermediateCodeGenerator()
            tac_instructions = icg.generate(ast)
            icg_errors = icg.get_errors()
            all_errors.extend(icg_errors)

            result['tac'] = icg.get_tac_display()
            phase_status['icg'] = 'error' if icg_errors else 'success'
        except Exception as e:
            all_errors.append({'line': 0, 'column': 0, 'message': f'ICG error: {str(e)}'})
            phase_status['icg'] = 'error'
    elif all_errors:
        phase_status['icg'] = 'skipped'

    # ─── Phase 5: Optimization ───
    optimized_instructions = []
    if tac_instructions and len(all_errors) == 0:
        try:
            optimizer = TACOptimizer()
            optimized_instructions = optimizer.optimize(tac_instructions)
            result['optimized_tac'] = optimizer.get_optimized_tac_display(optimized_instructions)
            result['optimization_log'] = optimizer.get_optimization_log()
            result['optimization_stats'] = optimizer.get_stats()
            phase_status['optimization'] = 'success'
        except Exception as e:
            all_errors.append({'line': 0, 'column': 0, 'message': f'Optimizer error: {str(e)}'})
            optimized_instructions = tac_instructions
            phase_status['optimization'] = 'error'
    elif all_errors:
        phase_status['optimization'] = 'skipped'

    # ─── Phase 6: Final Code Generation ───
    final_tac = optimized_instructions if optimized_instructions else tac_instructions
    if final_tac and len(all_errors) == 0:
        try:
            codegen = CodeGenerator()
            assembly = codegen.generate(final_tac)
            cg_errors = codegen.get_errors()
            all_errors.extend(cg_errors)

            result['assembly'] = assembly
            phase_status['codegen'] = 'error' if cg_errors else 'success'
        except Exception as e:
            all_errors.append({'line': 0, 'column': 0, 'message': f'CodeGen error: {str(e)}'})
            phase_status['codegen'] = 'error'
    elif all_errors:
        phase_status['codegen'] = 'skipped'

    # ─── Phase 7: Listing / Error Report ───
    try:
        listing_gen = ListingGenerator(source, all_errors)
        result['listing'] = listing_gen.generate()
        phase_status['listing'] = 'success'
    except Exception as e:
        result['listing'] = f'Error generating listing: {str(e)}'
        phase_status['listing'] = 'error'

    result['errors'] = all_errors
    result['phase_status'] = phase_status
    if all_errors:
        result['success'] = False

    return jsonify(result)


@app.route('/samples')
def get_samples():
    """Return available sample programs."""
    return jsonify(load_samples())


if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(debug=True, port=port)

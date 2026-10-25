"""
Listing File Generator
=======================
Produces a listing file that numbers each source line and
interleaves error messages after the lines where they occur.

Format:
    1 | program example;
    2 | var x : integer;
  *** ERROR (line 2): Undefined variable 'y'
    3 | begin
    ...
"""


class ListingGenerator:
    """
    Generates a listing file from source code and collected errors.
    
    Usage:
        listing = ListingGenerator(source_code, errors)
        output = listing.generate()
    """

    def __init__(self, source, errors=None):
        self.source = source
        self.errors = errors or []

    def generate(self):
        """Generate the listing file content."""
        lines = self.source.split('\n')
        
        # Group errors by line number
        errors_by_line = {}
        for err in self.errors:
            line_num = err.get('line', 0)
            if line_num not in errors_by_line:
                errors_by_line[line_num] = []
            errors_by_line[line_num].append(err)

        output = []
        line_width = len(str(len(lines)))
        
        output.append("=" * 70)
        output.append("  LISTING FILE")
        output.append("=" * 70)
        output.append("")

        for i, line in enumerate(lines, 1):
            # Print the source line
            line_num_str = str(i).rjust(line_width)
            output.append(f"  {line_num_str} | {line}")

            # Print any errors for this line
            if i in errors_by_line:
                for err in errors_by_line[i]:
                    col = err.get('column', '')
                    msg = err.get('message', 'Unknown error')
                    col_info = f", col {col}" if col else ""
                    output.append(f"  {'':>{line_width}} | *** ERROR (line {i}{col_info}): {msg}")

        # Errors whose line falls outside the source (e.g. EOF errors reported
        # past the last line) would otherwise be counted but never shown.
        shown_lines = set(range(1, len(lines) + 1)) | {0}
        orphan_lines = sorted(k for k in errors_by_line if k not in shown_lines)
        if orphan_lines:
            for line_num in orphan_lines:
                for err in errors_by_line[line_num]:
                    col = err.get('column', '')
                    msg = err.get('message', 'Unknown error')
                    col_info = f", col {col}" if col else ""
                    output.append(
                        f"  {'':>{line_width}} | *** ERROR (line {line_num}{col_info}): {msg}"
                    )

        output.append("")
        output.append("=" * 70)

        # Summary
        total_errors = len(self.errors)
        if total_errors == 0:
            output.append("  Compilation successful — no errors found.")
        else:
            output.append(f"  Compilation finished with {total_errors} error(s).")

        # List errors without a specific line
        general_errors = errors_by_line.get(0, [])
        if general_errors:
            output.append("")
            output.append("  General errors:")
            for err in general_errors:
                output.append(f"    *** {err.get('message', 'Unknown error')}")

        output.append("=" * 70)

        return '\n'.join(output)

    def get_error_count(self):
        """Return the total number of errors."""
        return len(self.errors)

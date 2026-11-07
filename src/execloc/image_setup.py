"""Recognize only SWE-bench's documented Sphinx dependency substitutions.

Specification: SWE-bench v3.0.0, swebench/harness/constants/python.py:455-488.
All text outside the literal dependency list, and every line position, must
remain identical. This is deliberately not a general setup.py exemption.
"""

from __future__ import annotations

import ast
import io
import tokenize


_PINS = {
    "Jinja2>=2.3": "Jinja2<3.0",
    "sphinxcontrib-applehelp": "sphinxcontrib-applehelp<=1.0.7",
    "sphinxcontrib-devhelp": "sphinxcontrib-devhelp<=1.0.5",
    "sphinxcontrib-qthelp": "sphinxcontrib-qthelp<=1.0.6",
    "sphinxcontrib-htmlhelp": "sphinxcontrib-htmlhelp<=2.0.4",
    "sphinxcontrib-htmlhelp>=2.0.0": "sphinxcontrib-htmlhelp>=2.0.0,<=2.0.4",
    "sphinxcontrib-serializinghtml": "sphinxcontrib-serializinghtml<=1.1.9",
    "sphinxcontrib-serializinghtml>=1.1.5": "sphinxcontrib-serializinghtml>=1.1.5,<=1.1.9",
    "alabaster>=0.7,<0.8": "alabaster>=0.7,<0.7.12",
}


def is_sphinx_dependency_setup(base: str, head: str) -> bool:
    """Require an exact known transformation of one literal install_requires list.

    Never execute either file. Token replacements cannot affect comments,
    expressions, unrelated strings or code. The inserted MarkupSafe pin stays
    on the packaging line, as in the official image build recipe.
    """
    if not isinstance(base, str) or not isinstance(head, str) or base == head:
        return False
    try:
        tree = ast.parse(base)
        assignments = [
            node for node in tree.body
            if isinstance(node, ast.Assign)
            and any(isinstance(target, ast.Name) and target.id == "install_requires" for target in node.targets)
        ]
        if len(assignments) != 1 or len(assignments[0].targets) != 1:
            return False
        value = assignments[0].value
        if not isinstance(value, ast.List) or any(
            not isinstance(item, ast.Constant) or not isinstance(item.value, str) for item in value.elts
        ):
            return False
        dependencies = [item.value for item in value.elts]
        if dependencies.count("packaging") != 1 or "markupsafe<=2.0.1" in dependencies:
            return False
        lines = base.splitlines(keepends=True)

        def ast_offset(row, byte_column):
            # AST columns are UTF-8 byte offsets; tokenizer columns are characters.
            return sum(map(len, lines[:row - 1])) + len(lines[row - 1].encode("utf-8")[:byte_column].decode("utf-8"))

        start = ast_offset(value.lineno, value.col_offset)
        end = ast_offset(value.end_lineno, value.end_col_offset)
        segment = base[start:end]
        segment_lines = segment.splitlines(keepends=True)

        def token_offset(position):
            row, column = position
            return sum(map(len, segment_lines[:row - 1])) + column

        replacements = []
        packaging_tokens = 0
        for token in tokenize.generate_tokens(io.StringIO(segment).readline):
            if token.type != tokenize.STRING:
                continue
            literal = ast.literal_eval(token.string)
            if literal not in _PINS and literal != "packaging":
                continue
            # Official sed edits use ordinary quoted literals, not escapes/prefixes.
            if token.string not in (repr(literal), '"' + literal + '"'):
                return False
            if literal == "packaging":
                packaging_tokens += 1
                replacement = token.string + ", 'markupsafe<=2.0.1'"
            else:
                replacement = token.string[0] + _PINS[literal] + token.string[-1]
            replacements.append((token_offset(token.start), token_offset(token.end), replacement))
        if packaging_tokens != 1:
            return False
        for left, right, replacement in reversed(replacements):
            segment = segment[:left] + replacement + segment[right:]
        expected = base[:start] + segment + base[end:]
        return expected == head and base.count("\n") == head.count("\n")
    except (SyntaxError, ValueError, TypeError, UnicodeError, tokenize.TokenError):
        return False

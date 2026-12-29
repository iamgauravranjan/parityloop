"""Puts line breaks into Java that Gemini returned as one long line, so a reviewer can read it.

Only white space between statements changes. The result is compiled and compared like any other port.
"""

from __future__ import annotations

import re

TOO_LONG = 240
_TOKEN = re.compile(r'"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])*\'|/\*.*?\*/|//|"""|[(){};]|\s+|[^\s"\'(){};/]+|.', re.DOTALL)
_JOINED = re.compile(r'(else|catch|finally|while)\b')


def readable_java(code: str) -> str:
    if max(map(len, code.split('\n')), default=0) <= TOO_LONG:
        return code
    tokens = _TOKEN.findall(code)
    if '//' in tokens or '"""' in code:
        return code  # a line comment or a text block depends on where the lines end
    lines: list[str] = []
    line, depth, parens = '', 0, 0

    def end_line() -> None:
        nonlocal line
        if line.strip():
            lines.append('    ' * depth + line.strip())
        line = ''

    for i, token in enumerate(tokens):
        if token.isspace():
            line += ' ' if line else ''
        elif parens or token not in '{};':
            parens += (token == '(') - (token == ')')
            line += token
        elif token == '{':
            line += token
            end_line()
            depth += 1
        elif token == '}':
            end_line()
            depth = max(depth - 1, 0)
            line = token
            following = next((t for t in tokens[i + 1 :] if not t.isspace()), '')
            if following not in (';', ',', ')') and not _JOINED.match(following):
                end_line()
        else:
            line += token
            end_line()
    end_line()
    return '\n'.join(lines) + '\n'

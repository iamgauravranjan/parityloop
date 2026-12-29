"""Finds the IF / EVALUATE branches of a COBOL program and which output fields a line can affect.

A single pass over the PROCEDURE DIVISION, not a full parser. What it cannot follow it leaves out:
branches it cannot tell apart are marked as not measurable, and the field analysis ignores the
order of statements, so it may name a field too many but not hide one it saw.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .cobol_source import code_lines

VERBS = frozenset(
    'ACCEPT ADD ALTER CALL CANCEL CLOSE COMPUTE CONTINUE DELETE DISPLAY DIVIDE EVALUATE EXIT GO GOBACK IF '
    'INITIALIZE INSPECT MERGE MOVE MULTIPLY OPEN PERFORM READ RELEASE RETURN REWRITE SEARCH SET SORT START '
    'STOP STRING SUBTRACT UNSTRING WRITE'.split()
)
# Not every END- word: data names such as END-OF-FILE start that way too.
_SCOPE_ENDS = frozenset(f'END-{verb}' for verb in VERBS)
_TOKEN = re.compile(r'"[^"]*"|\'[^\']*\'|\d+\.\d+|[A-Za-z0-9][\w-]*|<=|>=|<>|\*\*|\.(?=\s|$)|[^\s\w]')
_NAME = re.compile(r'[A-Z0-9-]*[A-Z][A-Z0-9-]*')
_NOT_NAMES = VERBS | frozenset(
    'TO FROM BY INTO GIVING REMAINDER ROUNDED IS NOT AND OR THAN GREATER LESS EQUAL ZERO ZEROS ZEROES SPACE SPACES '
    'TRUE FALSE OTHER ANY ALSO THRU THROUGH VARYING UNTIL TIMES WITH TEST BEFORE AFTER ON SIZE ERROR OF IN NUMERIC '
    'POSITIVE NEGATIVE HIGH-VALUES LOW-VALUES CORRESPONDING CORR UPON THEN ELSE WHEN AT END FUNCTION'.split()
)


@dataclass
class Statement:
    verb: str
    line: int
    last_line: int
    words: list[str]
    parents: list[tuple[int, int]]  # (decision index, branch index) around this statement
    sources: set[str] = field(default_factory=set)
    targets: set[str] = field(default_factory=set)


@dataclass
class Branch:
    label: str
    line: int
    first: tuple[int, str] | None = None  # (line, verb) of the first statement run when taken


@dataclass
class Decision:
    kind: str  # IF or EVALUATE
    line: int
    condition: str
    branches: list[Branch]
    measurable: bool = True

    def boundary(self, index: int) -> bool:
        """Does this branch depend on comparing numbers?"""
        text = self.condition if self.kind == 'IF' else f'{self.condition} {self.branches[index].label}'
        bare = re.sub(r'"[^"]*"|\'[^\']*\'', '', text.upper())
        if re.search(r'[<>]|\bGREATER\b|\bLESS\b', bare):
            return True
        return bool(re.search(r'(?:=|\bEQUALS?\b(?:\s+TO)?|\bWHEN\b)\s*-?\d', bare))


@dataclass
class Flow:
    decisions: list[Decision]
    statements: list[Statement]
    outputs: dict[str, set[str]]  # output field name -> data items displayed for it
    declared: dict[int, str]  # DATA DIVISION line -> item name
    paragraphs: list[tuple[str, int]] = field(default_factory=list)  # name -> index of its first statement

    def fields_for(self, lines: list[int]) -> list[str]:
        """Output fields that the code on these lines can change.

        Lines that only decide whether to PERFORM a paragraph change nothing themselves, so then the
        paragraphs they start are followed.
        """
        wanted = set(lines)
        chosen = {
            i for i, d in enumerate(self.decisions) if d.line in wanted or any(b.line in wanted for b in d.branches)
        }
        reached: set[str] = {self.declared[n] for n in wanted if n in self.declared}
        inside: list[Statement] = []
        for s in self.statements:
            on_line = any(s.line <= n <= s.last_line for n in wanted)
            if on_line or any(d in chosen for d, _ in s.parents):
                inside.append(s)
                reached |= s.targets
                if s.verb == 'DISPLAY' and on_line:
                    reached |= s.sources
        if not reached:
            reached = {t for s in self._performed(inside) for t in s.targets}
        changed = True
        while changed:
            changed = False
            for s in self.statements:
                if s.sources & reached and not s.targets <= reached:
                    reached |= s.targets
                    changed = True
        return [name for name, items in self.outputs.items() if items & reached]

    def _performed(self, statements: list[Statement]) -> list[Statement]:
        """Everything run by the PERFORMs among these statements, however deep."""
        names = [name for name, _ in self.paragraphs]
        found: list[Statement] = []
        queue, seen = list(statements), set()
        while queue:
            s = queue.pop()
            words = s.words if s.verb == 'PERFORM' else []
            if not words or words[0] not in names or words[0] in seen:
                continue
            seen.add(words[0])
            first = last = names.index(words[0])
            if words[1:2] and words[1] in ('THRU', 'THROUGH') and words[2:3] and words[2] in names:
                last = max(first, names.index(words[2]))
            end = self.paragraphs[last + 1][1] if last + 1 < len(self.paragraphs) else len(self.statements)
            body = self.statements[self.paragraphs[first][1] : end]
            found += body
            queue += body
        return found


def _names(words: list[str]) -> set[str]:
    return {w for w in words if _NAME.fullmatch(w) and w not in _NOT_NAMES}


def _after(words: list[str], *keys: str) -> list[str]:
    found: list[str] = []
    on = False
    for w in words:
        if w in keys:
            on = True
        elif on:
            found.append(w)
    return found


def _data_flow(s: Statement) -> None:
    words = s.words
    # ON SIZE ERROR and friends introduce other statements; those are read separately.
    for i, w in enumerate(words):
        if w in ('SIZE', 'INVALID') or (w == 'AT' and words[i + 1 : i + 2] == ['END']):
            words = words[:i]
            break
    if s.verb == 'COMPUTE' and '=' in words:
        at = words.index('=')
        s.targets, s.sources = _names(words[:at]), _names(words[at + 1 :])
    elif s.verb in ('MOVE', 'SET'):
        s.targets = _names(_after(words, 'TO'))
        s.sources = _names(words[: words.index('TO')] if 'TO' in words else words)
    elif s.verb in ('ADD', 'SUBTRACT', 'MULTIPLY', 'DIVIDE'):
        if 'GIVING' in words:
            at = words.index('GIVING')
            s.targets, s.sources = _names(words[at + 1 :]), _names(words[:at])
        else:
            s.targets, s.sources = _names(_after(words, 'TO', 'FROM', 'BY', 'INTO')), _names(words)
    elif s.verb == 'PERFORM':
        s.targets = _names(_after(words, 'VARYING')[:1])
    elif s.verb == 'DISPLAY':
        s.sources = _names(words)
    elif s.verb in ('INITIALIZE', 'STRING', 'UNSTRING', 'INSPECT', 'CALL', 'ACCEPT'):
        s.targets = s.sources = _names(words)


def _outputs(statements: list[Statement]) -> dict[str, set[str]]:
    fields: dict[str, set[str]] = {}
    for s in statements:
        if s.verb != 'DISPLAY':
            continue
        current: str | None = None
        for word in s.words:
            if word[0] in '"\'':
                names = re.findall(r'([^;=]+)=', word[1:-1])
                current = names[-1].strip() if names else current
                for name in names:
                    fields.setdefault(name.strip(), set())
            elif current and _names([word]):
                fields[current].add(word)
    return fields


def _text(words: list[str]) -> str:
    text = ' '.join(words)
    return re.sub(r'\s*\(\s*', ' (', re.sub(r'\s*\)', ')', text)).strip()


def read_flow(source: str) -> Flow:
    declared: dict[int, str] = {}
    tokens: list[tuple[int, str]] = []
    in_procedure = False
    for number, line in code_lines(source):
        if not in_procedure:
            if re.search(r'\bPROCEDURE\s+DIVISION\b', line, re.IGNORECASE):
                in_procedure = True
            else:
                item = re.match(r'\s*\d{1,2}\s+([\w-]+)', line)
                if item:
                    declared[number] = item.group(1).upper()
            continue
        for m in _TOKEN.finditer(line):
            word = m.group(0)
            tokens.append((number, word if word[0] in '"\'' else word.upper()))

    decisions: list[Decision] = []
    statements: list[Statement] = []
    paragraphs: list[tuple[str, int]] = []
    # Open IF / EVALUATE / SEARCH blocks: [kind, decision index or -1, current branch index or -1]
    stack: list[list] = []
    i = 0

    def parents() -> list[tuple[int, int]]:
        return [(f[1], f[2]) for f in stack if f[1] >= 0 and f[2] >= 0]

    def started(line: int, verb: str) -> None:
        """Records the first statement of every branch that has just been entered."""
        for kind, index, branch in stack:
            if index >= 0 and branch >= 0 and kind != 'SEARCH':
                b = decisions[index].branches[branch]
                if b.first is None:
                    b.first = (line, verb)

    def take_until_statement(start: int) -> tuple[list[str], int]:
        words, at = [], start
        while at < len(tokens):
            word = tokens[at][1]
            if word in VERBS or word in ('THEN', 'ELSE', 'WHEN', '.', 'NEXT') or word in _SCOPE_ENDS:
                break
            words.append(word)
            at += 1
        return words, at

    while i < len(tokens):
        line, word = tokens[i]
        i += 1
        if word == '.':
            stack.clear()
        elif word == 'ELSE':
            while stack and not (stack[-1][0] == 'IF' and stack[-1][2] == 0):
                stack.pop()
            if stack:
                stack[-1][2] = 1
                decisions[stack[-1][1]].branches[1].line = line
        elif word == 'WHEN':
            while stack and stack[-1][0] == 'IF':
                stack.pop()
            words, i = take_until_statement(i)
            if stack and stack[-1][0] == 'EVALUATE':
                d = decisions[stack[-1][1]]
                if d.branches and d.branches[-1].first is None:
                    d.branches[-1].label += f' or {_text(words)}'  # WHEN a WHEN b share one body
                else:
                    d.branches.append(Branch(f'WHEN {_text(words)}', line))
                stack[-1][2] = len(d.branches) - 1
        elif word in ('END-IF', 'END-EVALUATE', 'END-SEARCH'):
            kind = word[4:]
            while stack and stack.pop()[0] != kind:
                pass
        elif word in VERBS or (word == 'NEXT' and tokens[i : i + 1] and tokens[i][1] == 'SENTENCE'):
            started(line, word)
            words, end = take_until_statement(i)
            statement = Statement(word, line, tokens[end - 1][0] if end > i else line, words, parents())
            _data_flow(statement)
            statements.append(statement)
            if word == 'IF':
                decisions.append(
                    Decision('IF', line, _text(words), [Branch('true', line), Branch('false (no ELSE)', line)])
                )
                stack.append(['IF', len(decisions) - 1, 0])
            elif word == 'EVALUATE':
                decisions.append(Decision('EVALUATE', line, _text(words), []))
                stack.append(['EVALUATE', len(decisions) - 1, -1])
            elif word == 'SEARCH':
                stack.append(['SEARCH', -1, -1])
            i = end
        elif (
            not stack
            and word not in _SCOPE_ENDS
            and re.fullmatch(r'[\w-]+', word)
            and tokens[i : i + 1]
            and tokens[i][1] in ('.', 'SECTION')
        ):
            paragraphs.append((word, len(statements)))

    for d in decisions:
        if d.kind == 'IF':
            if d.branches[1].first is not None:
                d.branches[1].label = 'false (ELSE)'
        elif not any('OTHER' in b.label.split() for b in d.branches):
            d.branches.append(Branch('no WHEN matches', d.line))
        # CONTINUE and NEXT SENTENCE leave no trace, so such a branch cannot be told from the others.
        silent = [b for b in d.branches if b.first and b.first[1] in ('CONTINUE', 'NEXT', 'EXIT')]
        unknown = [b for b in d.branches if b.first is None]
        d.measurable = len(silent) + len(unknown) <= 1
        for b in silent:
            b.first = None
    # A value set inside a branch also depends on what the branch tested.
    for s in statements:
        for index, branch in s.parents:
            d = decisions[index]
            if s.targets:
                s.sources |= _names(re.findall(r'[\w-]+', d.condition + ' ' + d.branches[branch].label))
    return Flow(decisions, statements, _outputs(statements), declared, paragraphs)

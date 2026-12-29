"""One-line Java from Gemini becomes readable without changing the program."""

import re

from app.ai.java_layout import readable_java
from app.config import settings

LONG = 'int unused = 0; ' * 20


def test_breaks_statements_but_not_strings_or_for_headers():
    code = (
        'class A { void f() { '
        + LONG
        + 'for (int i = 0; i < 3; i++) { s("a;{b}"); } if (x) { y(); } else { z(\';\'); } } }'
    )
    lines = readable_java(code).split('\n')
    assert '        for (int i = 0; i < 3; i++) {' in lines
    assert '            s("a;{b}");' in lines
    assert '        } else {' in lines
    assert "            z(';');" in lines
    assert max(map(len, lines)) < 60


def test_every_sample_keeps_its_tokens():
    for path in settings.samples_dir.glob('*/reference.java'):
        code = re.sub(r'//[^\n]*', '', path.read_text(encoding='utf-8'))
        squeezed = ' '.join(code.split())
        laid_out = readable_java(squeezed)
        assert laid_out.count('\n') > 10
        assert ''.join(laid_out.split()) == ''.join(squeezed.split())


def test_leaves_normal_code_and_line_comments_alone():
    assert readable_java('class A {\n}\n') == 'class A {\n}\n'
    commented = 'class A { ' + LONG + '\n// note; {\n}'
    assert readable_java(commented) == commented

"""Picks the Modernizer: Gemini when configured, otherwise the offline fake."""

from __future__ import annotations

import os

from .interface import Modernizer


def get_modernizer() -> Modernizer:
    choice = os.environ.get('PARITYLOOP_AI', 'auto').lower()
    if choice == 'fake':
        from .fake import FakeModernizer

        return FakeModernizer()
    if os.environ.get('GEMINI_API_KEY'):
        try:
            from .gemini import GeminiModernizer  # built by P2
        except ImportError:
            if choice == 'gemini':
                raise
        else:
            return GeminiModernizer()
    if choice == 'gemini':
        raise RuntimeError('PARITYLOOP_AI=gemini but GEMINI_API_KEY is not set')
    from .fake import FakeModernizer

    return FakeModernizer()

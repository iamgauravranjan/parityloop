"""Picks the Modernizer: Gemini when configured, otherwise the offline fake."""

from __future__ import annotations

import os

from .interface import AIError, Modernizer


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
        raise AIError('GEMINI_UNAVAILABLE', 'No Gemini API key is set on the server.', retryable=False)
    from .fake import FakeModernizer

    return FakeModernizer()


def active_ai() -> tuple[str, str]:
    """(mode, model name) for the health endpoint and the badge in the header."""
    try:
        modernizer = get_modernizer()
    except (AIError, ImportError):
        return 'unavailable', 'none'
    mode = 'offline_fake' if type(modernizer).__name__ == 'FakeModernizer' else 'gemini'
    return mode, modernizer.model_name

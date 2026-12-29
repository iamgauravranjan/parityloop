"""Picks the Modernizer: Gemini when configured, otherwise the offline fake."""

from __future__ import annotations

import os

from .interface import AIError, Modernizer


def get_modernizer(with_backup: bool = False) -> Modernizer:
    """`with_backup` lets another Gemini model take over in a run. The evaluation measures one model, so it does not."""
    choice = os.environ.get('PARITYLOOP_AI', 'auto').lower()
    if choice == 'fake':
        from .fake import FakeModernizer

        return FakeModernizer()
    if os.environ.get('GEMINI_API_KEY'):
        try:
            from .gemini import DEFAULT_BACKUP, GeminiModernizer
        except ImportError:
            if choice == 'gemini':
                raise
        else:
            backup = os.environ.get('GEMINI_BACKUP_MODEL', DEFAULT_BACKUP) if with_backup else None
            return GeminiModernizer(backup=backup or None)
    if choice == 'gemini':
        raise AIError('GEMINI_UNAVAILABLE', 'No Gemini API key is set on the server.', retryable=False)
    from .fake import FakeModernizer

    return FakeModernizer()


def offline_backup(cobol_source: str) -> Modernizer | None:
    """Practice mode for a bundled sample, for when Gemini cannot answer. PARITYLOOP_AI=gemini turns it off."""
    from .fake import FakeModernizer, can_port

    if os.environ.get('PARITYLOOP_AI', 'auto').lower() == 'gemini' or not can_port(cobol_source):
        return None
    return FakeModernizer()


def active_ai() -> tuple[str, str]:
    """(mode, model name) for the health endpoint and the badge in the header."""
    try:
        modernizer = get_modernizer()
    except (AIError, ImportError):
        return 'unavailable', 'none'
    mode = 'offline_fake' if type(modernizer).__name__ == 'FakeModernizer' else 'gemini'
    return mode, modernizer.model_name

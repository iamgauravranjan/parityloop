"""API errors in the contract shape: {"error": {"code", "message", "retryable"}}."""

from __future__ import annotations

from typing import Literal

ErrorCode = Literal[
    'INVALID_INPUT',
    'COMPILE_ERROR',
    'GEMINI_RATE_LIMIT',
    'GEMINI_UNAVAILABLE',
    'TIMEOUT',
    'NOT_FOUND',
    'NOT_SIGNED_IN',
    'FORBIDDEN',
    'INTERNAL_ERROR',
]

STATUS: dict[str, int] = {
    'INVALID_INPUT': 400,
    'COMPILE_ERROR': 422,
    'GEMINI_RATE_LIMIT': 429,
    'GEMINI_UNAVAILABLE': 503,
    'TIMEOUT': 504,
    'NOT_FOUND': 404,
    'NOT_SIGNED_IN': 401,
    'FORBIDDEN': 403,
    'INTERNAL_ERROR': 500,
}


class ApiError(Exception):
    def __init__(self, code: ErrorCode, message: str, retryable: bool = False) -> None:
        super().__init__(message)
        self.code: ErrorCode = code
        self.message = message
        self.retryable = retryable

    @property
    def status(self) -> int:
        return STATUS[self.code]

    def body(self) -> dict:
        return {'error': {'code': self.code, 'message': self.message, 'retryable': self.retryable}}

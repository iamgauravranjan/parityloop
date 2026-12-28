"""Who is asking, and what their role may see.

The name and role come from the demo sign-in page and are not proven by a password. The rules below are
applied on the server, but anyone can sign in as an admin, so this is not protection for real data.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Annotated, Literal
from urllib.parse import unquote

from fastapi import Depends, Header

from .errors import ApiError
from .models import Job


@dataclass(frozen=True)
class Person:
    name: str
    role: Literal['developer', 'admin']

    @property
    def is_admin(self) -> bool:
        return self.role == 'admin'

    def check_can_open(self, job: Job) -> None:
        if not self.is_admin and (job.created_by or '').casefold() != self.name.casefold():
            raise ApiError('FORBIDDEN', 'This run was started by someone else. Only an admin can open it.')


def signed_in(x_user_name: str = Header(''), x_user_role: str = Header('')) -> Person:
    name = unquote(x_user_name).strip()  # percent-encoded: headers cannot carry every script
    if not name or len(name) > 40 or x_user_role not in ('developer', 'admin'):
        raise ApiError('NOT_SIGNED_IN', 'Sign in to continue.')
    return Person(name, x_user_role)  # type: ignore[arg-type]


SignedIn = Annotated[Person, Depends(signed_in)]

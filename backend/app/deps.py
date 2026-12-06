"""Request dependencies shared by the routers."""

from __future__ import annotations

from collections.abc import Generator

from fastapi import Depends, Request

from app.auth import Identity, current_user
from app.config import Settings
from app.db import LOCAL_USER, open_db
from app.llm import LLM, for_user


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_conn(settings: Settings = Depends(get_settings),  # noqa: B008
             who: Identity = Depends(current_user)) -> Generator:  # noqa: B008
    """The database as the signed-in user: on Postgres, row-level security limits it to their rows."""
    with open_db(settings.db_path, who.user_id) as conn:
        yield conn


def get_public_conn(settings: Settings = Depends(get_settings)) -> Generator:  # noqa: B008
    """For endpoints that need no sign-in (health): sees shared data only, never anyone's rows."""
    with open_db(settings.db_path, LOCAL_USER if settings.auth_mode == "none" else "") as conn:
        yield conn


def get_llm(settings: Settings = Depends(get_settings), conn=Depends(get_conn),  # noqa: B008
            who: Identity = Depends(current_user)) -> LLM:  # noqa: B008
    """The model client for this request, carrying the signed-in user's daily allowance."""
    return for_user(settings, conn, who)

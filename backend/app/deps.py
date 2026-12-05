"""Request dependencies shared by the routers."""

from __future__ import annotations

from collections.abc import Generator

from fastapi import Depends, Request

from app.config import Settings
from app.db import open_db


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_conn(settings: Settings = Depends(get_settings)) -> Generator:  # noqa: B008
    with open_db(settings.db_path) as conn:
        yield conn

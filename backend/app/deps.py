"""Request dependencies shared by the routers."""

from __future__ import annotations

from collections.abc import Generator

from fastapi import Depends, Request

from app.config import Settings
from app.db import connect


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_conn(settings: Settings = Depends(get_settings)) -> Generator:  # noqa: B008
    conn = connect(settings.db_path)
    try:
        yield conn
    finally:
        conn.close()

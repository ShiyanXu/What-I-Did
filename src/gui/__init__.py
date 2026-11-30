"""??????????????? src/gui.py ???????????"""
from __future__ import annotations

from gui.theme import *  # noqa: F401, F403
from gui.widgets import Card, FlatButton, ScrollFrame, StatCard  # noqa: F401
from gui.page_dash import DashPage  # noqa: F401
from gui.page_reports import ReportsPage  # noqa: F401
from gui.page_settings import SettingsPage  # noqa: F401
from gui.page_diag import DiagPage  # noqa: F401
from gui.app import App, _apply_locale, _single_instance, main, nav_items  # noqa: F401

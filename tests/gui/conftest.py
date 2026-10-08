from __future__ import annotations

import os
from collections.abc import Iterator

import pytest
import shiboken6
from PySide6.QtCore import QSettings
from PySide6.QtGui import QGuiApplication

from netconfiglint.gui.app.main import create_engine, dispose_engine

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("QT_QUICK_BACKEND", "software")
os.environ.setdefault("QT_QUICK_CONTROLS_STYLE", "Material")


@pytest.fixture(scope="session")
def qapp() -> Iterator[QGuiApplication]:
    app = QGuiApplication.instance() or QGuiApplication([])
    assert isinstance(app, QGuiApplication)
    app.setOrganizationName("NetConfigLintTests")
    app.setApplicationName("NetConfigLintTests")
    yield app


@pytest.fixture(autouse=True)
def isolated_preferences(qapp: object, tmp_path: object) -> None:
    QSettings.setDefaultFormat(QSettings.Format.IniFormat)
    QSettings.setPath(QSettings.Format.IniFormat, QSettings.Scope.UserScope, str(tmp_path))


@pytest.fixture(autouse=True)
def managed_qml_engines(
    qapp: QGuiApplication, request: pytest.FixtureRequest, monkeypatch: pytest.MonkeyPatch
):
    """Dispose roots before context objects, including when an assertion fails.

    A window close can be cancelled for unsaved changes. It is not engine
    teardown; legacy tests otherwise left QML roots alive during Python GC.
    """
    engines = []
    if getattr(request.module, "create_engine", None) is create_engine:

        def tracked(controller, *args, **kwargs):
            engine = create_engine(controller, *args, **kwargs)
            engines.append((engine, controller))
            return engine

        monkeypatch.setattr(request.module, "create_engine", tracked)
    yield
    for engine, controller in reversed(engines):
        if shiboken6.isValid(engine):
            dispose_engine(qapp, engine, controller)

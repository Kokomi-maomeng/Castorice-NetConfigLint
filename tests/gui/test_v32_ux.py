"""User-facing simplification keeps commands, references and editing reachable."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import pytest
from PySide6.QtCore import Q_ARG, QMetaObject, QObject, QPoint, Qt
from PySide6.QtTest import QTest

from netconfiglint.gui.app.main import create_engine, dispose_engine
from netconfiglint.gui.completion import compact_references
from netconfiglint.gui.controllers import AnalysisController
from netconfiglint.gui.models.history import HistoryStore


def find(window: Any, name: str) -> Any:
    def children(item: Any) -> list[Any]:
        return [item] + [child for direct in item.childItems() for child in children(direct)]

    return window.findChild(QObject, name) or next(
        child for child in children(window.contentItem()) if child.objectName() == name
    )


def value(obj: Any, name: str) -> Any:
    result = obj.property(name)
    return result.toVariant() if hasattr(result, "toVariant") else result


def wait_for(predicate: Any) -> None:
    for _ in range(1000):
        if predicate():
            return
        QTest.qWait(10)
    assert predicate()


def click(window: Any, control: Any) -> None:
    point = control.mapToScene(control.boundingRect().center()).toPoint()
    QTest.mouseClick(window, Qt.MouseButton.LeftButton, pos=point)
    QTest.qWait(200)


def capture(window: Any, name: str) -> None:
    output = os.environ.get("NETCONFIGLINT_QA_CAPTURE_DIR")
    if output:
        QTest.qWait(300)  # Capture after the dialog's enter transition is visible.
        path = Path(output)
        path.mkdir(parents=True, exist_ok=True)
        assert window.grabWindow().save(str(path / (name + ".png")))


@pytest.fixture
def desktop(qapp: Any, tmp_path: Path):
    controller = AnalysisController(
        async_enabled=False,
        history_store=HistoryStore(tmp_path / "history.json", enabled=False, persist_settings=False),
    )
    warnings: list[str] = []
    engine = create_engine(controller, warnings)
    assert engine.rootObjects(), warnings
    window = engine.rootObjects()[0]
    window.setWidth(1440)
    window.setHeight(900)
    window.show()
    window.raise_()
    window.requestActivate()
    assert QTest.qWaitForWindowExposed(window, 2000)
    assert QTest.qWaitForWindowActive(window, 2000)
    engine.rootContext().contextProperty("i18n").language = "zh_CN"
    QTest.qWait(300)
    yield window, engine, controller
    dispose_engine(qapp, engine, controller)
    assert not warnings, warnings


def test_repeated_origins_merge_without_losing_source_associations() -> None:
    origins = [
        {
            "syntax": "aaa one",
            "sources": ["https://one.example/manual"],
            "views": ["System view,"],
            "scopes": ["Model A"],
            "annotations": ["A only"],
        },
        {
            "syntax": "aaa one",
            "sources": ["https://two.example/manual"],
            "views": ["System view"],
            "scopes": ["Model B"],
            "annotations": ["B only"],
        },
        {
            "syntax": "aaa two",
            "sources": ["https://one.example/manual"],
            "views": ["System view"],
            "scopes": ["Model A"],
            "annotations": [],
        },
    ]
    detail = compact_references({"syntaxDetails": [origins[0], origins[0], *origins[1:]]})
    assert len(detail["syntaxDetails"]) == 2
    first = detail["syntaxDetails"][0]
    assert first["views"] == ["System view"]
    assert first["sources"] == ["https://one.example/manual", "https://two.example/manual"]
    assert first["references"] == [{k: v for k, v in row.items() if k != "syntax"} for row in origins[:2]]
    assert first["annotations"] == ["A only", "B only"]
    assert origins[0]["views"] == ["System view,"]


def test_empty_identity_never_opens_blank_hover_overlay(desktop: tuple, tmp_path: Path) -> None:
    window, _engine, controller = desktop
    identity = find(window, "sourceIdentityLabel")
    tip = find(window, "sourceIdentityToolTip")
    point = identity.mapToScene(identity.boundingRect().center()).toPoint()
    QTest.mouseMove(window, point)
    QTest.qWait(700)
    assert not tip.property("visible") and not controller.filePath
    assert not window.findChild(QObject, "workspacePreamble")
    assert find(window, "configurationTextAreaEmptyHint").property("text")
    capture(window, "empty-zh")
    path = tmp_path / ("synthetic-" * 12 + ".cfg")
    path.write_text("sysname SYNTHETIC\n", "utf-8")
    controller.loadFile(str(path))
    QTest.mouseMove(window, QPoint(5, 5))
    QTest.qWait(40)
    QTest.mouseMove(window, point)
    wait_for(lambda: tip.property("visible"))
    assert tip.property("text") == str(path)
    assert 0 < tip.property("width") <= 420
    capture(window, "file-hover-zh")


@pytest.mark.parametrize("width,language", [(1440, "zh_CN"), (640, "en")])
def test_help_is_opt_in_and_does_not_change_configuration(desktop: tuple, width: int, language: str) -> None:
    window, engine, controller = desktop
    window.setWidth(width)
    window.setHeight(500 if width == 640 else 900)
    translator = engine.rootContext().contextProperty("i18n")
    translator.language = language
    controller.sourceText = "sysname SYNTHETIC\n"
    QTest.qWait(200)
    dialog = find(window, "quickHelpDialog")
    assert not dialog.property("visible")
    click(window, find(window, "quickHelpButton"))
    assert dialog.property("visible")
    tabs = find(window, "quickHelpTabs")
    for index in range(3):
        tabs.setProperty("currentIndex", index)
        QTest.qWait(80)
        assert dialog.property("width") <= window.width()
        assert dialog.property("height") <= window.height()
        capture(window, f"help-{index}-{width}-{language}")
    QTest.keyClick(window, Qt.Key.Key_Escape)
    wait_for(lambda: not dialog.property("visible"))
    assert controller.sourceText == "sysname SYNTHETIC\n"


@pytest.mark.parametrize("name", ["configurationTextArea", "temporaryTextArea"])
def test_aaa_has_unique_syntax_and_one_optional_sources_entry(desktop: tuple, name: str) -> None:
    window, engine, _controller = desktop
    engine.rootContext().contextProperty("commandCompletion").toggleVendor("h3c")
    editor = find(window, name)
    editor.setProperty("text", "SYNTHETIC_ORIGINAL")
    click(window, find(window, name + "CommandQueryButton"))
    field = find(window, name + "CommandQueryField")
    field.forceActiveFocus()
    for _ in range(3):
        QTest.keyClick(window, Qt.Key.Key_A)
    query = find(window, name + "CommandQuery")
    wait_for(lambda: not query.property("busy") and bool(value(query, "queryResult")["items"]))
    capture(window, name + "-query-aaa")
    card = find(window, "configurationEditor" if name == "configurationTextArea" else "temporaryEditor")
    QMetaObject.invokeMethod(card, "showQueryDetail", Q_ARG("QVariant", 0))
    detail = find(window, name + "CompletionDetails")
    wait_for(lambda: detail.property("visible") and not detail.property("busy"))
    rows = value(detail, "detail")["rows"]
    assert len(rows) == len({row["syntax"] for row in rows}) == 5
    assert rows[0]["views"] == ["System view"]
    assert detail.property("sharedViews") == "System view"
    sources = value(detail, "referenceRows")
    assert len(sources) == len({row["url"] for row in sources})
    assert any(row["scopes"] and len(row["syntaxes"]) >= 2 for row in sources)
    assert not find(window, name + "CompletionDetailFilter").property("visible")
    capture(window, name + "-detail-aaa")
    click(window, find(window, name + "CompletionSourcesButton"))
    source_dialog = find(window, name + "CompletionSources")
    assert source_dialog.property("visible")
    assert find(window, name + "CompletionSourceList").property("count") == len(sources)
    capture(window, name + "-sources-aaa")
    QTest.keyClick(window, Qt.Key.Key_Escape)
    wait_for(lambda: not source_dialog.property("visible"))
    assert detail.property("visible")
    QTest.keyClick(window, Qt.Key.Key_Escape)
    wait_for(lambda: not detail.property("visible"))
    assert query.property("visible") and editor.property("text") == "SYNTHETIC_ORIGINAL"

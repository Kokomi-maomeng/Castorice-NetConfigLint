"""User-facing simplification keeps commands, references and editing reachable."""

from __future__ import annotations

import os
import sys
from pathlib import Path
from typing import Any

import pytest
from PySide6.QtCore import Q_ARG, QMetaObject, QObject, QPoint, QPointF, Qt, QUrl
from PySide6.QtGui import QFontInfo, QGuiApplication, QInputMethodEvent, QTextDocument, QWheelEvent
from PySide6.QtTest import QTest

from netconfiglint.gui.app.main import configure_portable_storage, create_engine, dispose_engine
from netconfiglint.gui.bridge import NetworkConfigHighlighter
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


def resize_window(window: Any, width: int, height: int) -> None:
    if QGuiApplication.platformName() not in {"offscreen", "minimal"}:
        available = window.screen().availableGeometry()
        width = min(width, available.width())
        height = min(height, available.height())
    window.setWidth(width)
    window.setHeight(height)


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
    resize_window(window, 1440, 900)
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
    resize_window(window, width, 500 if width == 640 else 900)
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
    editor.forceActiveFocus()
    click(window, find(window, "commandQueryButton"))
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


@pytest.mark.parametrize("accept", [False, True], ids=["cancel", "save-copy"])
def test_save_and_save_as_are_adjacent_and_preserve_content(
    desktop: tuple, tmp_path: Path, accept: bool
) -> None:
    window, _engine, controller = desktop
    source = tmp_path / "current.cfg"
    source.write_text("sysname ORIGINAL\n", "utf-8")
    controller.loadFile(str(source))
    controller.sourceText = "sysname EDITED\n"
    save = find(window, "saveConfigButton")
    save_as = find(window, "saveAsConfigButton")
    assert save.parentItem() == save_as.parentItem()
    assert save_as.x() >= save.x() + save.width()
    click(window, save)
    assert source.read_text("utf-8") == "sysname EDITED\n"
    assert not controller.sourceDirty
    controller.sourceText = "sysname UNSAVED\n"
    click(window, save_as)
    picker = find(window, "sourceSaveDialog")
    assert picker.property("visible")
    destination = tmp_path / "saved-copy.cfg"
    if accept:
        picker.setProperty("selectedFile", QUrl.fromLocalFile(str(destination)))
        QMetaObject.invokeMethod(picker, "accepted")
        QMetaObject.invokeMethod(picker, "close")
        assert destination.read_text("utf-8") == "sysname UNSAVED\n"
        assert controller.filePath == str(destination) and not controller.sourceDirty
    else:
        QMetaObject.invokeMethod(picker, "reject")
        assert controller.sourceDirty and not destination.exists()
    QTest.qWait(100)
    assert controller.sourceText == "sysname UNSAVED\n"
    assert source.read_text("utf-8") == "sysname EDITED\n"


def test_new_configuration_has_explicit_name_and_unsaved_protection(desktop: tuple) -> None:
    window, _engine, controller = desktop
    new = find(window, "newSourceButton")
    assert new.property("text") == "新建配置"
    controller.sourceText = "sysname KEEP\n"
    click(window, new)
    prompt = find(window, "unsavedDialog")
    assert prompt.property("visible")
    click(window, find(window, "unsavedCancel"))
    assert controller.sourceText == "sysname KEEP\n"
    click(window, new)
    click(window, find(window, "unsavedDiscard"))
    assert controller.sourceText == "" and not controller.sourceDirty
    assert find(window, "sourceIdentityLabel").property("text") == "未命名配置"


def test_primary_controls_and_editors_share_font_and_size(desktop: tuple) -> None:
    window, _engine, _controller = desktop
    names = (
        "openButton",
        "newSourceButton",
        "saveConfigButton",
        "saveAsConfigButton",
        "exportButton",
        "commandQueryButton",
        "quickHelpButton",
        "initialViewField",
        "configurationTextArea",
        "temporaryTextArea",
        "historySearchField",
    )
    fonts = [find(window, name).property("font") for name in names]
    assert all(font.families() == fonts[0].families() for font in fonts)
    assert all(font.pixelSize() == 15 and font.weight() == fonts[0].weight() for font in fonts)
    assert all(QFontInfo(font).family() == "Noto Sans SC" for font in fonts)
    capture(window, "uniform-fonts-zh")


@pytest.mark.parametrize("name", ["configurationTextArea", "temporaryTextArea"])
def test_ime_preedit_hides_empty_hint_until_cancel_or_commit(desktop: tuple, name: str) -> None:
    window, _engine, controller = desktop
    editor = find(window, name)
    hint = find(window, name + "EmptyHint")
    editor.forceActiveFocus()
    assert hint.property("visible")
    event = QInputMethodEvent("中文候选", [])
    assert QGuiApplication.sendEvent(editor, event)
    QTest.qWait(60)
    assert editor.property("inputMethodComposing") and editor.property("text") == ""
    assert not hint.property("visible")
    capture(window, name + "-ime-preedit")
    QGuiApplication.sendEvent(editor, QInputMethodEvent("", []))
    QTest.qWait(30)
    assert hint.property("visible")
    QGuiApplication.sendEvent(editor, QInputMethodEvent("中文", []))
    event = QInputMethodEvent()
    event.setCommitString("中文")
    QGuiApplication.sendEvent(editor, event)
    QTest.qWait(30)
    assert editor.property("text") == "中文" and not hint.property("visible")
    text = controller.sourceText if name == "configurationTextArea" else controller.temporaryText
    assert text == "中文"


def test_query_placeholder_stays_inside_border_and_hides_during_preedit(desktop: tuple) -> None:
    window, _engine, _controller = desktop
    click(window, find(window, "commandQueryButton"))
    field = find(window, "configurationTextAreaCommandQueryField")
    placeholder = find(window, "configurationTextAreaCommandQueryFieldPlaceholder")
    field.forceActiveFocus()
    QTest.qWait(350)
    assert placeholder.property("visible")
    assert placeholder.y() >= 0 and placeholder.y() + placeholder.height() <= field.height()
    assert placeholder.x() >= 0 and placeholder.x() + placeholder.width() <= field.width()
    capture(window, "query-focused-placeholder")
    QGuiApplication.sendEvent(field, QInputMethodEvent("中文", []))
    QTest.qWait(30)
    assert not placeholder.property("visible")
    QGuiApplication.sendEvent(field, QInputMethodEvent("", []))
    assert placeholder.property("visible")
    QTest.keyClick(window, Qt.Key.Key_A)
    assert field.property("text") == "a" and not placeholder.property("visible")


@pytest.mark.parametrize("dark", [False, True])
def test_random_words_never_receive_command_colors(qapp: Any, dark: bool) -> None:
    document = QTextDocument("asdfgh\nfoobar peer shutdown\nstp mode mstp\nundo shutdown\nxyz 192.0.2.1")
    highlighter = NetworkConfigHighlighter(document, dark=dark)
    highlighter.rehighlight()
    for line in (0, 1):
        assert not document.findBlockByNumber(line).layout().formats()
    for line in (2, 3):
        assert document.findBlockByNumber(line).layout().formats()
    address = document.findBlockByNumber(4).layout().formats()
    assert all(part.start >= len("xyz ") for part in address)


def test_starting_view_is_optional_and_settings_menu_has_only_three_rows(desktop: tuple) -> None:
    window, _engine, controller = desktop
    assert controller.initialView == ""
    click(window, find(window, "initialViewField"))
    assert find(window, "contextDialog").property("visible")
    find(window, "contextInput").setProperty("text", "bgp 65000")
    click(window, find(window, "applyInitialViewButton"))
    assert controller.initialView == "bgp 65000"
    click(window, find(window, "initialViewField"))
    click(window, find(window, "clearInitialViewButton"))
    click(window, find(window, "applyInitialViewButton"))
    assert controller.initialView == ""
    window.setWidth(640)
    QTest.qWait(200)
    click(window, find(window, "toolbarMoreButton"))
    menu = find(window, "analysisSettingsMenu")
    assert menu.property("count") == 3 and 120 <= menu.property("height") <= 140
    capture(window, "analysis-settings-compact")


def test_portable_storage_follows_each_executable_location(
    qapp: Any, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    for key in ("QML_DISK_CACHE_PATH", "TMP", "TEMP"):
        monkeypatch.setenv(key, os.environ.get(key, ""))
    for name in ("Portable A", "便携目录 B"):
        root = tmp_path / name
        root.mkdir()
        (root / "portable.flag").write_text("portable", "ascii")
        monkeypatch.setattr(sys, "executable", str(root / "NetConfigLint.exe"))
        assert configure_portable_storage() == root / "data"
        controller = AnalysisController(async_enabled=False)
        try:
            assert Path(controller.historyPath) == root / "history/history.json"
            assert Path(controller.temporaryPath) == root / "temporary/editor.txt"
        finally:
            controller.close()


def test_long_starting_view_keeps_toolbar_bounded_and_full_value_editable(desktop: tuple) -> None:
    window, engine, controller = desktop
    controller.initialView = "interface " + "SYNTHETIC-LONG-NAME" * 7
    for language in ("zh_CN", "en"):
        engine.rootContext().contextProperty("i18n").language = language
        window.setWidth(640)
        QTest.qWait(100)
        button = find(window, "initialViewField")
        assert button.width() <= button.parentItem().width()
        assert button.x() + button.width() <= button.parentItem().width() + 1
        assert controller.initialView not in button.property("text")
        click(window, button)
        assert find(window, "contextInput").property("text") == controller.initialView
        QTest.keyClick(window, Qt.Key.Key_Escape)
        wait_for(lambda: not find(window, "contextDialog").property("visible"))


def test_compact_toolbar_keeps_file_actions_and_analysis_settings_reachable(desktop: tuple) -> None:
    window, engine, controller = desktop
    window.setWidth(640)
    window.setHeight(400)
    engine.rootContext().contextProperty("i18n").language = "en"
    QTest.qWait(200)
    for name in (
        "openButton",
        "newSourceButton",
        "saveConfigButton",
        "saveAsConfigButton",
        "commandQueryButton",
    ):
        control = find(window, name)
        point = control.mapToScene(control.boundingRect().center())
        assert control.property("visible") and 0 <= point.x() < window.width()
        assert 0 <= point.y() < window.height()
    for name, dialog, option in (
        ("compactModeButton", "modeSelectionDialog", "modeOption-full"),
        ("compactVendorButton", "vendorSelectionDialog", "vendorOption-h3c"),
        ("compactCompletionButton", "completionDialog", "completionOption-huawei"),
    ):
        click(window, find(window, "toolbarMoreButton"))
        click(window, find(window, name))
        popup = find(window, dialog)
        assert popup.property("visible")
        click(window, find(window, option))
        if popup.property("visible"):
            QTest.keyClick(window, Qt.Key.Key_Escape)
            wait_for(lambda popup=popup: not popup.property("visible"))
    assert controller.mode == "full" and controller.vendor == "h3c"
    completion = engine.rootContext().contextProperty("commandCompletion")
    assert not completion.automatic and completion.selectedVendors == ["huawei"]
    capture(window, "compact-toolbar-640-en")


def test_storage_locations_are_directly_visible_in_help(desktop: tuple) -> None:
    window, _engine, controller = desktop
    paths = find(window, "storageLocationsText")
    assert not paths.property("visible")
    click(window, find(window, "quickHelpButton"))
    find(window, "quickHelpTabs").setProperty("currentIndex", 2)
    QTest.qWait(100)
    assert paths.property("visible")
    text = paths.property("text")
    assert controller.temporaryPath in text and controller.historyPath in text
    capture(window, "help-storage-zh")
    scroll = paths.parentItem()
    while scroll is not None and scroll.metaObject().indexOfProperty("contentY") < 0:
        scroll = scroll.parentItem()
    assert scroll is not None
    point = paths.mapToScene(QPointF(20, 10))
    event = QWheelEvent(
        point,
        QPointF(window.mapToGlobal(point.toPoint())),
        QPoint(),
        QPoint(0, -720),
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
        Qt.ScrollPhase.NoScrollPhase,
        False,
    )
    bottom = max(0.0, scroll.property("contentHeight") - scroll.height())
    start = scroll.property("contentY")
    if start < bottom:
        QGuiApplication.sendEvent(window, event)
        wait_for(lambda: scroll.property("contentY") > start)
        # A wheel event's distance varies across platforms. Scroll the remaining
        # distance to test the bottom of the actual view.
        scroll.setProperty("contentY", bottom)
        QTest.qWait(50)
    assert paths.mapToItem(scroll, QPointF(0, paths.height())).y() <= scroll.height() + 1
    QMetaObject.invokeMethod(paths, "selectAll")
    QMetaObject.invokeMethod(paths, "copy")
    assert QGuiApplication.clipboard().text() == text
    capture(window, "help-storage-bottom-zh")
    assert window.findChild(QObject, "storageLocationsDialog") is None
    assert window.findChild(QObject, "storageInfoButton") is None
    assert find(window, "quickHelpDialog").property("visible")


def test_toolbar_query_defaults_to_source_and_handles_hidden_draft(desktop: tuple) -> None:
    window, engine, _controller = desktop
    query_button = find(window, "commandQueryButton")
    assert query_button.property("text") == "命令查询"
    source_query = find(window, "configurationTextAreaCommandQuery")
    click(window, query_button)
    assert source_query.property("visible")
    QTest.keyClick(window, Qt.Key.Key_Escape)
    find(window, "temporaryTextArea").forceActiveFocus()
    preferences = engine.rootContext().contextProperty("preferences")
    preferences.setValue("panels", ["diagnostics"])
    QTest.qWait(100)
    click(window, query_button)
    assert source_query.property("visible")
    assert not find(window, "temporaryTextAreaCommandQuery").property("visible")
    QTest.keyClick(window, Qt.Key.Key_Escape)
    wait_for(lambda: not source_query.property("visible"))


def test_obsolete_sample_and_inventory_controls_are_absent(desktop: tuple) -> None:
    window, _engine, controller = desktop
    for name in (
        "exampleButton",
        "undoExampleButton",
        "supportScopeButton",
        "supportDialog",
        "configurationTextAreaCommandQueryButton",
        "temporaryTextAreaCommandQueryButton",
        "temporaryExportButton",
        "temporaryCopyButton",
        "temporaryFileDialog",
    ):
        assert window.findChild(QObject, name) is None
    assert controller.metaObject().indexOfProperty("exampleAvailable") == -1
    assert controller.metaObject().indexOfProperty("supportSummary") == -1
    controller.sourceText = "sysname KEEP\n"
    controller.requestAction("example", "")
    controller.requestAction("undo_example", "")
    assert controller.sourceText == "sysname KEEP\n"

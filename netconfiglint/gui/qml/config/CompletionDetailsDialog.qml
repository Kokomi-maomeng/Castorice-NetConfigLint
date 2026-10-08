import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import theme 1.0
import "../components"

AppDialog {
    id: root
    property string ownerName: ""
    property var detail: ({ rows: [], page: 0, pages: 1, total: 0 })
    property bool busy: false
    property int requestId: -1
    property string scopeNote: ""
    signal detailLoaded(var value)
    objectName: ownerName + "CompletionDetails"
    title: detail.text || detail.token || i18n.catalog["completion.details"]
    height: Math.min(busy || detail.total > 6 ? 600 : 500, Overlay.overlay ? Overlay.overlay.height - 32 : 600)
    readonly property string sharedViews: {
        var rows = detail.rows || []
        if (!rows.length) return ""
        var first = (rows[0].views || []).slice().sort().join(" / ")
        for (var row of rows)
            if ((row.views || []).slice().sort().join(" / ") !== first) return ""
        return first
    }

    // Keep one entry per URL while preserving the syntax / manual associations.
    readonly property var referenceRows: {
        var byUrl = ({})
        var result = []
        for (var row of (detail.rows || [])) {
            for (var origin of (row.references || [row])) {
                for (var url of (origin.sources || [])) {
                    if (!byUrl[url]) {
                        byUrl[url] = { url: url, syntaxes: [], scopes: [], views: [], annotations: [] }
                        result.push(byUrl[url])
                    }
                    var item = byUrl[url]
                    for (var field of ["scopes", "views", "annotations"]) {
                        for (var value of (origin[field] || []))
                            if (value && item[field].indexOf(value) < 0) item[field].push(value)
                    }
                    if (item.syntaxes.indexOf(row.syntax) < 0) item.syntaxes.push(row.syntax)
                }
            }
        }
        return result
    }
    function show(source, cursor, row, note) {
        commandCompletion.cancelDetails(ownerName)
        filter.text = ""
        scopeNote = note || ""
        detail = { text: row.text || (row.aliases || [row.token || ""]).join(" / "),
            token: row.token || "", status: row.status || "", description: row.description || "",
            rows: [], page: 0, pages: 1, total: 0 }
        busy = !!row.detailKey
        open()
        if (row.detailKey) requestId = commandCompletion.requestDetails(ownerName, source, cursor, row.detailKey)
        else {
            var incoming = row.syntaxDetails || []
            if (!incoming.length) incoming = (row.syntaxes || [row.syntax || ""]).map(function(syntax) {
                return { syntax: syntax, sources: row.sources || [], views: row.views || [],
                    scopes: row.scopes || [], annotations: row.annotations || [] }
            })
            detail.rows = incoming.slice(0, 40)
            detail.total = incoming.length
            detailLoaded(detail)
        }
    }
    function page(index) {
        if (busy || requestId < 0) return
        detail = commandCompletion.detailPage(ownerName, filter.text, index)
        detailLoaded(detail)
        detailList.positionViewAtBeginning()
    }
    onClosed: {
        sourcesDialog.close()
        filterTimer.stop()
        commandCompletion.cancelDetails(ownerName)
        requestId = -1
        busy = false
        detail = ({ rows: [], page: 0, pages: 1, total: 0 })
    }
    Connections {
        target: commandCompletion
        function onDetailReady(owner, serial, value) {
            if (!root.visible || owner !== root.ownerName || serial !== root.requestId) return
            root.detail = value
            root.busy = false
            root.detailLoaded(value)
            if (filter.text) root.page(0)
        }
    }
    Timer { id: filterTimer; interval: 160; onTriggered: root.page(0) }
    footer: DialogButtonBox {
        AppButton {
            objectName: root.ownerName + "CompletionSourcesButton"
            text: i18n.catalog["completion.sources"]
            visible: root.referenceRows.length > 0
            DialogButtonBox.buttonRole: DialogButtonBox.ActionRole
            onClicked: sourcesDialog.open()
        }
        AppButton {
            objectName: root.ownerName + "CompletionDetailsClose"
            text: i18n.catalog["common.close"]
            DialogButtonBox.buttonRole: DialogButtonBox.RejectRole
        }
        onRejected: root.close()
    }
    contentItem: ColumnLayout {
        spacing: 10
        SelectableText {
            objectName: root.ownerName + "CompletionParameterDescription"
            Layout.fillWidth: true
            visible: !!root.detail.token
            text: i18n.catalog["completion.parameter_description." + root.detail.status] || root.detail.description || ""
            color: Colors.textSecondary
            wrapMode: TextEdit.Wrap
        }
        AppTextField {
            id: filter
            objectName: root.ownerName + "CompletionDetailFilter"
            Layout.fillWidth: true
            visible: root.detail.total > 6 || text.length > 0
            placeholderText: i18n.catalog["completion.filter_syntax"]
            onTextChanged: if (root.visible && !root.busy) filterTimer.restart()
            onAccepted: { filterTimer.stop(); root.page(0) }
        }
        RowLayout {
            Layout.fillWidth: true
            BusyIndicator { running: root.busy; visible: running; Layout.preferredWidth: 28; Layout.preferredHeight: 28 }
            Label {
                Layout.fillWidth: true
                text: root.busy ? i18n.catalog["completion.loading"]
                    : i18n.catalog["completion.syntax_count"].replace("{count}", root.detail.total)
                      + (root.sharedViews ? " · " + root.sharedViews : "")
                color: Colors.textSecondary
                font: Typography.caption
                wrapMode: Text.Wrap
            }
            ToolButton { visible: root.detail.pages > 1; text: "‹"; enabled: !root.busy && root.detail.page > 0; onClicked: root.page(root.detail.page - 1) }
            Label { visible: root.detail.pages > 1; text: (root.detail.page + 1) + " / " + root.detail.pages; color: Colors.textSecondary; font: Typography.caption }
            ToolButton { visible: root.detail.pages > 1; text: "›"; enabled: !root.busy && root.detail.page + 1 < root.detail.pages; onClicked: root.page(root.detail.page + 1) }
        }
        ListView {
            id: detailList
            objectName: root.ownerName + "CompletionDetailList"
            Layout.fillWidth: true
            Layout.fillHeight: true
            model: root.detail.rows || []
            clip: true
            spacing: 16
            reuseItems: true
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: AppScrollBar {}
            delegate: Column {
                required property var modelData
                required property int index
                width: ListView.view.width
                spacing: 6
                SelectableText {
                    objectName: index === 0 ? root.ownerName + "CompletionSyntaxes" : ""
                    width: parent.width
                    text: modelData.syntax
                    font: fontPalette.editorFont(14)
                    color: Colors.textPrimary
                    wrapMode: TextEdit.Wrap
                }
                SelectableText {
                    objectName: index === 0 ? root.ownerName + "CompletionViews" : ""
                    width: parent.width
                    visible: text.length > 0 && !root.sharedViews
                    text: (modelData.views || []).join(" / ")
                    color: Colors.textSecondary
                    font: Typography.caption
                    wrapMode: TextEdit.Wrap
                }
                SelectableText {
                    width: parent.width
                    visible: text.length > 0
                    text: (modelData.annotations || []).join("\n")
                    color: Colors.textSecondary
                    font: Typography.caption
                    wrapMode: TextEdit.Wrap
                }
                Rectangle { width: parent.width; height: 1; color: Colors.outlineVariant }
            }
        }
        Label {
            Layout.fillWidth: true
            visible: !root.busy && (root.detail.error || root.detail.total === 0)
            text: root.detail.error ? i18n.catalog["completion.failed"] : i18n.catalog["completion.no_match"]
            color: Colors.textSecondary
            wrapMode: Text.Wrap
        }
    }
    AppDialog {
        id: sourcesDialog
        objectName: root.ownerName + "CompletionSources"
        title: i18n.catalog["completion.sources"]
        height: Math.min(560, Overlay.overlay ? Overlay.overlay.height - 32 : 560)
        footer: DialogButtonBox {
            AppButton { text: i18n.catalog["common.close"]; DialogButtonBox.buttonRole: DialogButtonBox.RejectRole }
            onRejected: sourcesDialog.close()
        }
        contentItem: ColumnLayout {
            Label { Layout.fillWidth: true; text: i18n.catalog["completion.scope_note"]; color: Colors.textSecondary; font: Typography.caption; wrapMode: Text.Wrap }
            ListView {
                objectName: root.ownerName + "CompletionSourceList"
                Layout.fillWidth: true
                Layout.fillHeight: true
                model: root.referenceRows
                spacing: 16
                clip: true
                ScrollBar.vertical: AppScrollBar {}
                delegate: Column {
                    required property var modelData
                    width: ListView.view.width
                    spacing: 6
                    SelectableText { width: parent.width; text: modelData.scopes.join("\n"); wrapMode: TextEdit.Wrap; font: Typography.caption }
                    SelectableText { width: parent.width; text: modelData.syntaxes.join("\n"); wrapMode: TextEdit.Wrap; font: fontPalette.editorFont(12) }
                    ToolButton {
                        text: i18n.catalog["completion.open_source"] + " ↗"
                        onClicked: Qt.openUrlExternally(modelData.url)
                        AppToolTip { visible: parent.hovered; text: modelData.url }
                    }
                }
            }
        }
    }
}

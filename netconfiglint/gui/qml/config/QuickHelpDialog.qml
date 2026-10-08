import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import theme 1.0
import "../components"

AppDialog {
    id: root
    property var controller
    objectName: "quickHelpDialog"
    title: i18n.catalog["help.title"]
    height: Math.min(540, Overlay.overlay ? Overlay.overlay.height - 32 : 540)
    onAboutToShow: tabs.currentIndex = 0
    footer: DialogButtonBox {
        AppButton { text: i18n.catalog["common.close"]; DialogButtonBox.buttonRole: DialogButtonBox.RejectRole }
        onRejected: root.close()
    }
    contentItem: ColumnLayout {
        spacing: 12
        TabBar {
            id: tabs
            objectName: "quickHelpTabs"
            Layout.fillWidth: true
            TabButton { text: i18n.catalog["help.start"] }
            TabButton { text: i18n.catalog["help.shortcuts"] }
            TabButton { text: i18n.catalog["help.notes"] }
        }
        ScrollView {
            id: helpScroll
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            contentWidth: availableWidth
            ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
            ColumnLayout {
                width: helpScroll.availableWidth
                spacing: 16
                SelectableText {
                    Layout.fillWidth: true
                    visible: tabs.currentIndex === 0
                    text: i18n.catalog["help.steps"]
                    wrapMode: TextEdit.Wrap
                    font: Typography.body
                }
                SelectableText {
                    Layout.fillWidth: true
                    visible: tabs.currentIndex === 1
                    text: Qt.platform.os === "osx" ? i18n.catalog["help.shortcut_list"]
                        .replace("Ctrl+Z / Ctrl+Y", "⌘+Z / ⌘+Shift+Z")
                        .replace("Ctrl+Tab", "Control+Tab").replace(/Ctrl/g, "⌘")
                        : i18n.catalog["help.shortcut_list"]
                    wrapMode: TextEdit.Wrap
                    font: Typography.body
                }
                SelectableText {
                    objectName: "helpHistoryNotice"
                    Layout.fillWidth: true
                    visible: tabs.currentIndex === 2
                    text: i18n.catalog[root.controller.historyEnabled ? "history.notice." + root.controller.historyRetention : "history.disabled"]
                    wrapMode: TextEdit.Wrap
                }
                SelectableText {
                    Layout.fillWidth: true
                    visible: tabs.currentIndex === 2
                    text: i18n.catalog["help.scope"]
                    wrapMode: TextEdit.Wrap
                }
                AppButton {
                    objectName: "storageInfoButton"
                    visible: tabs.currentIndex === 2
                    text: i18n.catalog["storage.locations"]
                    onClicked: storageDialog.open()
                }
            }
        }
    }
    AppDialog {
        id: storageDialog
        objectName: "storageLocationsDialog"
        title: i18n.catalog["storage.locations"]
        footer: DialogButtonBox {
            AppButton { text: i18n.catalog["common.close"]; DialogButtonBox.buttonRole: DialogButtonBox.RejectRole }
            onRejected: storageDialog.close()
        }
        contentItem: SelectableText {
            objectName: "storageLocationsText"
            wrapMode: TextEdit.WrapAnywhere
            text: i18n.catalog["temporary.local_draft"] + "\n" + root.controller.temporaryPath
                + "\n\n" + i18n.catalog["settings.history"] + "\n" + root.controller.historyPath
        }
    }
}

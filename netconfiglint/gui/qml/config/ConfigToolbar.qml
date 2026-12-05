pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import theme 1.0
import "../components"
AppCard {
    id: root
    property var controller
    readonly property bool hasStartingView: controller && controller.mode === "snippet"
    readonly property bool compact: width < fullToolbarWidth
    readonly property real fullToolbarWidth: {
        var total = 0
        for (var control of toolbarFlow.children) {
            if (control === moreButton || (control === startingViewButton && !hasStartingView))
                continue
            total += (total > 0 ? toolbarFlow.spacing : 0) + control.width
        }
        return total
    }
    signal openRequested()
    signal exportRequested()
    signal commandQueryRequested()
    implicitWidth: 0
    implicitHeight: Math.max(40, toolbarFlow.implicitHeight)
    padding: 0
    color: "transparent"
    border.color: "transparent"
    function vendorOptions() {
        return controller.vendorOptions.map(function(option) {
            return { value: option.value, label: i18n.catalog["vendor." + option.value] || option.label }
        })
    }
    function vendorLabel() {
        var choices = vendorOptions()
        for (var i = 0; i < choices.length; ++i) if (choices[i].value === controller.vendor) return choices[i].label
        return controller.vendor
    }
    Flow {
        id: toolbarFlow
        width: root.width
        spacing: 8
        AppButton { objectName: "openButton"; implicitHeight: 40; font: Typography.body; text: i18n.catalog["toolbar.open"]; onClicked: root.openRequested() }
        AppButton { objectName: "newSourceButton"; implicitHeight: 40; text: i18n.catalog["file.new_action"]; onClicked: root.controller.requestAction("clear", "") }
        Rectangle {
            objectName: "sourceSaveActions"
            width: saveActions.implicitWidth
            height: 40
            radius: 20
            color: Colors.surfaceContainer
            Row {
                id: saveActions
                AppButton {
                    objectName: "saveConfigButton"
                    implicitHeight: 40
                    text: i18n.catalog["file.save"]
                    onClicked: root.controller.saveConfiguration()
                }
                Rectangle { width: 1; height: 20; anchors.verticalCenter: parent.verticalCenter; color: Colors.outline }
                AppButton {
                    objectName: "saveAsConfigButton"
                    implicitHeight: 40
                    text: i18n.catalog["file.save_as_short"]
                    onClicked: root.controller.saveAsRequested("configuration")
                }
            }
        }
        AppButton { objectName: "exportButton"; implicitHeight: 40; font: Typography.body; text: i18n.catalog["toolbar.export"]; enabled: root.controller.sourceText.trim().length > 0; onClicked: root.exportRequested() }
        AppButton {
            objectName: "commandQueryButton"
            implicitHeight: 40
            text: i18n.catalog["completion.query"]
            onClicked: root.commandQueryRequested()
            AppToolTip { visible: parent.hovered; text: Qt.platform.os === "osx" ? i18n.catalog["completion.query_shortcut"].replace(/Ctrl/g, "⌘") : i18n.catalog["completion.query_shortcut"] }
        }
        SelectionField {
            objectName: "modeSelectionField"
            visible: !root.compact
            implicitHeight: 40
            font: Typography.body
            label: i18n.catalog["toolbar.mode"]
            valueText: i18n.catalog["mode." + root.controller.mode]
            onClicked: modeDialog.open()
        }
        SelectionField {
            objectName: "vendorSelectionField"
            visible: !root.compact
            implicitHeight: 40
            font: Typography.body
            label: i18n.catalog["toolbar.vendor"]
            valueText: root.vendorLabel()
            onClicked: vendorDialog.open()
        }
        AppButton {
            objectName: "completionButton"
            visible: !root.compact
            implicitHeight: 40
            font: Typography.body
            text: i18n.catalog["completion.title"] + ": " + (commandCompletion.automatic
                  ? i18n.catalog["vendor.auto"] : commandCompletion.selectedVendors.join(" + "))
            onClicked: completionDialog.open()
        }
        AppButton {
            id: startingViewButton
            objectName: "initialViewField"
            visible: root.hasStartingView
            implicitHeight: 40
            text: i18n.catalog[root.controller.initialView ? "view.context_configured" : "view.context"]
            onClicked: contextDialog.open()
        }
        AppButton {
            objectName: "quickHelpButton"
            implicitHeight: 40
            text: i18n.catalog["help.title"]
            onClicked: quickHelp.open()
        }
        AppButton {
            id: moreButton
            objectName: "toolbarMoreButton"
            visible: root.compact
            implicitHeight: 40
            text: i18n.catalog["toolbar.analysis_settings"]
            onClicked: moreMenu.open()
            AppMenu {
                id: moreMenu
                objectName: "analysisSettingsMenu"
                y: moreButton.height + 6
                width: Math.min(360, root.Window.width - 40)
                AppMenuItem { objectName: "compactModeButton"; text: i18n.catalog["toolbar.mode"] + ": " + i18n.catalog["mode." + root.controller.mode]; onTriggered: modeDialog.open() }
                AppMenuItem { objectName: "compactVendorButton"; text: i18n.catalog["toolbar.vendor"] + ": " + root.vendorLabel(); onTriggered: vendorDialog.open() }
                AppMenuItem { objectName: "compactCompletionButton"; text: i18n.catalog["completion.title"] + ": " + (commandCompletion.automatic ? i18n.catalog["vendor.auto"] : commandCompletion.selectedVendors.join(" + ")); onTriggered: completionDialog.open() }
            }
        }
        AppButton {
            id: panelsButton
            objectName: "panelsButton"
            implicitHeight: 40
            font: Typography.body
            text: i18n.catalog["panels.show"]
            onClicked: panelsMenu.open()
            AppMenu {
                id: panelsMenu
                y: panelsButton.height + 6
                width: 240
                Repeater {
                    model: ["diagnostics", "temporary"]
                    delegate: MenuItem {
                        required property string modelData
                        objectName: "panelToggle-" + modelData
                        text: i18n.catalog["panel." + modelData]
                        checkable: true
                        checked: preferences.values.panels.indexOf(modelData) >= 0
                        onTriggered: {
                            var visiblePanels = preferences.values.panels.slice()
                            var index = visiblePanels.indexOf(modelData)
                            if (index >= 0) visiblePanels.splice(index, 1)
                            else visiblePanels.push(modelData)
                            preferences.setValue("panels", visiblePanels)
                        }
                    }
                }
                MenuSeparator {}
                MenuItem { objectName: "resetLayoutButton"; text: i18n.catalog["panels.reset_layout"]; onTriggered: preferences.resetWorkspaceLayout() }
            }
        }
    }
    QuickHelpDialog { id: quickHelp; controller: root.controller }
    SelectionDialog {
        id: modeDialog
        objectName: "modeSelectionDialog"
        optionObjectPrefix: "modeOption-"
        title: i18n.catalog["mode.choose"]
        selectedValue: root.controller.mode
        options: [
            { label: i18n.catalog["mode.snippet"], value: "snippet", description: i18n.catalog["mode.snippet.detail"] },
            { label: i18n.catalog["mode.message"], value: "message", description: i18n.catalog["mode.message.detail"] },
            { label: i18n.catalog["mode.view"], value: "view", description: i18n.catalog["mode.view.detail"] },
            { label: i18n.catalog["mode.full"], value: "full", description: i18n.catalog["mode.full.detail"] },
        ]
        onValueSelected: value => root.controller.mode = value
    }
    SelectionDialog {
        id: vendorDialog
        objectName: "vendorSelectionDialog"
        optionObjectPrefix: "vendorOption-"
        title: i18n.catalog["vendor.choose"]
        selectedValue: root.controller.vendor
        options: root.vendorOptions()
        onValueSelected: value => root.controller.vendor = value
    }
    AppDialog {
        id: contextDialog
        objectName: "contextDialog"
        title: i18n.catalog["view.context"]
        onAboutToShow: contextInput.text = root.controller.initialView
        contentItem: ColumnLayout {
            Label { Layout.fillWidth: true; text: i18n.catalog["view.help"]; wrapMode: Text.Wrap; font: Typography.body; color: Colors.textSecondary }
            AppTextField { id: contextInput; objectName: "contextInput"; Layout.fillWidth: true; placeholderText: i18n.catalog["view.input"]; maximumLength: 160 }
            RowLayout {
                AppButton { objectName: "clearInitialViewButton"; text: i18n.catalog["view.system"]; onClicked: contextInput.clear() }
                Item { Layout.fillWidth: true }
                AppButton { objectName: "applyInitialViewButton"; text: i18n.catalog["common.done"]; onClicked: { root.controller.initialView = contextInput.text; contextDialog.close() } }
            }
        }
    }
    AppDialog {
        id: completionDialog
        objectName: "completionDialog"
        title: i18n.catalog["completion.title"]
        contentItem: ColumnLayout {
            spacing: 12
            Label {
                Layout.fillWidth: true
                text: i18n.catalog["completion.help"]
                wrapMode: Text.Wrap
                color: Colors.textSecondary
                font: Typography.body
            }
            RadioButton {
                objectName: "completionOption-auto"
                text: i18n.catalog["vendor.auto"]
                checked: commandCompletion.automatic
                onClicked: commandCompletion.toggleVendor("auto")
            }
            Repeater {
                model: root.controller.vendorOptions.filter(option => option.value !== "auto")
                delegate: CheckBox {
                    required property var modelData
                    objectName: "completionOption-" + modelData.value
                    text: modelData.label
                    checked: commandCompletion.selectedVendors.indexOf(modelData.value) >= 0
                    onClicked: commandCompletion.toggleVendor(modelData.value)
                }
            }
            AppButton {
                Layout.alignment: Qt.AlignRight
                text: i18n.catalog["common.close"]
                onClicked: completionDialog.close()
            }
        }
    }
}

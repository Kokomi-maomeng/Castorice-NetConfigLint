import QtQuick
import QtQuick.Controls
import QtQuick.Templates as T
import theme 1.0

T.TextField {
    id: control
    ContextMenu.menu: TextEditMenu { editor: control }
    color: Colors.textPrimary
    placeholderTextColor: Colors.textSecondary
    selectionColor: Colors.primaryContainer
    selectedTextColor: Colors.textPrimary
    font: Typography.body
    renderType: Text.QtRendering
    implicitHeight: Math.max(44, contentHeight + topPadding + bottomPadding)
    implicitWidth: 240
    selectByMouse: true
    leftPadding: Spacing.sm
    rightPadding: Spacing.sm
    topPadding: 10
    bottomPadding: 10
    Text {
        objectName: control.objectName + "Placeholder"
        x: control.leftPadding
        y: control.topPadding
        width: Math.max(0, control.width - control.leftPadding - control.rightPadding)
        height: Math.max(0, control.height - control.topPadding - control.bottomPadding)
        visible: control.length === 0 && !control.inputMethodComposing && control.preeditText.length === 0
        text: control.placeholderText
        textFormat: Text.PlainText
        font: control.font
        color: control.placeholderTextColor
        renderType: Text.QtRendering
        verticalAlignment: Text.AlignVCenter
        elide: Text.ElideRight
    }
    background: Rectangle {
        color: Colors.surfaceContainer
        border.color: control.activeFocus ? Colors.primary : Colors.outlineVariant
        border.width: control.activeFocus ? 2 : 1
        radius: Spacing.radiusMedium
        Behavior on border.color { ColorAnimation { duration: Theme.motionShort } }
    }
}

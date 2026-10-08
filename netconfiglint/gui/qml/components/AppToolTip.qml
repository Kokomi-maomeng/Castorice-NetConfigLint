import QtQuick
import QtQuick.Controls
import theme 1.0

ToolTip {
    id: control
    delay: 450
    padding: 8
    visible: false
    popupType: Popup.Item
    implicitWidth: Math.min(420, (Overlay.overlay ? Overlay.overlay.width - 32 : 420), contentItem.implicitWidth + leftPadding + rightPadding)
    font: Typography.caption
    contentItem: Text {
        text: control.text
        font: control.font
        color: Colors.textPrimary
        renderType: Text.QtRendering
        textFormat: Text.PlainText
        wrapMode: Text.WrapAnywhere
    }
    background: Rectangle {
        radius: 10
        color: Colors.surfaceContainerHighest
        border.color: Colors.outlineVariant
    }
}

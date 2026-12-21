import QtQuick 2
import QtQuick.Window 2
import QtQuick.Controls 1

// Sensus file-browser / export-to-USB utility UI.
// Context properties (set in main.cpp): fileBrowser, usbExporter, httpServer.
// Canvas: SpaApplicationArea is a fixed 768x1024 root; the shell bridge makes it
// fullscreen (requestFullscreenView).

Rectangle {
    id: root
    width: 768
    height: 1024
    color: "#141414"

    // ---- header: current path + Up ----
    Rectangle {
        id: header
        width: parent.width
        height: 72
        color: "#1f1f1f"

        Text {
            id: pathLabel
            anchors {
                left: parent.left; right: upBtn.left
                verticalCenter: parent.verticalCenter
                leftMargin: 16; rightMargin: 8
            }
            text: fileBrowser.currentPath
            color: "#ffffff"
            font.pixelSize: 22
            elide: Text.ElideMiddle
        }
        Button {
            id: upBtn
            anchors { right: parent.right; verticalCenter: parent.verticalCenter; rightMargin: 12 }
            text: "Up"
            onClicked: fileBrowser.goUp()
        }
    }

    // ---- drive / mount selector ----
    Rectangle {
        id: driveBar
        anchors { top: header.bottom; left: parent.left; right: parent.right }
        height: 60
        color: "#181818"

        Text {
            id: driveLabel
            anchors { left: parent.left; verticalCenter: parent.verticalCenter; leftMargin: 12 }
            text: "Go to:"
            color: "#8a8a8a"
            font.pixelSize: 18
        }
        Flow {
            anchors {
                left: driveLabel.right; right: parent.right
                verticalCenter: parent.verticalCenter
                leftMargin: 8; rightMargin: 8
            }
            spacing: 8
            Repeater {
                model: fileBrowser.drives
                delegate: Button {
                    width: 120
                    text: modelData
                    onClicked: fileBrowser.setPath(modelData)
                }
            }
        }
    }

    // ---- file list ----
    ListView {
        id: fileList
        anchors {
            top: driveBar.bottom; left: parent.left; right: parent.right; bottom: footer.top
            topMargin: 8; leftMargin: 8; rightMargin: 8; bottomMargin: 8
        }
        model: fileBrowser
        clip: true

        delegate: Rectangle {
            width: fileList.width
            height: 58
            color: index % 2 === 0 ? "#1a1a1a" : "#212121"

            Row {
                anchors { fill: parent; leftMargin: 8; rightMargin: 8 }
                spacing: 12

                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    text: model.isDir ? "\u2589" : "\u2591"
                    color: model.isDir ? "#4fc3f7" : "#9e9e9e"
                    font.pixelSize: 20
                }
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    width: 430
                    text: model.name
                    color: "#ffffff"
                    font.pixelSize: 22
                    elide: Text.ElideRight
                    MouseArea {
                        anchors.fill: parent
                        onClicked: if (model.isDir) fileBrowser.enter(model.name)
                    }
                }
                Text {
                    anchors.verticalCenter: parent.verticalCenter
                    width: 90
                    text: model.isDir ? (model.isWritable ? "w" : "ro") : model.sizeText
                    color: "#8a8a8a"
                    font.pixelSize: 16
                }
                CheckBox {
                    anchors.verticalCenter: parent.verticalCenter
                    visible: !model.isDir
                    checked: model.selected
                    onClicked: fileBrowser.setSelected(index, checked)
                }
            }
        }
    }

    // ---- footer: export target + export button + status ----
    Rectangle {
        id: footer
        anchors { bottom: parent.bottom; left: parent.left; right: parent.right }
        height: 110
        color: "#1f1f1f"

        Text {
            id: targetLabel
            anchors {
                left: parent.left; verticalCenter: targetBox.verticalCenter; leftMargin: 12
            }
            text: "Export to:"
            color: "#8a8a8a"
            font.pixelSize: 16
        }
        ComboBox {
            id: targetBox
            anchors {
                left: targetLabel.right; top: parent.top; topMargin: 10
                leftMargin: 8; right: parent.right; rightMargin: 12
            }
            model: usbExporter.candidateTargets()
        }
        Button {
            id: exportBtn
            anchors {
                right: parent.right; bottom: parent.bottom; rightMargin: 12; bottomMargin: 10
            }
            height: 52
            text: "Export selected"
            onClicked: usbExporter.exportFiles(fileBrowser.selectedPaths(), targetBox.currentText)
        }
        Text {
            id: statusText
            anchors {
                left: parent.left; right: exportBtn.left; bottom: parent.bottom
                leftMargin: 12; rightMargin: 12; bottomMargin: 20
            }
            text: usbExporter.lastResult
            color: "#9cdcfe"
            font.pixelSize: 15
            elide: Text.ElideRight
        }
    }
}
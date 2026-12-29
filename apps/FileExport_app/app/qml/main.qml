import QtQuick 2
import QtQuick.Window 2

Rectangle {
    id: root
    width: 768
    height: 1024
    color: background

    property color background: "#0b1220"
    property color card:       "#162233"
    property color accent:     "#2dd4bf"
    property color ink:        "#f8fafc"
    property color muted:      "#94a3b8"
    property int touchHeight:  64
    property int cardRadius:   18
    property int page: 0

    // Header: title, current path and the large Up target.
    Rectangle {
        x: 0; y: 0; width: 768; height: 96
        color: root.card
        Text {
            x: 360; y: 16; width: 240; height: 64
            text: "File Export"
            color: root.ink
            font.pixelSize: 18
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
        }
        Text {
            x: 16; y: 72; width: 580; height: 20
            text: fileBrowser.currentPath
            color: root.muted
            font.pixelSize: 18
            elide: Text.ElideMiddle
        }
        Rectangle {
            x: 624; y: 16; width: 128; height: 64
            color: root.card; radius: root.cardRadius
            border.color: root.accent; border.width: 2
            Text {
                anchors.fill: parent
                text: "Up"
                color: root.accent
                font.pixelSize: 18
                horizontalAlignment: Text.AlignHCenter
                verticalAlignment: Text.AlignVCenter
            }
            MouseArea {
                anchors.fill: parent
                onClicked: fileBrowser.goUp()
            }
        }
    }

    // Two large-touch page tabs.
    Rectangle {
        x: 16; y: 16; width: 160; height: 64
        color: root.card; radius: root.cardRadius
        border.color: root.accent; border.width: 2
        Text {
            anchors.fill: parent
            text: "Files"
            color: root.accent
            font.pixelSize: 18
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
        }
        MouseArea {
            anchors.fill: parent
            onClicked: root.page = 0
        }
    }
    Rectangle {
        x: 184; y: 16; width: 160; height: 64
        color: root.card; radius: root.cardRadius
        border.color: root.accent; border.width: 2
        Text {
            anchors.fill: parent
            text: "HTTP"
            color: root.accent
            font.pixelSize: 18
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
        }
        MouseArea {
            anchors.fill: parent
            onClicked: root.page = 1
        }
    }

    // Drive cards remain available on both pages.
    Rectangle {
        x: 0; y: 104; width: 768; height: 80
        color: root.card
        Flow {
            x: 16; y: 8; width: 736; height: 64
            spacing: 4
            clip: true
            Repeater {
                model: fileBrowser.drives
                delegate: Rectangle {
                    width: 144; height: 64
                    color: root.background; radius: root.cardRadius
                    border.color: root.muted; border.width: 2
                    Text {
                        anchors.fill: parent
                        text: modelData
                        color: root.ink
                        font.pixelSize: 18
                        elide: Text.ElideMiddle
                        horizontalAlignment: Text.AlignHCenter
                        verticalAlignment: Text.AlignVCenter
                    }
                    MouseArea {
                        anchors.fill: parent
                        onClicked: fileBrowser.setPath(modelData)
                    }
                }
            }
        }
    }

    // Files page.
    Item {
        id: filesPage
        x: 0; y: 0; width: 768; height: 1024
        visible: root.page === 0

        ListView {
            id: fileList
            x: 16; y: 184; width: 736; height: 360
            visible: filesPage.visible
            model: fileBrowser
            clip: true
            spacing: 4

            delegate: Rectangle {
                width: fileList.width
                height: 72
                color: root.background

                Rectangle {
                    x: 8; y: 4; width: parent.width - 16; height: 64
                    color: root.card; radius: root.cardRadius
                    Text {
                        x: 8; y: 4; width: 540; height: 40
                        text: model.name
                        color: root.ink
                        font.pixelSize: 18
                        elide: Text.ElideRight
                        MouseArea {
                            anchors.fill: parent
                            onClicked: if (model.isDir) fileBrowser.enter(model.name)
                        }
                    }
                    Text {
                        x: 8; y: 44; width: 540; height: 20
                        text: model.path
                        color: root.muted
                        font.pixelSize: 12
                        elide: Text.ElideMiddle
                    }
                    Text {
                        x: 552; y: 4; width: 104; height: 40
                        text: model.isDir ? (model.isWritable ? "writable" : "read only") : model.sizeText
                        color: root.muted
                        font.pixelSize: 18
                        elide: Text.ElideRight
                    }
                    Rectangle {
                        x: 664; y: 8; width: 48; height: 48
                        visible: !model.isDir
                        color: model.selected ? root.accent : root.muted
                        radius: root.cardRadius
                        MouseArea {
                            anchors.fill: parent
                            onClicked: fileBrowser.setSelected(index, !model.selected)
                        }
                    }
                }
                Rectangle {
                    x: 8; y: 70; width: parent.width - 16; height: 2
                    color: root.muted
                }
            }
        }

        Rectangle {
            x: 16; y: 552; width: 736; height: 24
            color: root.card
            Text {
                anchors.fill: parent
                text: fileBrowser.status
                color: root.muted
                font.pixelSize: 18
                elide: Text.ElideRight
            }
        }

        Rectangle {
            x: 16; y: 560; width: 480; height: 64
            color: root.card; radius: root.cardRadius
            TextInput {
                id: targetInput
                x: 8; y: 8; width: 464; height: 48
                color: root.ink
                font.pixelSize: 18
                clip: true
                Component.onCompleted: targetInput.text = usbExporter.usbPath
            }
        }
        Rectangle {
            x: 520; y: 568; width: 192; height: 64
            visible: filesPage.visible && fileBrowser.selectedPaths().length > 0
            color: root.accent; radius: root.cardRadius
            Text {
                anchors.fill: parent
                text: "Export"
                color: root.background
                font.pixelSize: 18
                horizontalAlignment: Text.AlignHCenter
                verticalAlignment: Text.AlignVCenter
            }
            MouseArea {
                anchors.fill: parent
                onClicked: {
                    if (fileBrowser.selectedPaths().length > 0)
                        usbExporter.exportFiles(fileBrowser.selectedPaths(), targetInput.text)
                }
            }
        }
        Rectangle {
            x: 520; y: 640; width: 192; height: 64
            visible: filesPage.visible && usbExporter.busy
            color: root.muted; radius: root.cardRadius
            Text {
                anchors.fill: parent
                text: "Cancel"
                color: root.background
                font.pixelSize: 18
                horizontalAlignment: Text.AlignHCenter
                verticalAlignment: Text.AlignVCenter
            }
            MouseArea {
                anchors.fill: parent
                onClicked: usbExporter.cancelExport()
            }
        }
        Rectangle {
            x: 24; y: 640; width: 480; height: 24
            color: root.card
            Rectangle {
                x: 0; y: 0; height: 24
                width: Math.max(0, Math.min(480, usbExporter.progress * 4.8))
                color: root.accent
            }
        }
        Text {
            x: 24; y: 672; width: 688; height: 48
            visible: filesPage.visible
            text: usbExporter.lastResult
            color: root.ink
            font.pixelSize: 18
            clip: true
        }
    }

    // HTTP page.
    Item {
        id: httpPage
        x: 0; y: 0; width: 768; height: 1024
        visible: root.page === 1

        Rectangle {
            x: 16; y: 176; width: 336; height: 64
            color: root.card; radius: root.cardRadius
            TextInput {
                id: portInput
                x: 8; y: 8; width: 320; height: 48
                text: "8080"
                color: root.ink
                font.pixelSize: 18
                clip: true
            }
        }
        Rectangle {
            x: 360; y: 184; width: 160; height: 64
            visible: httpPage.visible
            color: root.accent; radius: root.cardRadius
            Text {
                anchors.fill: parent
                text: "Start"
                color: root.background
                font.pixelSize: 18
                horizontalAlignment: Text.AlignHCenter
                verticalAlignment: Text.AlignVCenter
            }
            MouseArea {
                anchors.fill: parent
                onClicked: httpServer.start(parseInt(portInput.text))
            }
        }
        Rectangle {
            x: 536; y: 184; width: 160; height: 64
            visible: httpPage.visible
            color: root.muted; radius: root.cardRadius
            Text {
                anchors.fill: parent
                text: "Stop"
                color: root.background
                font.pixelSize: 18
                horizontalAlignment: Text.AlignHCenter
                verticalAlignment: Text.AlignVCenter
            }
            MouseArea {
                anchors.fill: parent
                onClicked: httpServer.stop()
            }
        }
        Rectangle {
            x: 24; y: 256; width: 320; height: 64
            visible: httpPage.visible
            color: root.accent; radius: root.cardRadius
            Text {
                anchors.fill: parent
                text: "Apply firewall"
                color: root.background
                font.pixelSize: 18
                horizontalAlignment: Text.AlignHCenter
                verticalAlignment: Text.AlignVCenter
            }
            MouseArea {
                anchors.fill: parent
                onClicked: firewall.apply(httpServer.port)
            }
        }
        Text {
            x: 24; y: 328; width: 688; height: 320
            visible: httpPage.visible
            text: "port: " + httpServer.port +
                  "\nroot: " + httpServer.root +
                  "\nrunning: " + httpServer.running +
                  "\nlastError: " + httpServer.lastError +
                  "\nclientCount: " + httpServer.clientCount +
                  "\nlastRequest: " + httpServer.lastRequest +
                  "\n" + firewall.status
            color: root.ink
            font.pixelSize: 18
            clip: true
        }
    }
}
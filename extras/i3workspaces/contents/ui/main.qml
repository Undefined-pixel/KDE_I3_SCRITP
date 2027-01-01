// Workspaces wie in der i3-Leiste: Zahl plus Symbole der laufenden Programme.
// Leere Workspaces sind ausgeblendet, außer sie sind gerade auf einem Monitor zu sehen.
pragma ComponentBehavior: Bound

import QtQuick
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.components as PlasmaComponents
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.plasmoid
import org.kde.plasma.workspace.dbus as DBus
import org.kde.taskmanager as TaskManager

PlasmoidItem {
    id: root

    // Farben aus der i3-Config
    readonly property color focusedColor: "#5294e2"
    readonly property color otherScreenColor: "#8b8b8b"

    // Workspace auf dem Monitor dieser Leiste und auf allen anderen Monitoren
    property var hereId
    property var elsewhereIds: []

    function updateCurrent() {
        const here = Screen.name;
        const others = [];
        for (const screen of Qt.application.screens) {
            if (screen.name !== here) {
                others.push(desktops.currentDesktopByScreenName(screen.name));
            }
        }
        hereId = here ? desktops.currentDesktopByScreenName(here) : desktops.currentDesktop;
        elsewhereIds = others;
    }

    // Kürzel aus dem KWin-Script i3split, siehe setup_kde.py
    function runShortcut(name) {
        DBus.SessionBus.asyncCall({
            service: "org.kde.kglobalaccel",
            path: "/component/kwin",
            iface: "org.kde.kglobalaccel.Component",
            member: "invokeShortcut",
            arguments: [new DBus.string(name)],
        });
    }

    preferredRepresentation: fullRepresentation
    Component.onCompleted: updateCurrent()

    TaskManager.VirtualDesktopInfo {
        id: desktops
        onCurrentDesktopChanged: root.updateCurrent()
        onCurrentDesktopForScreenChanged: root.updateCurrent()
        onDesktopIdsChanged: root.updateCurrent()
    }

    TaskManager.ActivityInfo {
        id: activities
    }

    fullRepresentation: Item {
        Layout.minimumWidth: row.implicitWidth
        Layout.preferredWidth: row.implicitWidth
        Layout.maximumWidth: row.implicitWidth
        Layout.minimumHeight: Kirigami.Units.iconSizes.small
        Layout.fillHeight: true

        Screen.onNameChanged: root.updateCurrent()

        WheelHandler {
            acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad
            property real turned: 0
            onWheel: event => {
                turned += event.angleDelta.y;
                if (Math.abs(turned) >= 120) {
                    root.runShortcut(turned > 0 ? "I3WorkspacePrev" : "I3WorkspaceNext");
                    turned = 0;
                }
            }
        }

        Row {
            id: row
            height: parent.height
            spacing: 2

            Repeater {
                model: desktops.desktopIds

                Rectangle {
                    id: workspace

                    required property int index
                    required property var modelData
                    readonly property bool isHere: modelData === root.hereId
                    readonly property bool isElsewhere: root.elsewhereIds.includes(modelData)
                    readonly property string name: desktops.desktopNames[index] ?? String(index + 1)

                    visible: isHere || isElsewhere || tasks.count > 0
                    height: row.height
                    width: content.implicitWidth + 2 * Kirigami.Units.smallSpacing + 4
                    radius: 3
                    color: isHere ? root.focusedColor
                        : area.containsMouse ? Qt.alpha(Kirigami.Theme.textColor, 0.15)
                        : "transparent"
                    border.width: isElsewhere && !isHere ? 1 : 0
                    border.color: root.otherScreenColor

                    TaskManager.TasksModel {
                        id: tasks
                        virtualDesktop: workspace.modelData
                        filterByVirtualDesktop: true
                        activity: activities.currentActivity
                        filterByActivity: true
                        // Jedes Programm nur einmal zeigen
                        groupMode: TaskManager.TasksModel.GroupApplications
                        sortMode: TaskManager.TasksModel.SortAlpha
                    }

                    MouseArea {
                        id: area
                        anchors.fill: parent
                        hoverEnabled: true
                        onClicked: root.runShortcut("I3Workspace " + workspace.name)
                    }

                    Row {
                        id: content
                        anchors.centerIn: parent
                        spacing: Kirigami.Units.smallSpacing

                        PlasmaComponents.Label {
                            anchors.verticalCenter: parent.verticalCenter
                            text: workspace.name
                            textFormat: Text.PlainText
                            font.bold: true
                            color: workspace.isHere ? "white" : Kirigami.Theme.textColor
                        }

                        Repeater {
                            model: tasks

                            Kirigami.Icon {
                                id: icon

                                required property int index
                                required property var model

                                anchors.verticalCenter: parent.verticalCenter
                                width: Math.min(Kirigami.Units.iconSizes.smallMedium, workspace.height - 6)
                                height: width
                                source: model.decoration
                                opacity: model.IsMinimized ? 0.5 : 1

                                MouseArea {
                                    anchors.fill: parent
                                    onClicked: tasks.requestActivate(icon.model.IsGroupParent
                                        ? tasks.makeModelIndex(icon.index, 0)
                                        : tasks.makeModelIndex(icon.index))
                                }

                                PlasmaCore.ToolTipArea {
                                    anchors.fill: parent
                                    mainText: icon.model.AppName ?? ""
                                    subText: icon.model.IsGroupParent
                                        ? icon.model.ChildCount + " Fenster"
                                        : icon.model.display ?? ""
                                    textFormat: Text.PlainText
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}

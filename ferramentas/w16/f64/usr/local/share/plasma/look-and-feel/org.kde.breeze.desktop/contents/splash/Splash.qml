// pouOS — écran de chargement de la session (ksplashqml).
// Remplace la phase « écran noir et curseur » par le logo et une animation.
// Uniquement QtQuick : fonctionne aussi avec le moteur 2D logiciel.
import QtQuick

Rectangle {
    id: racine
    color: "#12141C"
    property int stage

    onStageChanged: barre.width = Math.min(1, stage / 6) * fond.width

    Image {
        id: logo
        source: "images/pou.png"
        width: 120; height: 100
        anchors.centerIn: parent
        anchors.verticalCenterOffset: -50
        smooth: true
        SequentialAnimation on opacity {
            loops: Animation.Infinite
            NumberAnimation { from: 1.0; to: 0.45; duration: 900; easing.type: Easing.InOutQuad }
            NumberAnimation { from: 0.45; to: 1.0; duration: 900; easing.type: Easing.InOutQuad }
        }
    }

    Rectangle {
        id: fond
        width: 220; height: 4; radius: 2
        color: "#2A2E3C"
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.top: logo.bottom
        anchors.topMargin: 40
        Rectangle {
            id: barre
            height: parent.height; radius: 2
            width: parent.width * 0.08
            color: "#5A64D8"
            Behavior on width { NumberAnimation { duration: 500; easing.type: Easing.OutCubic } }
        }
    }
}

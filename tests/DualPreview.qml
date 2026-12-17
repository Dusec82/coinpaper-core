import QtQuick

// Two live Stage instances in one capture, without desktop or personal data.
Row {
    width: 3072
    height: 864
    Preview { objectName: "leftDisplay"; motion: false }
    Preview { objectName: "rightDisplay"; motion: false }
}

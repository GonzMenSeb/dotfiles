from generate.launcher import qml_literal


def singleton(name: str, values: dict) -> str:
    lines = ["pragma Singleton", "import QtQuick", "", "QtObject {", f'    objectName: "{name}"']
    for key in sorted(values):
        kind, literal = qml_literal(values[key])
        lines.append(f"    readonly property {kind} {key}: {literal}")
    return "\n".join([*lines, "}", ""])

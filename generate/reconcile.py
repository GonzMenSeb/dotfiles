import argparse
import json
import sys
from pathlib import Path

from generate.bar import TRAY

IMAGE_PLUGIN = "org.kde.image"
GENERAL = "General"

DUMP_SCRIPT = """\
function rectangle(g) {
  return {x: g.x, y: g.y, width: g.width, height: g.height};
}
function generalOf(widget) {
  widget.currentConfigGroup = ["General"];
  var general = {};
  var keys = widget.configKeys;
  for (var i = 0; i < keys.length; ++i) {
    general[keys[i]] = String(widget.readConfig(keys[i], ""));
  }
  return general;
}
function widgetOf(widget) {
  var geometry = widget.geometry;
  return {id: widget.id, type: widget.type, index: widget.index,
          geometry: geometry ? rectangle(geometry) : null, general: generalOf(widget)};
}
function panelOf(panel) {
  var widgets = [];
  var found = panel.widgets();
  for (var i = 0; i < found.length; ++i) {
    widgets.push(widgetOf(found[i]));
  }
  widgets.sort(function (a, b) { return a.index - b.index; });
  return {id: panel.id, screen: panel.screen, location: panel.location, height: panel.height,
          hiding: panel.hiding, floating: panel.floating, floatingApplets: panel.floatingApplets,
          opacity: panel.opacity, lengthMode: panel.lengthMode, widgets: widgets};
}
function desktopOf(desktop) {
  desktop.currentConfigGroup = ["Wallpaper", "org.kde.image", "General"];
  var image = String(desktop.readConfig("Image", ""));
  desktop.currentConfigGroup = [];
  var screen = desktop.screen >= 0 ? desktop.screen : Number(desktop.readConfig("lastScreen", -1));
  return {id: desktop.id, screen: screen, wallpaperPlugin: desktop.wallpaperPlugin, image: image};
}
var screenList = [];
for (var s = 0; s < screenCount; ++s) {
  var geometry = screenGeometry(s);
  screenList.push({index: s, x: geometry.x, y: geometry.y, width: geometry.width, height: geometry.height});
}
var desktopList = [];
var foundDesktops = desktops();
for (var d = 0; d < foundDesktops.length; ++d) {
  desktopList.push(desktopOf(foundDesktops[d]));
}
var foundPanels = panels();
var settled = screenCount > 0;
for (var p = 0; p < foundPanels.length; ++p) {
  settled = settled && Math.max(foundPanels[p].screen, 0) < screenCount;
}
if (settled) {
  var panelList = [];
  for (var q = 0; q < foundPanels.length; ++q) {
    panelList.push(panelOf(foundPanels[q]));
  }
  var knownList = [];
  var types = knownWidgetTypes;
  for (var k = 0; k < types.length; ++k) {
    knownList.push(String(types[k]));
  }
  print(JSON.stringify({screens: screenList, desktops: desktopList, panels: panelList, known: knownList}));
}
"""


def ready(state):
    screens = {screen["index"] for screen in state["screens"]}
    return bool(screens) and screens <= {desktop["screen"] for desktop in state["desktops"]}


def config_text(value):
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (list, tuple)):
        return ",".join(config_text(item) for item in value)
    return str(value)


def ordered(panel):
    return sorted(panel["widgets"], key=lambda widget: widget["index"])


def usable_slots(screen, known, missing):
    slots = []
    for slot in screen["slots"]:
        if slot["plugin"] not in known:
            if slot["plugin"] not in missing:
                missing.append(slot["plugin"])
            continue
        config = {**slot["config"], **screen["tray"]} if slot["plugin"] == TRAY else slot["config"]
        slots.append({"plugin": slot["plugin"], "config": config})
    return slots


def claim_panels(panels, wanted):
    claims = {}
    for index, slots in wanted.items():
        plugins = [slot["plugin"] for slot in slots]
        candidates = [panel for panel in panels
                      if panel["screen"] == index and panel["location"] == "top" and panel["id"] not in claims.values()]
        if candidates:
            best = min(candidates, key=lambda panel: ([w["type"] for w in ordered(panel)] != plugins, panel["id"]))
            claims[index] = best["id"]
    return claims


def widget_ops(panel, slots):
    live = ordered(panel)
    if [widget["type"] for widget in live] != [slot["plugin"] for slot in slots]:
        return [{"op": "rebuild_widgets", "panel": panel["id"], "remove": [widget["id"] for widget in live], "slots": slots}]
    return [{"op": "write_config", "panel": panel["id"], "widget": widget["id"], "widget_type": slot["plugin"],
             "group": GENERAL, "key": key, "value": value}
            for widget, slot in zip(live, slots)
            for key, value in slot["config"].items()
            if widget["general"].get(key) != config_text(value)]


def wallpaper_ops(state, screen):
    image = screen.get("wallpaper")
    if not image:
        return []
    return [{"op": "set_wallpaper", "desktop_id": desktop["id"], "image": image}
            for desktop in sorted(state["desktops"], key=lambda desktop: desktop["id"])
            if desktop["screen"] == screen["index"] and (desktop["wallpaperPlugin"], desktop["image"]) != (IMAGE_PLUGIN, image)]


def plan(state, desired):
    known, missing = set(state["known"]), []
    wanted = {screen["index"]: usable_slots(screen, known, missing) for screen in desired["screens"]}
    claims = claim_panels(state["panels"], wanted)
    claimed = {panel["id"]: panel for panel in state["panels"] if panel["id"] in claims.values()}
    ops = [{"op": "remove_panel", "panel": panel["id"]}
           for panel in sorted(state["panels"], key=lambda panel: panel["id"]) if panel["id"] not in claimed]
    screen_count = len(state["screens"])
    for screen in desired["screens"]:
        index = screen["index"]
        if index not in claims:
            ref = f"new{index}"
            away = (index + 1) % screen_count if screen_count > 1 else None
            ops.append({"op": "create_panel", "panel": ref, "screen": index, "away": away})
            ops += [{"op": "set_panel", "panel": ref, "prop": prop, "value": value} for prop, value in screen["panel"].items()]
            ops.append({"op": "rebuild_widgets", "panel": ref, "remove": [], "slots": wanted[index]})
        else:
            panel = claimed[claims[index]]
            ops += [{"op": "set_panel", "panel": panel["id"], "prop": prop, "value": value}
                    for prop, value in screen["panel"].items() if panel[prop] != value]
            ops += widget_ops(panel, wanted[index])
        ops += wallpaper_ops(state, screen)
    return ops, missing


def render(ops):
    lines, declared = [], set()

    def declare(name, expression):
        if name not in declared:
            declared.add(name)
            lines.append(f"var {name} = {expression};")
        return name

    def panel_handle(ref):
        return f"panel{ref}" if not isinstance(ref, int) else declare(f"panel{ref}", f"panelById({ref})")

    for op in ops:
        kind = op["op"]
        if kind == "remove_panel":
            lines.append(f"{panel_handle(op['panel'])}.remove();")
        elif kind == "create_panel":
            handle = declare(f"panel{op['panel']}", "new Panel")
            lines += [f"{handle}.screen = {screen};" for screen in (op["away"], op["screen"]) if screen is not None]
        elif kind == "set_panel":
            lines.append(f"{panel_handle(op['panel'])}.{op['prop']} = {json.dumps(op['value'])};")
        elif kind == "rebuild_widgets":
            handle = panel_handle(op["panel"])
            lines += [f"{handle}.widgetById({widget}).remove();" for widget in op["remove"]]
            for number, slot in enumerate(op["slots"]):
                widget = declare(f"{handle}_w{number}", f"{handle}.addWidget({json.dumps(slot['plugin'])})")
                if slot["config"]:
                    lines.append(f'{widget}.currentConfigGroup = ["{GENERAL}"];')
                lines += [f"{widget}.writeConfig({json.dumps(key)}, {json.dumps(value)});" for key, value in slot["config"].items()]
        elif kind == "write_config":
            widget = declare(f"widget{op['widget']}", f"{panel_handle(op['panel'])}.widgetById({op['widget']})")
            lines.append(f"{widget}.currentConfigGroup = {json.dumps([op['group']])};")
            lines.append(f"{widget}.writeConfig({json.dumps(op['key'])}, {json.dumps(op['value'])});")
        elif kind == "set_wallpaper":
            desktop = declare(f"desktop{op['desktop_id']}", f"desktopById({op['desktop_id']})")
            lines.append(f"{desktop}.wallpaperPlugin = {json.dumps(IMAGE_PLUGIN)};")
            lines.append(f'{desktop}.currentConfigGroup = ["Wallpaper", {json.dumps(IMAGE_PLUGIN)}, "{GENERAL}"];')
            lines.append(f"{desktop}.writeConfig(\"Image\", {json.dumps(op['image'])});")
        else:
            raise ValueError(f"unknown operation {kind}")
    lines.append(f"print(JSON.stringify({{applied: {len(ops)}}}));")
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dump", action="store_true")
    parser.add_argument("--ready", type=Path)
    parser.add_argument("--state", type=Path)
    parser.add_argument("--desired", type=Path)
    args = parser.parse_args()
    if args.dump:
        sys.stdout.write(DUMP_SCRIPT)
        return
    if args.ready:
        sys.exit(0 if ready(json.loads(args.ready.read_text())) else 1)
    if not (args.state and args.desired):
        parser.error("--state and --desired are required without --dump or --ready")
    ops, missing = plan(json.loads(args.state.read_text()), json.loads(args.desired.read_text()))
    for plugin in missing:
        print(f"bar: missing plasmoids: {plugin}", file=sys.stderr)
    if ops:
        sys.stdout.write(render(ops))


if __name__ == "__main__":
    main()

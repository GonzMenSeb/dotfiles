import base64
import json
import struct
import sys
import zlib
from pathlib import Path

from tests.vm import cdp

FIXTURE = Path(__file__).with_name("fixtures") / "spotify.html"
FIRST = "xpui-snapshot.css"
LAST = ("colors.css", "user.css")
OTHER_WINDOWS = ("pip-mini-player",)
PROPERTIES = ("background-color", "background-image", "color", "border-radius", "font-family", "outline-width", "outline-style",
              "outline-color", "outline-offset", "fill", "--progress-bar-height", "--fg-color", "--bg-color", "--is-active-fg-color")
FORCED = {"play": ("hover", "active"), "row-rest": ("hover",), "card": ("hover",), "progress-fill": ("hover",), "focusable": ("focus-visible",)}
ANCESTORS_FOLLOW = ("hover", "active")
PIXELS = {"play-button": ("play", 0.1, 0.5), "header-top": ("header", 0.5, 0.0), "header-bottom": ("header", 0.5, 1.0)}
VIEWPORT = {"width": 1280, "height": 800, "deviceScaleFactor": 1, "mobile": False}
CHANNELS = {2: 3, 6: 4}


def stylesheet_order(names):
    shared = [name for name in names if name.endswith(".css") and name not in LAST and not any(part in name for part in OTHER_WINDOWS)]
    first = [name for name in shared if name == FIRST]
    return first + sorted(name for name in shared if name != FIRST) + [name for name in LAST if name in names]


def styles(xpui):
    return "\n".join((Path(xpui) / name).read_text() for name in stylesheet_order([path.name for path in Path(xpui).glob("*.css")]))


def pixel(png):
    chunks, offset = {}, 8
    while offset < len(png):
        length, kind = struct.unpack(">I4s", png[offset:offset + 8])
        chunks.setdefault(kind, b"")
        chunks[kind] += png[offset + 8:offset + 8 + length]
        offset += 12 + length
    width, height, depth, color, _, _, interlace = struct.unpack(">IIBBBBB", chunks[b"IHDR"])
    if (width, height, depth, interlace) != (1, 1, 8, 0) or color not in CHANNELS:
        raise ValueError(f"a 1x1 8-bit RGB or RGBA PNG was expected, not {width}x{height} depth {depth} colour {color}")
    return tuple(zlib.decompress(chunks[b"IDAT"])[1:1 + CHANNELS[color]][:3])


def tag_script(name, tag, chain):
    return (f"(() => {{ let element = document.querySelector('[data-probe=\"{name}\"]'); "
            f"while (element && element !== document.documentElement) {{ element.setAttribute('{tag}', ''); "
            f"element = {'element.parentElement' if chain else 'null'}; }} }})()")


def read_script(name):
    return (f"(async () => {{ const style = getComputedStyle(document.querySelector('[data-probe=\"{name}\"]')); "
            "await Promise.all(document.getAnimations().filter(animation => animation instanceof CSSTransition).map(animation => animation.finished)); "
            f"return Object.fromEntries({json.dumps(PROPERTIES)}.map(property => [property, style.getPropertyValue(property).trim()])); }})()")


def forced_read(session, name, state):
    tag = "data-probe-forced"
    session.evaluate(tag_script(name, tag, state in ANCESTORS_FOLLOW))
    root = session.call("DOM.getDocument", {"depth": 0})["root"]["nodeId"]
    nodes = session.call("DOM.querySelectorAll", {"nodeId": root, "selector": f"[{tag}]"})["nodeIds"]
    try:
        for node in nodes:
            session.call("CSS.forcePseudoState", {"nodeId": node, "forcedPseudoClasses": [state]})
        return session.evaluate(read_script(name))
    finally:
        for node in nodes:
            session.call("CSS.forcePseudoState", {"nodeId": node, "forcedPseudoClasses": []})
        session.evaluate(f"document.querySelectorAll('[{tag}]').forEach(element => element.removeAttribute('{tag}'))")


def replace_document(session, html):
    session.call("Page.setBypassCSP", {"enabled": True})
    frame = session.call("Page.getFrameTree")["frameTree"]["frame"]["id"]
    try:
        session.call("Page.setDocumentContent", {"frameId": frame, "html": html})
    except cdp.CdpError:
        session.evaluate(f"document.open(); document.write({json.dumps(html)}); document.close()")
    return frame


def styled(session):
    return session.evaluate("getComputedStyle(document.querySelector('[data-probe=\"frame\"]')).backgroundColor") not in ("", "rgba(0, 0, 0, 0)")


def apply_styles(session, frame, css):
    sheet = session.call("CSS.createStyleSheet", {"frameId": frame})["styleSheetId"]
    session.call("CSS.setStyleSheetText", {"styleSheetId": sheet, "text": css})


def screenshot_pixel(session, name, across, down):
    rect = session.evaluate(f"(() => {{ const r = document.querySelector('[data-probe=\"{name}\"]').getBoundingClientRect(); "
                            f"return [r.left, r.top, r.width, r.height]; }})()")
    x = min(rect[0] + rect[2] * across, rect[0] + rect[2] - 1)
    y = min(rect[1] + rect[3] * down, rect[1] + rect[3] - 1)
    shot = session.call("Page.captureScreenshot", {"format": "png", "clip": {"x": int(x), "y": int(y), "width": 1, "height": 1, "scale": 1}})
    return list(pixel(base64.b64decode(shot["data"])))


def measure(session, css):
    html = FIXTURE.read_text()
    session.call("Page.enable")
    session.call("DOM.enable")
    session.call("CSS.enable")
    session.call("Emulation.setDeviceMetricsOverride", VIEWPORT)
    frame = replace_document(session, html.replace("{{STYLES}}", css))
    if not styled(session):
        apply_styles(session, frame, css)
    probes = session.evaluate("Array.from(document.querySelectorAll('[data-probe]'), element => element.dataset.probe)")
    report = {name: session.evaluate(read_script(name)) for name in probes}
    for name, states in FORCED.items():
        for state in states:
            report[f"{name}:{state}"] = forced_read(session, name, state)
    report["pixels"] = {key: screenshot_pixel(session, *spec) for key, spec in PIXELS.items()}
    session.call("Emulation.clearDeviceMetricsOverride")
    return report


def main(port, xpui):
    session = cdp.connect(int(port))
    try:
        print(json.dumps(measure(session, styles(xpui))))
    finally:
        session.close()


if __name__ == "__main__":
    main(*sys.argv[1:3])

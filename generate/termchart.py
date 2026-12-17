import argparse
import json
import subprocess
from functools import cache
from typing import Any

from generate.chart import CHART, load_surface, source

PAGE = "terminal.html"
FIXTURE = CHART.parent / "spec" / "terminal" / "chart-data.json"

HTOP_GLUE = """
const x_roles = Object.keys(SCH.nord).filter(k => typeof SCH.nord[k] === 'object');
const x_dot = {left: [0x40, 0x04, 0x02, 0x01], right: [0x80, 0x20, 0x10, 0x08]};
const x_braille = ([l, r]) => String.fromCharCode(0x2800
  + x_dot.left.slice(0, l).reduce((a, v) => a | v, 0) + x_dot.right.slice(0, r).reduce((a, v) => a | v, 0));
const x_screen = heroScr(false).S;
return {
  slots: Object.fromEntries(x_roles.map(role => {
    const s = SCH.nord[role];
    return [role, {f: s.f === undefined ? null : s.f, k: s.k === undefined ? null : s.k, bold: !!s.B}];
  })),
  roles: Object.fromEntries(x_roles.map(role => {
    const s = sty(role, SCH.nord, PAL0);
    return [role, {fg: s.fg, bg: s.bg, bold: !!s.w}];
  })),
  hero: x_screen.r.map(row => ({
    text: row.map(c => c.br ? x_braille(c.br) : c.c).join(''),
    roles: row.map(c => c.a),
  })),
};
"""

BTOP_GLUE = "return G;"

GRAPHS_GLUE = """
const x_hex = c => '#' + c.map(v => (v | 0).toString(16).padStart(2, '0')).join('');
const x_frame = (buf, id) => {
  const {cols, rows} = x_dims[id];
  return Array.from({length: rows}, (_, r) => Array.from({length: cols}, (_, c) => {
    const i = r * cols + c;
    return [buf.bits[i], buf.col[i] ? x_hex(buf.col[i]) : null];
  }));
};
torus(X_TORUS_T);
const x_torus = x_frame(x_captured, 'gr-torus');
mesh(X_MESH_T);
const x_mesh = x_frame(x_captured, 'gr-mesh');
const x_lat = [];
for (let h = 0; h < 24; h++) { const row = []; for (let d = 0; d < 7; d++) row.push(lat(h, d)); x_lat.push(row); }
return {torus: x_torus, mesh: x_mesh, lat: x_lat};
"""

CAVA_GLUE = """
const x_hex = c => '#' + c.map(v => v.toString(16).padStart(2, '0')).join('');
const x_ramps = stops => Object.fromEntries([18, 40].map(n => [String(n), cavaGradient(stops, n).map(x_hex)]));
return {config: x_ramps(STOPS), 'config-pulse': x_ramps(STOPS_PULSE)};
"""


def excerpt(start: str, stop: str, through: bool = False) -> str:
    lines = source(PAGE).splitlines()
    first = next(i for i, line in enumerate(lines) if line.startswith(start))
    last = next(i for i in range(first, len(lines)) if lines[i].startswith(stop))
    return "\n".join(lines[first:last + through])


def graphs_program() -> str:
    surface = load_surface("gr")
    dims = {f"gr-{name}": {"cols": surface[f"gr.braille.{name}.cols"], "rows": surface[f"gr.braille.{name}.rows"]}
            for name in ("torus", "mesh")}
    text = excerpt("const CW=7.8", "/* colour legends */")
    text = text.replace("function setup(id)", "function x_chartSetup(id)").replace("function draw(B,buf)", "function x_chartDraw(B,buf)")
    prelude = (f"const x_dims = {json.dumps(dims)};\nlet x_captured = null;\n"
               "function setup(id) { const d = x_dims[id]; return {cols: d.cols, rows: d.rows, W: d.cols * 2, H: d.rows * 4}; }\n"
               "function draw(B, buf) { x_captured = buf; }\n")
    glue = (GRAPHS_GLUE.replace("X_TORUS_T", json.dumps(surface["gr.torus.reduced-motion.t"]))
            .replace("X_MESH_T", json.dumps(surface["gr.mesh.reduced-motion.t"])))
    return prelude + text + "\n" + glue


def program() -> str:
    sections = {
        "htop": "const document = {getElementById: () => null};\n" + excerpt("const PAL0=", "const thumbScr") + HTOP_GLUE,
        "btop": excerpt("const TOK=", "const G={};", through=True) + "\n" + BTOP_GLUE,
        "graphs": graphs_program(),
        "cava": excerpt("const STOPS=", "/* deterministic noise */") + CAVA_GLUE,
    }
    body = "".join(f"out.{name} = (() => {{\n{text}\n}})();\n" for name, text in sections.items())
    return f"const out = {{}};\n{body}process.stdout.write(JSON.stringify(out));\n"


def chart_data() -> dict[str, Any]:
    result = subprocess.run(["node", "-"], input=program(), capture_output=True, text=True, check=True)
    data = json.loads(result.stdout)
    return {"htop": data["htop"], "btop": {"gradients": data["btop"]}, "cava": {"ramps": data["cava"]}, "graphs": data["graphs"]}


def render(data: dict[str, Any]) -> str:
    return json.dumps(data, sort_keys=True, indent=1, ensure_ascii=False) + "\n"


@cache
def committed() -> dict[str, Any]:
    return json.loads(FIXTURE.read_text())


def main():
    parser = argparse.ArgumentParser(description="Extract the chart's terminal data by running its own script in node")
    parser.add_argument("--write", action="store_true", help=f"write {FIXTURE.relative_to(CHART.parent)}")
    arguments = parser.parse_args()
    text = render(chart_data())
    if arguments.write:
        FIXTURE.parent.mkdir(parents=True, exist_ok=True)
        FIXTURE.write_text(text)
    else:
        print(text, end="")


if __name__ == "__main__":
    main()

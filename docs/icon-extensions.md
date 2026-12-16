# Icon extensions

Design call 21: icon states the chart does not draw are derived from the chart's own glyphs, never borrowed from Papirus. `generate/symbolic.py` builds them, and the Ichor icon theme ships each one as `symbolic/<name>.svg` and under every freedesktop name on its row.

![Every derived state, as the Ichor icon theme draws it](icon-extensions.png)

They keep the chart's rules: the 24 px grid, the 1.5 px stroke, the state colours, and nothing filled but status dots and the battery level. Each part is read from the chart's glyph data in `desktop.html`, never retyped:

- **Unreached:** an arc above the level takes the dim opacity of the chart's `wifi1`.
- **Off:** the glyph gains the slash of the chart's `belloff` and is drawn in `icons.color.off`.
- **Battery level:** the fill rect of the chart's `batt` spans the body's inner width (the body width less twice the fill's inset) times the level. Level 0 has no fill.

A charging battery shows the chart's `bolt`, and a locked Wi-Fi network shows its bare level glyph. Those names live on the chart glyphs' own rows in `generate/symbolic.py`.

| Name | Source glyph | Rule | Freedesktop names |
|---|---|---|---|
| `ichor-vol-low` | `vol` | both arcs unreached | `audio-volume-low` |
| `ichor-vol-medium` | `vol` | outer arc unreached | `audio-volume-medium` |
| `ichor-wifi0` | `wifi` | every arc unreached; the dot stays | `network-wireless-0`, `network-wireless-0-locked`, `network-wireless-connected-00` |
| `ichor-wifi-off` | `wifi` | off | `network-wireless-disconnected`, `network-wireless-off`, `network-offline`, `network-disconnect` |
| `ichor-net-off` | `net` | off | `network-wired-disconnected` |
| `ichor-mic-off` | `mic` | off | `microphone-sensitivity-muted`, `audio-input-microphone-muted` |
| `ichor-bt-off` | `bt` | off | `network-bluetooth-inactive` |
| `ichor-batt-000` | `batt` | no fill | `battery-000` |
| `ichor-batt-010` | `batt` | fill at 10 % | `battery-010` |
| `ichor-batt-020` | `batt` | fill at 20 % | `battery-020` |
| `ichor-batt-030` | `batt` | fill at 30 % | `battery-030` |
| `ichor-batt-040` | `batt` | fill at 40 % | `battery-040` |
| `ichor-batt-050` | `batt` | fill at 50 % | `battery-050` |
| `ichor-batt-060` | `batt` | fill at 60 % | `battery-060` |
| `ichor-batt-070` | `batt` | fill at 70 % | `battery-070` |
| `ichor-batt-080` | `batt` | fill at 80 % | `battery-080` |
| `ichor-batt-090` | `batt` | fill at 90 % | `battery-090` |
| `ichor-batt-100` | `batt` | fill at 100 % | `battery-100`, `battery-full` |
| `ichor-batt-off` | `batt` | off, over the empty body of `ichor-batt-000` | `battery-missing` |

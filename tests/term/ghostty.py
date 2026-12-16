from dataclasses import dataclass

DEFAULT = "default"
BRIGHT = "bright"
BRIGHT_OFFSET = 8


@dataclass
class GhosttyColours:
    palette: list[str]
    foreground: str
    background: str
    bold_color: str | None = None

    @property
    def bold_value(self):
        return None if self.bold_color in (None, BRIGHT) else self.bold_color.lower()

    def fg(self, cell):
        colour = cell.fg
        if colour == DEFAULT:
            return (self.bold_value if cell.bold else None) or self.foreground.lower()
        if isinstance(colour, int):
            if cell.bold and self.bold_color is not None and colour < BRIGHT_OFFSET:
                return self.palette[colour + BRIGHT_OFFSET].lower()
            return self.palette[colour].lower()
        if cell.bold and self.bold_value and colour.lower() == self.foreground.lower():
            return self.bold_value
        return colour.lower()

    def bg(self, cell):
        colour = cell.bg
        if colour == DEFAULT:
            return None
        return self.palette[colour].lower() if isinstance(colour, int) else colour.lower()


def parse_show_config(text):
    palette, settings = {}, {}
    for line in text.splitlines():
        key, separator, value = line.partition(" = ")
        if not separator:
            continue
        if key == "palette":
            number, _, colour = value.partition("=")
            palette[int(number)] = colour
        else:
            settings[key] = value
    return GhosttyColours([palette[number] for number in sorted(palette)], settings["foreground"],
                          settings["background"], settings.get("bold-color") or None)

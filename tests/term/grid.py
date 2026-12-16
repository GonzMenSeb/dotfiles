from typing import NamedTuple


class Cell(NamedTuple):
    ch: str
    fg: str | int
    bg: str | int
    bold: bool


class Grid:
    def __init__(self, cells):
        self.cells = cells

    @classmethod
    def from_capture(cls, obj, index=-1):
        return cls([[Cell(*cell) for cell in row] for row in obj["snapshots"][index]["cells"]])

    def line(self, row):
        text, columns = "", []
        for column, cell in enumerate(self.cells[row]):
            text += cell.ch
            columns += [column] * len(cell.ch)
        return text, columns

    def text(self, row):
        return self.line(row)[0]

    def cell(self, row, col):
        return self.cells[row][col]

    def find(self, text):
        for row in range(len(self.cells)):
            line, columns = self.line(row)
            at = line.find(text)
            if at >= 0:
                return row, columns[at]
        return None

    def row_of(self, prefix):
        for row in range(len(self.cells)):
            if self.text(row).startswith(prefix):
                return row
        return None

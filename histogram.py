import tkinter as tk

from tkinter import font as tkfont

PLOT_WIDTH = 390
PLOT_HEIGHT = 147

MARGIN_LEFT = 52
MARGIN_RIGHT = 36
MARGIN_TOP = 24
MARGIN_BOTTOM = 40

Y_MAX = 40.0
Y_TICKS = (0, 10, 20, 30, 40)
BAR_FILL = 0.95

GROUP_COLORS = {"A": "#c0392b", "B": "#2d6be4"}


def source_label(channel, unit):
    """Label for one channel:unit spike source"""
    return f"{channel}{chr(ord('a') + unit - 1)}" if unit <= 26 else f"{channel}:{unit}"


class GroupHistogram(tk.Canvas):
    """
    Bar chart of the firing rate of every channel/unit source in one group, with a dashed line
    at the group's firing rate

    The axes keep a fixed size, so the bars share the same total width however many sources the group has


    ====== Public Attributes ======

        group:              name of the group this chart belongs to ("A" or "B")
        color:              fill color of the bars and the group rate label

    ====== Private Attributes ======

        _items:             list of the (channel, unit) sources shown, in bar order
        _bar_edges:         list of the (left, right) x-coordinates of each bar
        _bars:              list of the canvas IDs of the bars
        _rate_line:         canvas ID of the dashed group rate line (None when no sources are shown)
        _rate_text:         canvas ID of the group rate label (None when no sources are shown)
        _bold_font:         bold font used for the title and the group rate label
        _left, _right:      x-coordinates of the left and right ends of the x-axis
        _top, _bottom:      y-coordinates of the top (Y_MAX) and bottom (0 Hz) of the y-axis

    """

    def __init__(self, master, group):
        super().__init__(master, width=PLOT_WIDTH, height=PLOT_HEIGHT, highlightthickness=0)

        self.group = group
        self.color = GROUP_COLORS[group]

        self._items = []
        self._bar_edges = []
        self._bars = []
        self._rate_line = None
        self._rate_text = None

        self._bold_font = tkfont.nametofont("TkDefaultFont").copy()
        self._bold_font.configure(weight="bold")

        self._left, self._right = MARGIN_LEFT, PLOT_WIDTH - MARGIN_RIGHT
        self._top, self._bottom = MARGIN_TOP, PLOT_HEIGHT - MARGIN_BOTTOM

        self._draw_axes()

    def _y(self, rate):
        """Convert a firing rate (Hz) into a y-coordinate on the chart"""
        return self._bottom - (min(max(rate, 0.0), Y_MAX) / Y_MAX) * (self._bottom - self._top)

    def _draw_axes(self):
        """Draw the chart title, axes, y-ticks, and axis labels"""
        self.create_text((self._left + self._right) / 2, 2, text=f"Group {self.group}", font=self._bold_font, anchor="n")

        self.create_line(self._left, self._top, self._left, self._bottom)
        self.create_line(self._left, self._bottom, self._right, self._bottom)

        for tick in Y_TICKS:
            self.create_line(self._left - 4, self._y(tick), self._left, self._y(tick))
            self.create_text(self._left - 6, self._y(tick), text=str(tick), anchor="e")

        self.create_text(12, (self._top + self._bottom) / 2, text="Firing Rate (Hz)", angle=90)
        self.create_text((self._left + self._right) / 2, PLOT_HEIGHT - 2, text="Channel/Unit", anchor="s")

    def set_items(self, items):
        """Show one bar for each channel:unit source in the list"""
        self.delete("dynamic")

        self._items = list(items)
        self._bar_edges = []
        self._bars = []
        self._rate_line = None
        self._rate_text = None

        if not self._items:
            return

        slot = (self._right - self._left) / len(self._items)

        for number, (channel, unit) in enumerate(self._items):
            x0 = ((self._left + number * slot)) + (slot * (1 - BAR_FILL) / 2)
            x1 = x0 + (slot * BAR_FILL)

            self._bar_edges.append((x0, x1))
            self._bars.append(self.create_rectangle(x0, self._bottom, x1, self._bottom,
                                                    fill=self.color, outline="black", tags="dynamic"))
            self.create_text((x0 + x1) / 2, self._bottom + 4, text=source_label(channel, unit), anchor="n", tags="dynamic")

        self._rate_line = self.create_line(self._left, self._bottom, self._right, self._bottom,
                                           dash=(6, 4), width=2, tags="dynamic")
        self._rate_text = self.create_text(self._right + 4, self._bottom - 2, text="0.0", anchor="sw",
                                           fill=self.color, font=self._bold_font, tags="dynamic")

    def update_rates(self, item_rates, group_rate):
        """Set each bar height to its source's rate and the dashed line to the group rate"""
        for bar, (x0, x1), pair in zip(self._bars, self._bar_edges, self._items):
            self.coords(bar, x0, self._y(item_rates.get(pair, 0.0)), x1, self._bottom)

        if self._rate_line is not None:
            self.coords(self._rate_line, self._left, self._y(group_rate), self._right, self._y(group_rate))
            self.coords(self._rate_text, self._right + 4, self._y(group_rate) - 2)

            self.itemconfigure(self._rate_text, text=f"{group_rate:.1f}")

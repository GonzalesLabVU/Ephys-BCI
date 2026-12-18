import tkinter as tk
from collections import deque
from tkinter import font as tkfont
from histogram import (PLOT_WIDTH,
                       PLOT_HEIGHT,
                       MARGIN_LEFT,
                       MARGIN_RIGHT,
                       MARGIN_TOP,
                       MARGIN_BOTTOM,
                       Y_MAX,
                       Y_TICKS,
                       GROUP_COLORS)

GROUP_BUFFER_SIZE = 2500
X_TICKS = tuple(range(0, GROUP_BUFFER_SIZE + 1, GROUP_BUFFER_SIZE // 5))
LINE_WIDTH = 2
LEGEND_LINE_LENGTH = 18
LEGEND_GAP = 28


class GroupLinePlot(tk.Canvas):
    """
    Line plot of the most recent group firing rates, with one line for each group

    Each group keeps a fixed-length deque of its latest group rates (the same values that drive the cursor).
    Both axes keep a fixed range: the y-axis always spans 0 to Y_MAX Hz and the x-axis always spans sample 0 to
    GROUP_BUFFER_SIZE. The lines fill the plot from left to right, and once the buffers are full the oldest
    sample drops off the left edge as each new sample arrives


    ====== Private Attributes ======

        _buffers:           dictionary that maps each group name to its deque of the latest group rates (Hz)
        _lines:             dictionary that maps each group name to the canvas ID of its line
        _bold_font:         bold font used for the legend
        _left, _right:      x-coordinates of the left and right ends of the x-axis
        _top, _bottom:      y-coordinates of the top (Y_MAX) and bottom (0 Hz) of the y-axis

    """

    def __init__(self, master):
        super().__init__(master, width=PLOT_WIDTH, height=(2 * PLOT_HEIGHT), highlightthickness=0)

        self._buffers = {group: deque(maxlen=GROUP_BUFFER_SIZE) for group in GROUP_COLORS}
        self._lines = {}

        self._bold_font = tkfont.nametofont("TkDefaultFont").copy()
        self._bold_font.configure(weight="bold")

        self._left, self._right = MARGIN_LEFT, PLOT_WIDTH - MARGIN_RIGHT
        self._top, self._bottom = MARGIN_TOP, (2 * PLOT_HEIGHT) - MARGIN_BOTTOM

        self._draw_axes()

        for group, color in GROUP_COLORS.items():
            self._lines[group] = self.create_line(0, 0, 0, 0, fill=color, width=LINE_WIDTH, state="hidden")

    def _x(self, sample):
        """Convert a sample number into an x-coordinate on the plot"""
        return self._left + ((sample / GROUP_BUFFER_SIZE) * (self._right - self._left))

    def _y(self, rate):
        """Convert a firing rate (Hz) into a y-coordinate on the plot"""
        return self._bottom - (min(max(rate, 0.0), Y_MAX) / Y_MAX * (self._bottom - self._top))

    def _draw_axes(self):
        """Draw the plot legend, axes, ticks, and axis labels"""
        self._draw_legend()

        self.create_line(self._left, self._top, self._left, self._bottom)
        self.create_line(self._left, self._bottom, self._right, self._bottom)

        for tick in Y_TICKS:
            self.create_line(self._left - 4, self._y(tick), self._left, self._y(tick))
            self.create_text(self._left - 6, self._y(tick), text=str(tick), anchor="e")

        for tick in X_TICKS:
            self.create_line(self._x(tick), self._bottom, self._x(tick), self._bottom + 4)
            self.create_text(self._x(tick), self._bottom + 6, text=str(tick), anchor="n")

        self.create_text(12, (self._top + self._bottom) / 2, text="Firing Rate (Hz)", angle=90)
        self.create_text((self._left + self._right) / 2, (2 * PLOT_HEIGHT) - 2, text="Sample", anchor="s")

    def _draw_legend(self):
        """Draw one colored line sample and name for each group, centered above the plot"""
        entry_widths = [LEGEND_LINE_LENGTH + 6 + self._bold_font.measure(f"Group {group}") for group in GROUP_COLORS]
        x = ((self._left + self._right) / 2) - ((sum(entry_widths) + (LEGEND_GAP * (len(entry_widths) - 1))) / 2)

        for (group, color), width in zip(GROUP_COLORS.items(), entry_widths):
            self.create_line(x, MARGIN_TOP / 2, x + LEGEND_LINE_LENGTH, MARGIN_TOP / 2, fill=color, width=LINE_WIDTH)
            self.create_text(x + LEGEND_LINE_LENGTH + 6, MARGIN_TOP / 2, text=f"Group {group}", anchor="w",
                             fill=color, font=self._bold_font)

            x += width + LEGEND_GAP

    def append(self, group_rates):
        """Add the newest average rate from each group to its buffer (the oldest one drops off when full)"""
        for group, buffer in self._buffers.items():
            buffer.append(group_rates[group])

    def redraw(self):
        """Redraw each group's line from its buffer"""
        for group, buffer in self._buffers.items():
            if len(buffer) < 2:
                self.itemconfigure(self._lines[group], state="hidden")
                continue

            points = []
            for sample, rate in enumerate(buffer):
                points.extend((self._x(sample), self._y(rate)))

            self.coords(self._lines[group], *points)
            self.itemconfigure(self._lines[group], state="normal")

    def clear(self):
        """Empty both buffers and remove the lines"""
        for buffer in self._buffers.values():
            buffer.clear()

        self.redraw()

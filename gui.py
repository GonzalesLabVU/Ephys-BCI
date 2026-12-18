import tkinter as tk
from tkinter import font as tkfont
from tkinter import messagebox
from histogram import GroupHistogram
from lineplot import GroupLinePlot

TABS = ("Setup", "Sources", "Groups")
SOURCES_PER_GROUP = 5


def parse_channel(text):
    """Convert a channel entry into a channel number"""
    if not text.isdecimal():
        raise ValueError(f"'{text}' is not a valid channel number")

    return int(text)


def parse_unit(text):
    """Convert a unit entry (letter or number) into a unit number"""
    text = text.lower()

    if text.isdecimal():
        unit = int(text)
    elif len(text) == 1 and "a" <= text <= "z":
        unit = ord(text) - ord("a") + 1
    else:
        raise ValueError(f"'{text}' is not a valid unit number or letter")

    if unit < 1:
        raise ValueError("unit numbers start at 1 (0 means unsorted)")

    return unit


class ControlWindow:
    """
    Window for entering each group's channel:unit sources and movement direction, and for
    starting and stopping the BCI program

    Closing this window ends the whole program


    ====== Public Attributes ======

        root:               Tk root window object
        running:            boolean flag that indicates whether the BCI program is running
        on_start:           function called as on_start(groups, direction_a) when Start is clicked (set by main.py)
        on_stop:            function called with no arguments when the BCI program should stop (set by main.py)

    ====== Private Attributes ======

        _entries:           dictionary that maps each group name to its list of (channel Entry, unit Entry) rows
        _directions:        dictionary that maps each group name to the StringVar ("up" or "down") of its radio buttons
        _radio_buttons:     list of every direction radio button (so they can be locked while running)
        _pages:             dictionary that maps each tab name to the Frame holding that tab's contents
        _tab_name:          StringVar holding the name of the selected tab
        _source_plots:      dictionary that maps each group name to its GroupHistogram on the 'Sources' tab
        _group_plot:        GroupLinePlot on the 'Groups' tab
        _bold_font:         bold font used for the group column headers
        _start_button:      Start button
        _stop_button:       Stop button

    """

    def __init__(self):
        self.running = False
        self.on_start = None
        self.on_stop = None

        self.root = tk.Tk()
        self.root.title("Ephys BCI")
        self.root.resizable(False, False)
        self.root.protocol("WM_DELETE_WINDOW", self._close)

        self._entries = {"A": [], "B": []}
        self._directions = {"A": tk.StringVar(value="up"), "B": tk.StringVar(value="down")}
        self._radio_buttons = []
        self._pages = {}
        self._tab_name = tk.StringVar(value=TABS[0])
        self._source_plots = {}
        self._group_plot = None

        self._bold_font = tkfont.nametofont("TkDefaultFont").copy()
        self._bold_font.configure(weight="bold")

        self._build_tabs()
        self._build_group_column("A", column=0)
        self._build_group_column("B", column=1)
        self._build_buttons()
        self._build_sources_page()
        self._build_groups_page()
        self._center_on_primary_display()

    def _build_tabs(self):
        """Build the stacked tab pages and the row of tabs along the bottom of the window"""
        page_area = tk.Frame(self.root)
        page_area.grid(row=0, column=0)

        tab_bar = tk.Frame(self.root)
        tab_bar.grid(row=1, column=0, sticky="ew")

        for column, name in enumerate(TABS):
            page = tk.Frame(page_area)
            page.grid(row=0, column=0, sticky="nsew")
            self._pages[name] = page

            tab_bar.columnconfigure(column, weight=1)
            tk.Radiobutton(tab_bar, text=name, value=name, variable=self._tab_name, indicatoron=False,
                           command=self._show_tab).grid(row=0, column=column, sticky="ew")

        self._show_tab()

    def _show_tab(self):
        """Bring the selected tab's page to the front"""
        self._pages[self._tab_name.get()].tkraise()

    def _build_sources_page(self):
        """Build the 'Sources' tab"""
        for row, group in enumerate(("A", "B")):
            self._source_plots[group] = GroupHistogram(self._pages['Sources'], group)
            self._source_plots[group].grid(row=row, column=0)

    def _build_groups_page(self):
        """Build the 'Groups' tab"""
        self._group_plot = GroupLinePlot(self._pages['Groups'])
        self._group_plot.grid(row=0, column=0)

    def _build_group_column(self, group, column):
        """Build one group's header, input rows, and direction radio buttons"""
        frame = tk.Frame(self._pages['Setup'], padx=15, pady=10)
        frame.grid(row=0, column=column)

        tk.Label(frame, text=f"Group {group} Sources", font=self._bold_font).grid(row=0, column=0, columnspan=2, pady=(0, 5))
        tk.Label(frame, text="Channel").grid(row=1, column=0)
        tk.Label(frame, text="Unit").grid(row=1, column=1)

        for row in range(SOURCES_PER_GROUP):
            channel_entry = tk.Entry(frame, width=8, justify="center")
            unit_entry = tk.Entry(frame, width=8, justify="center")

            channel_entry.grid(row=row+2, column=0, padx=3, pady=2)
            unit_entry.grid(row=row+2, column=1, padx=3, pady=2)

            self._entries[group].append((channel_entry, unit_entry))

        radio_frame = tk.Frame(frame)
        radio_frame.grid(row=SOURCES_PER_GROUP+2, column=0, columnspan=2, pady=(10, 0))

        for direction in ("up", "down"):
            button = tk.Radiobutton(radio_frame, text=direction, value=direction, variable=self._directions[group],
                                    command=lambda g=group: self._sync_directions(g))
            button.pack(side="left", padx=8)

            self._radio_buttons.append(button)

    def _build_buttons(self):
        """Build the Start and Stop buttons at the bottom center of the window"""
        frame = tk.Frame(self._pages['Setup'], pady=10)
        frame.grid(row=1, column=0, columnspan=2)

        self._start_button = tk.Button(frame, text="\u25B6 Start", fg="green", width=10, command=self._start)
        self._stop_button = tk.Button(frame, text="\u2716 Stop", fg="red", width=10, command=self.stop, state="disabled")

        self._start_button.pack(side="left", padx=10)
        self._stop_button.pack(side="left", padx=10)

    def _center_on_primary_display(self):
        """Place the window in the center of the primary display"""
        self.root.update_idletasks()

        x = (self.root.winfo_screenwidth() - self.root.winfo_reqwidth()) // 2
        y = (self.root.winfo_screenheight() - self.root.winfo_reqheight()) // 2

        self.root.geometry(f"+{x}+{y}")

    def _sync_directions(self, changed_group):
        """Set the other group's direction to the opposite of the group that was just changed"""
        other_group = "B" if changed_group == "A" else "A"

        self._directions[other_group].set("down" if self._directions[changed_group].get() == "up" else "up")

    def _read_inputs(self):
        """Return ({"A": [(channel, unit), ...], "B": [...]}, direction_a), or raise ValueError describing the problem"""
        groups = {}

        for group, rows in self._entries.items():
            pairs = []

            for number, (channel_entry, unit_entry) in enumerate(rows, start=1):
                channel_text, unit_text = channel_entry.get().strip(), unit_entry.get().strip()

                if not channel_text or not unit_text:
                    continue

                try:
                    pairs.append((parse_channel(channel_text), parse_unit(unit_text)))
                except ValueError as e:
                    raise ValueError(f"Group {group}, row {number}: {e}")

            if not pairs:
                raise ValueError(f"Group {group} needs at least one valid channel/unit entry")

            groups[group] = list(dict.fromkeys(pairs))

        overlap = sorted(set(groups["A"]) & set(groups["B"]))
        if overlap:
            raise ValueError(f"{overlap} appear in both groups")

        return groups, self._directions["A"].get()

    def _start(self):
        """Validate the inputs and start the BCI program"""
        try:
            groups, direction_a = self._read_inputs()
            self.on_start(groups, direction_a)
        except Exception as e:
            messagebox.showerror("Cannot start", str(e), parent=self.root)
            return

        self.set_running(True)

    def stop(self):
        """Stop the BCI program when the stop button is pressed or the GUI window is closed"""
        self.on_stop()
        self.set_running(False)

    def _close(self):
        """Window close button callback: stop the BCI program if it's running then end the program"""
        if self.running:
            self.stop()

        self.root.destroy()

    def set_running(self, running):
        """Lock the inputs while the BCI program runs and enable only the button that applies"""
        self.running = running
        state = "disabled" if running else "normal"

        for rows in self._entries.values():
            for channel_entry, unit_entry in rows:
                channel_entry.config(state=state)
                unit_entry.config(state=state)

        for button in self._radio_buttons:
            button.config(state=state)

        self._start_button.config(state=state)
        self._stop_button.config(state="normal" if running else "disabled")

    def keep_on_top(self, on_top):
        """Keep this window above the cursor window (only needed when both are on the same display)"""
        self.root.attributes("-topmost", on_top)

        if on_top:
            self.root.lift()

    def sources_tab_visible(self):
        """Return True if the 'Sources' tab is the one currently shown"""
        return self._tab_name.get() == "Sources"

    def groups_tab_visible(self):
        """Return True if the 'Groups' tab is the one currently shown"""
        return self._tab_name.get() == "Groups"

    def set_source_items(self, groups):
        """Show one bar on the 'Sources' tab for each spike source"""
        for group, plot in self._source_plots.items():
            plot.set_items(groups[group])

    def update_source_plots(self, item_rates, group_rates):
        """Update the 'Sources' tab"""
        for group, plot in self._source_plots.items():
            plot.update_rates(item_rates, group_rates[group])

    def append_group_rates(self, group_rates):
        """Add the newest group rates to the buffers behind the 'Groups' tab"""
        self._group_plot.append(group_rates)

    def update_group_plot(self):
        """Update the 'Groups' tab"""
        self._group_plot.redraw()

    def clear_plots(self):
        """Remove the bars from the 'Sources' tab histograms and empty the 'Groups' tab buffers"""
        for plot in self._source_plots.values():
            plot.set_items([])

        self._group_plot.clear()

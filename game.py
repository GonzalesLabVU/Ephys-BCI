import ctypes
import re
import tkinter as tk
from ctypes import wintypes

BAR_HEIGHT_PX = 24      # fixed cursor bar height
GAIN = 0.25             # screen heights per second at a relative difference of 1 (tune during live recording)

MONITORINFOF_PRIMARY = 1    # Windows flag marking the primary display

class MONITORINFOEXW(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD),
               ("rcMonitor", wintypes.RECT),
               ("rcWork", wintypes.RECT),
               ("dwFlags", wintypes.DWORD),
               ("szDevice", wintypes.WCHAR * 32)]


def list_displays():
    """Return one dict per active display (x, y, width, height, primary, number); empty list if not on Windows"""
    try:
        user32 = ctypes.WinDLL("user32")
    except (AttributeError, OSError):
        return []

    displays = []
    callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HANDLE, wintypes.HDC,
                                       ctypes.POINTER(wintypes.RECT), wintypes.LPARAM)

    def collect(handle, hdc, rect, lparam):
        info = MONITORINFOEXW()
        info.cbSize = ctypes.sizeof(MONITORINFOEXW)

        if user32.GetMonitorInfoW(handle, ctypes.byref(info)):
            box = info.rcMonitor
            digits = re.search(r"(\d+)$", info.szDevice)

            displays.append({"x": box.left,
                             "y": box.top,
                             "width": box.right - box.left,
                             "height": box.bottom - box.top,
                             "primary": bool(info.dwFlags & MONITORINFOF_PRIMARY),
                             "number": int(digits.group(1)) if digits else len(displays) + 1})

        return True

    user32.GetMonitorInfoW.argtypes = [wintypes.HANDLE, ctypes.POINTER(MONITORINFOEXW)]
    user32.EnumDisplayMonitors.argtypes = [wintypes.HDC, ctypes.POINTER(wintypes.RECT), callback_type, wintypes.LPARAM]
    user32.EnumDisplayMonitors(None, None, callback_type(collect), 0)

    return displays


def choose_display(displays):
    """Pick the highest-numbered non-primary display, or the primary display if it is the only one"""
    if not displays:
        return None

    external = [d for d in displays if not d["primary"]]

    return max(external, key=lambda d: d["number"]) if external else displays[0]


class Game:
    """
    Borderless window covering one display, containing a horizontal bar whose vertical position
    is driven by the firing rates of Group A and Group B

    Press Q or Escape (or close the window) to quit


    ====== Public Attributes ======

        active:             boolean flag used to control when the game is active
        direction_sign:     signed value that indicates which direction Group A moves the cursor
        root:               Tk root window object
        canvas:             Tk canvas that fills the window and holds the cursor
        width:              width of the display the window is on (in pixels)
        height:             height of the display the window is on (in pixels)
        y:                  vertical midline position of the cursor (in pixels)
        cursor:             canvas ID of the cursor rectangle object

    ====== Private Attributes ======

        (none)

    """

    def __init__(self, group_direction):
        self.direction_sign = 1 if group_direction == "up" else -1      # +1 = up, -1 = down
        self.active = True

        self.root = tk.Tk()
        self.root.configure(bg="black")

        display = choose_display(list_displays()) or {"x": 0,
                                                      "y": 0,
                                                      "width": self.root.winfo_screenwidth(),
                                                      "height": self.root.winfo_screenheight()}
        self.width, self.height = display["width"], display["height"]

        self.root.overrideredirect(True)
        self.root.geometry(f"{self.width}x{self.height}+{display['x']}+{display['y']}")
        self.root.attributes("-topmost", True)

        for key in ("<Escape>", "<q>", "<Q>"):
            self.root.bind(key, self._request_quit)
        self.root.protocol("WM_DELETE_WINDOW", self._request_quit)

        self.canvas = tk.Canvas(self.root, bg="black", highlightthickness=0)
        self.canvas.pack(fill="both", expand=True)

        self.y = self.height / 2.0      # vertical midline y-position of the cursor (in pixels)
        self.cursor = self.canvas.create_rectangle(0, 0, 0, 0, fill="white", outline="")

        self._draw()
        self.root.update()
        self.root.focus_force()

    def _request_quit(self, event=None):
        """Flip flag to stop the game"""
        self.active = False

    def _draw(self):
        """Redraw the updated Tk window display"""
        self.canvas.coords(self.cursor,
                           0, self.y - (BAR_HEIGHT_PX / 2.0),
                           self.width, self.y + (BAR_HEIGHT_PX / 2.0))

    def update(self, rate_a, rate_b, dt):
        """Move the bar for 'dt' seconds based on the group rates, then redraw the window"""
        mean_rate = (rate_a + rate_b) / 2.0
        rel_difference = (rate_a - rate_b) / mean_rate if mean_rate > 0 else 0.0
        speed_up = self.direction_sign * rel_difference * GAIN

        # Update cursor y-position (wraps around at the top/bottom screen edges)
        self.y = (self.y - (speed_up * self.height * dt)) % self.height

        try:
            self._draw()
            self.root.update_idletasks()
            self.root.update()
        except tk.TclError:     # window was destroyed
            self.active = False

    def close(self):
        """Close the Tk window"""
        try:
            self.root.destroy()
        except tk.TclError:
            pass

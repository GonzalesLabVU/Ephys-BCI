import tkinter as tk

BAR_HEIGHT_PX = 24          # fixed cursor bar height
GAIN = 0.25                 # screen heights per second at a relative difference of 1 (tune during live recording)


class Game:
    """
    Full-screen window containing a horizontal bar whose vertical position is driven by 
    the firing rates of Group A and Group B

    Press Q or Escape (or close the window) to quit


    ====== Public Attributes ======

        active:             boolean flag used to control when the game is active
        direction_sign:     signed value that indicates which direction Group A moves the cursor
        root:               Tk root window object
        canvas:             Tk canvas that fills the window and holds the cursor
        width:              screen width (in pixels)
        height:             screen height (in pixels)
        y:                  vertical midline position of the cursor (in pixels)
        cursor:             canvas ID of the cursor rectangle object

    ====== Private Attributes ======

        (none)

    """

    def __init__(self, group_direction):
        self.direction_sign = 1 if group_direction == "up" else -1      # +1 = up, -1 = down
        self.active = True

        self.root = tk.Tk()
        self.root.attributes("-fullscreen", True)
        self.root.configure(bg="black")
        for key in ("<Escape>", "<q>", "<Q>"):
            self.root.bind(key, self._request_quit)
        self.root.protocol("WM_DELETE_WINDOW", self._request_quit)

        self.width = self.root.winfo_screenwidth()
        self.height = self.root.winfo_screenheight()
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

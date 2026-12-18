import sys
import time

from decoder import FiringRateDecoder
from game import Game
from gui import ControlWindow

RATE_WINDOW_S = 0.5     # trailing window duration used to count spikes
WARMUP_S = 2.0          # initial listen period used to catch wrong channel/unit entries
LOOP_SLEEP_S = 0.02     # pause between decode/draw iterations
PLOT_INTERVAL_S = 0.1   # time between plot redraws


class Session:
    """
    Runs the decoder -> cursor pipeline for one Start-to-Stop run, driven by the GUI window's event loop


    ====== Public Attributes ======

        window:     ControlWindow that owns the Tk event loop

    ====== Private Attributes ======

        _decoder:           FiringRateDecoder for the current run (None when stopped)
        _game:              Game cursor window for the current run (None when stopped)
        _timer:             ID of the scheduled next loop iteration (None when stopped)
        _last_ts:           time of the previous loop iteration
        _last_plot_ts:      time of the previous plot redraw

    """

    def __init__(self, window):
        self.window = window

        self._decoder = None
        self._game = None
        self._timer = None
        self._last_ts = 0.0
        self._last_plot_ts = 0.0

        window.on_start = self.start
        window.on_stop = self.stop

    def start(self, groups, direction_a):
        """Connect to the OmniPlex Server, verify the channel/unit entries, open the cursor window, and start looping"""
        self._decoder = FiringRateDecoder(groups, window_s=RATE_WINDOW_S)

        try:
            print("Connecting to OmniPlex Server . . .")
            self._decoder.connect()

            print(f"Listening for {WARMUP_S:.0f} seconds to verify channel/unit entries . . .")
            counts = self._decoder.warmup(WARMUP_S)

            for pair, n_spikes in counts.items():
                if n_spikes == 0:
                    print(f"\t[WARNING] No spikes detected from channel {pair[0]} / unit {pair[1]}")

            self._game = Game(self.window.root, direction_a)
            self._decoder.discard_backlog()
            self.window.set_source_items(groups)
        except Exception:
            self.stop()
            raise

        self.window.keep_on_top(self._game.on_primary_display)

        print("Running BCI program . . .")

        self._last_ts = time.monotonic()
        self._tick()

    def _tick(self):
        """Run one decode -> draw iteration, then schedule the next one"""
        group_rates = self._decoder.update()
        now_ts = time.monotonic()

        self._game.update(group_rates["A"], group_rates["B"], now_ts - self._last_ts)
        self._last_ts = now_ts

        self.window.append_group_rates(group_rates)

        if now_ts - self._last_plot_ts >= PLOT_INTERVAL_S:
            if self.window.sources_tab_visible():
                self.window.update_source_plots(self._decoder.item_rates(), group_rates)
            elif self.window.groups_tab_visible():
                self.window.update_group_plot()

            self._last_plot_ts = now_ts

        if self._game.active:
            self._timer = self.window.root.after(int(LOOP_SLEEP_S * 1000), self._tick)
        else:
            self.window.stop()

    def stop(self):
        """Stop looping, close the cursor window, and disconnect from OmniPlex Server"""
        if self._timer is not None:
            self.window.root.after_cancel(self._timer)
            self._timer = None

        if self._game is not None:
            self._game.close()
            self._game = None

        if self._decoder is not None:
            self._decoder.close()
            self._decoder = None

        self.window.clear_plots()
        self.window.keep_on_top(False)

        print("BCI program stopped")


def run():
    """Top-level function"""
    window = ControlWindow()
    Session(window)

    window.root.mainloop()

    print("Shut down cleanly")


if __name__ == "__main__":
    try:
        run()
    except RuntimeError as e:
        print(f"[ERROR] {e}")
        sys.exit(1)

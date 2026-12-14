import sys
import time

try:
    import msvcrt
except ImportError:
    msvcrt = None

from decoder import FiringRateDecoder
from game import Game

RATE_WINDOW_S = 0.5     # trailing window duration used to count spikes
WARMUP_S = 2.0          # initial listen period used to catch wrong channel/unit entries
LOOP_SLEEP_S = 0.02     # pause between decode/draw iterations


def parse_pairs(text):
    """Convert '3:1, 7:2' or '3/1, 7/2' into [(3, 1), (7, 2)])"""
    pairs = []

    for token in text.replace("/", ":").split(","):
        token = token.strip()
        if not token:
            continue

        channel_text, _, unit_text = token.partition(":")
        channel, unit = int(channel_text), int(unit_text)

        if channel < 0:
            raise ValueError("channel numbers cannot be negative")
        if unit < 1:
            raise ValueError("unit numbers must be 1 or higher (0 means unsorted)")

        pairs.append((channel, unit))

    if not pairs:
        raise ValueError("enter at least one channel:unit pair")

    return list(dict.fromkeys(pairs))


def prompt_group(name, taken=()):
    """Prompt the user to enter channel:unit pairs for a group"""
    while True:
        text = input(f"[Group {name}] Enter channel:unit pairs separated by commas (e.g. 3:1, 7:2):  ")

        try:
            pairs = parse_pairs(text)
        except ValueError as e:
            print(f"\tInvalid entry ({e}), please try again")
            continue

        overlap = [p for p in pairs if p in taken]
        if overlap:
            print(f"\t{overlap} already belongs to another group, please try again")
            continue

        return pairs


def prompt_direction():
    """Prompt the user to enter the cursor movement direction for Group A"""
    while True:
        text = input("Enter the movement direction for Group A (up/down):  ").strip().lower()

        if text in ("u", "up"):
            return "up"
        if text in ("d", "down"):
            return "down"

        print("\tPlease enter 'up' or 'down'")


def clear_console_input():
    """Discard any keys already waiting in the console input buffer"""
    while msvcrt and msvcrt.kbhit():
        msvcrt.getwch()


def console_quit_requested():
    """Return True if 'Q' or 'Esc' was pressed in the console window"""
    while msvcrt and msvcrt.kbhit():
        key = msvcrt.getwch()

        if key in ("\x00", "\xe0"):
            msvcrt.getwch()
        elif key.lower() == "q" or key == "\x1b":
            return True

    return False


def run():
    """Top-level function"""
    groups = dict()
    groups["A"] = prompt_group("A")
    groups["B"] = prompt_group("B", taken=groups["A"])

    direction_a = prompt_direction()
    direction_b = "down" if direction_a == "up" else "up"
    print(f"\tGroup A -> {direction_a.upper()}\n"
          f"\tGroup B -> {direction_b.upper()}")

    decoder = FiringRateDecoder(groups, window_s=RATE_WINDOW_S)
    game = None

    try:
        print("Connecting to OmniPlex Server . . .")
        decoder.connect()

        print(f"Listening for {WARMUP_S:.0f} seconds to verify channel/unit entries . . .")
        counts = decoder.warmup(WARMUP_S)
        for pair, n_spikes in counts.items():
            if n_spikes == 0:
                print("[WARNING] No spikes detected from channel {} / unit {}".format(*pair))

        game = Game(direction_a)
        decoder.discard_backlog()

        print("Running BCI program (Press Q or Esc to quit)")

        clear_console_input()
        last_ts = time.monotonic()

        while game.active and not console_quit_requested():
            group_rates = decoder.update()
            now_ts = time.monotonic()

            game.update(group_rates["A"], group_rates["B"], now_ts - last_ts)

            last_ts = now_ts
            time.sleep(LOOP_SLEEP_S)
    except KeyboardInterrupt:
        pass
    finally:
        if game is not None:
            game.close()

        decoder.close()

        print("Shut down cleanly")


if __name__ == "__main__":
    try:
        run()
    except RuntimeError as e:
        print(f"[ERROR] {e}")
        sys.exit(1)

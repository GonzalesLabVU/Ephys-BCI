import math
import time
from collections import deque
from pathlib import Path

from pyopxclient import (PyOPXClientAPI,
                         OPX_ERROR_NOERROR,
                         OPX_ERROR_NOT_ALL_DATA_WAS_RETURNED,
                         SPIKE_TYPE)

# Folder containing OPXClient.dll / OPXClient64.dll, resolved relative to this file
# so that the program will work regardless of which directory it is launched from
DLL_DIR = Path(__file__).resolve().parent / "bin"

ITEM_BUFFER_SIZE = 64   # number of recent spike timestamps kept for each channel:unit source
ITEM_TAU_S = 0.25       # recency weighting (a spike's weight falls to ~37% of its starting value after this many seconds)


class FiringRateDecoder:
    """

    Reads spike timestamps from OmniPlex Server and reports one firing-rate value
    per group

    A group's rate is the mean per-unit rate:
        (spikes in window) / [(number of selected channel-unit pairs) * (window length in seconds)]


    ====== Public Attributes ======

        groups:             dictionary that maps each group name to its list of (channel, unit) pairs
        window_s:           length of the trailing window (in seconds) used to count spikes [default 0.5s]

    ====== Private Attributes ======

        _pair_to_group:     dictionary that maps each (channel, unit) pair to the name of its group
        _spikes:            dictionary of deques holding the arrival times of each group's spikes inside the window
        _item_spikes:       dictionary of fixed-size deques holding the most recent spike arrival times of each channel:unit pair
        _counts:            dictionary of the total number of spikes seen for each (channel, unit) pair
        _spike_sources:     set of the OmniPlex source IDs that are spike sources
        _warned_codes:      set of client error codes that were already reported (each is only printed once)
        _client:            PyOPXClientAPI instance

    """

    def __init__(self, groups, window_s=0.5):
        self.groups = {name: list(pairs) for name, pairs in groups.items()}
        self.window_s = float(window_s)

        self._pair_to_group = {}
        for name, pairs in self.groups.items():
            for pair in pairs:
                if pair in self._pair_to_group:
                    raise ValueError(f"Channel/unit pair {pair} is assigned to more than one group")

                self._pair_to_group[pair] = name

        self._spikes = {name: deque() for name in self.groups}
        self._item_spikes = {pair: deque(maxlen=ITEM_BUFFER_SIZE) for pair in self._pair_to_group}
        self._counts = {pair: 0 for pair in self._pair_to_group}
        self._spike_sources = set()
        self._warned_codes = set()
        self._client = None

    def connect(self):
        """Connect to OmniPlex Server and initialize spike sources"""
        client = PyOPXClientAPI(opxclient_dll_path=str(DLL_DIR))
        client.connect()

        if not client.connected:
            raise RuntimeError(f"Could not connect to OmniPlex Server (error code {client.last_result}). "
                               "Make sure OmniPlex Server is running and acquiring data.")

        self._client = client

        # only include spike sources
        for source_id in client.get_global_parameters().source_ids:
            _, source_type, _, _ = client.get_source_info(source_id)

            if source_type == SPIKE_TYPE:
                self._spike_sources.add(source_id)

        if not self._spike_sources:
            raise RuntimeError("OmniPlex Server reported no spike sources")

        self.discard_backlog()

    def discard_backlog(self):
        """Discard anything the server queued and empty the rate window"""
        self._client.get_new_data(timestamps_only=True)

        for tstamps in self._spikes.values():
            tstamps.clear()

        for tstamps in self._item_spikes.values():
            tstamps.clear()

    def sleep(self, ms):
        """Wait up to 'ms' milliseconds, returning early if OmniPlex Server has new data"""
        if self._client is None:
            time.sleep(ms / 1000.0)
        else:
            self._client.opx_wait(int(ms))

    def update(self):
        """Poll the server once and return {group: mean per-unit firing rate (Hz)}"""
        now = time.monotonic()
        data = self._client.get_new_data(timestamps_only=True)

        code = self._client.last_result
        if code not in (OPX_ERROR_NOERROR, OPX_ERROR_NOT_ALL_DATA_WAS_RETURNED) and code not in self._warned_codes:
            self._warned_codes.add(code)
            print(f"[WARNING] OmniPlex client returned error code {code}")

        for n in range(data.num_timestamps):
            if data.source_num_or_type[n] not in self._spike_sources:
                continue

            pair = (data.channel[n], data.unit[n])
            group = self._pair_to_group.get(pair)

            if group is not None:
                self._spikes[group].append(now)
                self._item_spikes[pair].append(now)
                self._counts[pair] += 1

        cutoff = now - self.window_s
        rates = {}

        for group, tstamps in self._spikes.items():
            while tstamps and tstamps[0] < cutoff:
                tstamps.popleft()

            rates[group] = len(tstamps) / (len(self.groups[group]) * self.window_s)

        return rates

    def item_rates(self):
        """Return {(channel, unit): recency-weighted firing rate in Hz} for every selected pair"""
        now = time.monotonic()
        rates = {}

        for pair, tstamps in self._item_spikes.items():
            weighted_spikes = sum(math.exp((tstamp - now) / ITEM_TAU_S) for tstamp in tstamps)
            rates[pair] = weighted_spikes / ITEM_TAU_S

        return rates

    def warmup(self, seconds=2.0):
        """Poll for a few seconds and return {(channel, unit): spikes seen} to catch wrong channel/unit entries"""
        end = time.monotonic() + seconds

        while time.monotonic() < end:
            self.update()
            self.sleep(10)

        return dict(self._counts)

    def close(self):
        """Close OmniPlex Server connection and reset resource states"""
        if self._client is not None and self._client.connected:
            self._client.disconnect()

        self._client = None

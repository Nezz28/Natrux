"""Filter movement buffs independently using the engine's pause-aware clock."""


class SpeedFilter:
    CONFIRM = 0.300
    MISSING = 2.0

    def __init__(self):
        self.haste = 0
        self.coconut = False
        self.last_haste = self.last_bear = float("-inf")
        self.pending = {}
        self.last_sample = float("-inf")

    def _confirmed(self, key, current, value, now, debug, immediate=False):
        candidate = self.pending.get(key)
        if candidate and (candidate[0] != value or immediate):
            debug(f"Rejected transient {key} {candidate[0]} (previous {current})")
            del self.pending[key]
        if value == current or immediate:
            return value
        _, since = self.pending.setdefault(key, (value, now))
        if now < since + self.CONFIRM:
            return current
        del self.pending[key]
        return value

    def update(self, buffs, now, debug, prompt=False):
        haste, coconut, plus, bear, oil, smoothie = buffs
        # A pause in sampling cannot confirm a candidate.
        if now - self.last_sample > self.CONFIRM or prompt:
            self.pending.clear()
        if now - self.last_sample >= self.MISSING:
            self.coconut = False
        self.last_sample = now
        if not prompt:
            if haste:
                self.haste = self._confirmed(
                    "haste", self.haste, haste, now, debug,
                    immediate=haste > self.haste or now - self.last_haste >= self.MISSING)
                # Rejected samples must not keep an old stack alive indefinitely.
                if self.haste == haste:
                    self.last_haste = now
            else:
                self.pending.pop("haste", None)
                if now - self.last_haste >= self.MISSING:
                    self.haste = 0
            # A second runner icon sometimes flashes for just one frame.
            self.coconut = self._confirmed(
                "coconut haste", self.coconut, coconut, now, debug)
        if bear:
            self.last_bear = now
        return (self.haste, self.coconut, plus, now - self.last_bear < self.MISSING,
                oil, smoothie)

"""Which blocks go on the scale. Decided by a block hash that nobody knew when the codecs were filed."""
from __future__ import annotations

import hashlib
from dataclasses import dataclass


@dataclass(frozen=True)
class Day:
    """One weighing. The defaults are a real day; a local test uses a short one."""
    window: int = 7200          # main network blocks the segments are drawn from
    span: int = 25              # blocks per segment
    count: int = 16             # segments per weighing
    term: int = 90 * 86_400     # seconds a filing earns
    grace: int = 86_400         # seconds after filing in which the module has to be published

    back: int = 7200            # blocks before the window, where reseeding looks for regulars
    refs: int = 12              # stretches it reads there

    def starts(self, first: int, seed: str) -> list[int]:
        """``count`` different slots of the window, by a shuffle everybody can repeat."""
        return self._pick(first, seed, self.window, self.count)

    def earlier(self, first: int, seed: str) -> list[int]:
        return self._pick(first - self.back, seed, self.back, self.refs)

    def _pick(self, first: int, seed: str, blocks: int, count: int) -> list[int]:
        slots = blocks // self.span
        if count > slots:
            raise ValueError("more segments than slots")
        key = lambda i: hashlib.sha256(f"tare draw {seed} {first} {i}".encode()).digest()  # noqa: E731
        return sorted(first + self.span * i for i in sorted(range(slots), key=key)[:count])

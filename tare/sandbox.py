"""The scale pan. Runs a stranger's codec on one segment and says how many bytes came out.

A codec is a WebAssembly module with no imports: it cannot read a clock, a file or the network. Packing
and unpacking happen in two separate instances, so the only thing that can carry the data across is the
packed bytes themselves. Everything is counted in integers, so two validators always read the same weight.
"""
from __future__ import annotations

from dataclasses import dataclass

import wasmtime

MAX_MODULE = 512 << 10          # bytes of code and tables a codec may bring
MAX_MEMORY = 256 << 20
FUEL_FIXED = 60 * 10**9         # wasm instructions per call, before the size of the segment is counted
FUEL_PER_BYTE = 150_000
WANTED = {"memory", "src", "dst", "pack", "unpack"}


class Refused(ValueError):
    """The module cannot be put on the scale at all."""


@dataclass(frozen=True)
class Reading:
    size: int | None            # packed bytes, or None when the segment did not survive
    note: str = "ok"


def _engine() -> wasmtime.Engine:
    c = wasmtime.Config()
    c.consume_fuel = True
    c.wasm_threads = False
    c.wasm_relaxed_simd = False  # the one part of wasm whose results may differ between machines
    c.cranelift_nan_canonicalization = True
    return wasmtime.Engine(c)


class Codec:
    def __init__(self, module: bytes):
        if len(module) > MAX_MODULE:
            raise Refused(f"module is {len(module)} bytes, the limit is {MAX_MODULE}")
        self.engine = _engine()
        try:
            self.module = wasmtime.Module(self.engine, module)
        except wasmtime.WasmtimeError as e:
            raise Refused(f"not a valid module: {str(e).splitlines()[0]}") from None
        if self.module.imports:
            raise Refused("a codec may not import anything")
        missing = WANTED - {e.name for e in self.module.exports}
        if missing:
            raise Refused(f"missing exports: {', '.join(sorted(missing))}")

    def call(self, name: str, data: bytes, room: int) -> bytes:
        """One call in a brand new instance. Raises on a trap, on an empty tank or on a bad length."""
        store = wasmtime.Store(self.engine)
        store.set_limits(memory_size=MAX_MEMORY, instances=1, memories=1)
        store.set_fuel(FUEL_FIXED + FUEL_PER_BYTE * room)
        ex = wasmtime.Instance(store, self.module, []).exports(store)
        mem = ex["memory"]
        mem.write(store, data, ex["src"](store) & 0xFFFFFFFF)
        n = ex[name](store, len(data)) & 0xFFFFFFFF
        if not 0 < n <= room:
            raise ValueError(f"{name} returned {n} bytes")
        at = ex["dst"](store) & 0xFFFFFFFF
        self.burnt = FUEL_FIXED + FUEL_PER_BYTE * room - store.get_fuel()
        return bytes(mem.read(store, at, at + n))

    def pack(self, data: bytes) -> bytes:
        return self.call("pack", data, len(data) + 65536)

    def unpack(self, packed: bytes, size: int) -> bytes:
        return self.call("unpack", packed, size)

    def weigh(self, segment: bytes) -> Reading:
        try:
            packed = self.pack(segment)
        except Exception as e:
            return Reading(None, "pack failed: " + _why(e))
        try:
            back = self.unpack(packed, len(segment))
        except Exception as e:
            return Reading(None, "unpack failed: " + _why(e))
        return Reading(len(packed)) if back == segment else Reading(None, "came back different")


def _why(e: Exception) -> str:
    text = str(e)
    if "fuel" in text:
        return "out of fuel"
    return "trapped" if isinstance(e, (wasmtime.Trap, wasmtime.WasmtimeError)) else text[:80]

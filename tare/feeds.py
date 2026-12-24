"""Where the bytes come from: finished blocks of the Bittensor main network, read over plain JSON-RPC.

A segment is the raw `System.Events` value of 25 blocks in a row, joined. It is what an archive node
keeps, about half a megabyte, and nobody can know it before the blocks exist.
"""
from __future__ import annotations

import asyncio
import json
import time

import websockets

EVENTS = "0x26aa394eea5630e07c48ae0c9558cef780d41e5e16056765bc8461851072c9d7"
NOW = "0x" + "f0c365c3cf59d671eb72da0e7a4113c49f1f0515f462cdcf84e0f1d6045dfcbb"  # Timestamp.Now
ARCHIVE = "wss://archive.chain.opentensor.ai:443"
SPAN = 25


async def _calls(ws, calls, window=50):
    """Answers in the order asked. A window keeps us polite on a public node."""
    out = [None] * len(calls)
    for i in range(0, len(calls), window):
        part = calls[i:i + window]
        for j, (method, params) in enumerate(part):
            await ws.send(json.dumps({"jsonrpc": "2.0", "id": i + j, "method": method, "params": params}))
        for _ in part:
            r = json.loads(await asyncio.wait_for(ws.recv(), 40))
            if "error" in r:
                raise RuntimeError(f"node refused {calls[r['id']][0]}: {r['error']}")
            out[r["id"]] = r["result"]
    return out


async def _run(url, job):
    for attempt in range(4):
        try:
            async with websockets.connect(url, max_size=2**28, open_timeout=20) as ws:
                return await job(ws)
        except (OSError, asyncio.TimeoutError, websockets.WebSocketException):
            if attempt == 3:
                raise
            await asyncio.sleep(2 * (attempt + 1))


def rpc(job, url=ARCHIVE):
    return asyncio.run(_run(url, job))


def raw(value: str | None) -> bytes:
    if not value:
        raise RuntimeError("block has no events on this node; use an archive node")
    return bytes.fromhex(value[2:])


async def head(ws) -> tuple[int, str]:
    h = (await _calls(ws, [("chain_getFinalizedHead", [])]))[0]
    return int((await _calls(ws, [("chain_getHeader", [h])]))[0]["number"], 16), h


async def clock(ws, blocks) -> list[float]:
    """Unix time of each block, from its own timestamp."""
    hs = await _calls(ws, [("chain_getBlockHash", [b]) for b in blocks])
    return [int.from_bytes(raw(v), "little") / 1000 for v in await _calls(ws, [("state_getStorage", [NOW, h]) for h in hs])]


async def events(ws, first: int, count: int = SPAN) -> list[bytes]:
    hs = await _calls(ws, [("chain_getBlockHash", [first + i]) for i in range(count)])
    return [raw(v) for v in await _calls(ws, [("state_getStorage", [EVENTS, h]) for h in hs])]


def segments(starts, span=SPAN, url=ARCHIVE) -> list[bytes]:
    async def job(ws):
        return [b"".join(await events(ws, s, span)) for s in starts]
    return rpc(job, url)


def stamp(inherent: str) -> float:
    """Unix time out of a block's first extrinsic, `timestamp.set`: length, version, call, compact number."""
    b = bytes.fromhex(inherent[2:])
    if b[2:4] != b"\2\0" or b[4] & 3 != 3:
        raise RuntimeError("this block does not begin with its time")
    size = (b[4] >> 2) + 4
    return int.from_bytes(b[5:5 + size], "little") / 1000


def body_time(block: int, url: str) -> float:
    """The time of any block, also on a node that has thrown its old state away. Bodies are kept, state is not."""
    async def job(ws):
        h = (await _calls(ws, [("chain_getBlockHash", [block])]))[0]
        return stamp((await _calls(ws, [("chain_getBlock", [h])]))[0]["block"]["extrinsics"][0])
    return rpc(job, url)


def finished(url=ARCHIVE) -> tuple[int, str, float]:
    """(number, hash, unix time) of the newest final block."""
    async def job(ws):
        n, h = await head(ws)
        return n, h, (await clock(ws, [n]))[0]
    return rpc(job, url)


def seal(first: int, end: int, url=ARCHIVE) -> tuple[str, float, float]:
    """(hash of ``end``, unix time of ``first``, unix time of ``end``). The hash draws the segments."""
    async def job(ws):
        h = (await _calls(ws, [("chain_getBlockHash", [end])]))[0]
        return h, *(await clock(ws, [first, end]))
    return rpc(job, url)


if __name__ == "__main__":
    t = time.time(); n, h, at = finished(); s = segments([n - SPAN + 1])[0]
    print(f"blocks {n - SPAN + 1} to {n}: {len(s)} bytes, newest is {t - at:.0f} s old")

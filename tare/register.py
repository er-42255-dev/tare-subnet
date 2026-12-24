"""The filing register: which codec was filed by whom, when, and whether it was published in time.

On chain a filing is one commitment: ``tare1``, 32 bytes of digest, then the address of the module. The
digest covers the author's public key, so copying somebody's commitment gives a filing that matches no
file. The file itself goes online only after the commitment is final, so a copy is always the later one.
"""
from __future__ import annotations

import hashlib
import json
import os
import urllib.request
from dataclasses import asdict, dataclass
from pathlib import Path

from .sandbox import MAX_MODULE

TAG = b"tare1"


def digest(pubkey: bytes, module: bytes) -> str:
    return hashlib.sha256(TAG + pubkey + module).hexdigest()


def seal(pubkey: bytes, module: bytes, url: str) -> bytes:
    out = TAG + bytes.fromhex(digest(pubkey, module)) + url.encode("ascii")
    if len(out) > 128:
        raise ValueError(f"address is too long by {len(out) - 128} characters")
    return out


def unseal(data: bytes) -> tuple[str, str] | None:
    if not data.startswith(TAG) or len(data) < 45:
        return None
    try:
        return data[5:37].hex(), data[37:].decode("ascii")
    except UnicodeDecodeError:
        return None


@dataclass
class Filing:
    digest: str
    hotkey: str
    url: str
    filed: float                # unix time of the block that holds the commitment
    block: int
    since: float | None = None  # the date that counts; empty until the module was seen
    refused: str = ""


def fetch(url: str, timeout: float = 20) -> bytes:
    if not url.startswith(("https://", "http://")):
        raise ValueError("only http addresses")
    with urllib.request.urlopen(url, timeout=timeout) as r:  # noqa: S310
        return r.read(MAX_MODULE + 1)


class Register:
    """A folder: register.json plus one file per module. Published modules stay, whatever the author does."""

    def __init__(self, folder):
        self.dir = Path(folder)
        self.dir.mkdir(parents=True, exist_ok=True)
        self.book = self.dir / "register.json"
        old = json.loads(self.book.read_text()) if self.book.exists() else {"watching": None, "filings": []}
        self.watching: float | None = old["watching"]     # when this validator began to look
        self.filings = {d["digest"]: Filing(**d) for d in old["filings"]}

    def save(self) -> None:
        tmp = self.book.with_suffix(".tmp")
        tmp.write_text(json.dumps({"watching": self.watching, "filings": [asdict(f) for f in self.filings.values()]}, indent=1))
        os.replace(tmp, self.book)

    def path(self, d: str) -> Path:
        return self.dir / f"{d}.wasm"

    def note(self, d: str, hotkey: str, url: str, filed: float, block: int) -> None:
        if d not in self.filings:
            self.filings[d] = Filing(d, hotkey, url, filed, block)

    def collect(self, pubkey_of, now: float, grace: float, get=fetch) -> None:
        """Try to get every module we do not hold yet. Published late means dated late.

        That can only be said of filings made while we were looking. For older ones the chain's date stands."""
        if self.watching is None:
            self.watching = now
        for f in self.filings.values():
            if f.since is not None:
                continue
            try:
                module = get(f.url)
            except Exception:
                continue        # not there yet; ask again next time
            if digest(pubkey_of(f.hotkey), module) != f.digest:
                continue        # wrong file at that address
            self.path(f.digest).write_bytes(module)
            f.since = f.filed if now - f.filed <= grace or f.filed < self.watching else now
        self.save()

    def standing(self, before: float) -> list[Filing]:
        """Everything that counts for data younger than ``before``, oldest first."""
        ok = [f for f in self.filings.values() if f.since is not None and f.since < before]
        return sorted(ok, key=lambda f: (f.since, f.block, f.digest))

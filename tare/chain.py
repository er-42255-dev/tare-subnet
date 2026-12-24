"""Everything that touches the subnet's own chain. No other file imports bittensor."""
from __future__ import annotations

import bittensor as bt
from bittensor.keyfiles import Keypair

from . import feeds
from .register import unseal


def pubkey(hotkey: str) -> bytes:
    return bytes(Keypair(ss58_address=hotkey).public_key)


class Subnet:
    def __init__(self, network: str, netuid: int, wallet=None):
        self.sub, self.netuid, self.wallet = bt.Subtensor(network), netuid, wallet

    @property
    def height(self) -> int:
        return self.sub.block

    def when(self, block: int) -> float:
        return feeds.body_time(block, self.sub.endpoint)

    def file(self, sealed: bytes) -> None:
        call = bt.calls.Commitments.set_commitment(netuid=self.netuid, info={"fields": [[{f"Raw{len(sealed)}": "0x" + sealed.hex()}]]})
        r = self.sub.submit_call(call, self.wallet, signer="hotkey")
        if not r.success:
            raise RuntimeError(f"the chain did not take the filing: {r}")

    def filings(self):
        """(digest, hotkey, url, block) of every commitment that reads as a filing."""
        for hotkey, reg in self.sub.query_map(("Commitments", "CommitmentOf"), [self.netuid]):
            for field in reg["info"]["fields"]:
                for part in field if isinstance(field, (list, tuple)) else [field]:
                    got = unseal(_bytes(next(iter(part.values())))) if isinstance(part, dict) else None
                    if got:
                        yield got[0], str(hotkey), got[1], int(reg["block"])

    def uids(self) -> dict[str, int]:
        return {str(h): int(u) for u, h in self.sub.query_map(("SubtensorModule", "Keys"), [self.netuid])}

    def pay(self, weights: dict[int, int]) -> None:
        r = self.sub.execute(bt.SetWeights(netuid=self.netuid, uids=list(weights), weights=[float(w) for w in weights.values()]), self.wallet)
        if not r.success:
            raise RuntimeError(f"weights refused: {r}")


def _bytes(v) -> bytes:
    if isinstance(v, str):
        return bytes.fromhex(v[2:]) if v.startswith("0x") else v.encode("latin-1")
    return bytes(v)

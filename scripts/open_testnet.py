"""Opens the Tare subnet on the public testnet, from your own wallet, and prints its number.

First make a wallet, and write its words down on paper:

    btcli wallet create --wallet tare --wallet-hotkey owner

    python scripts/open_testnet.py --wallet tare --hotkey owner           what it costs; sends nothing
    python scripts/open_testnet.py --wallet tare --hotkey owner --yes     opens it

Test TAO comes from people in the Bittensor Discord. Only the testnet or a chain on this machine is accepted.
"""
import argparse
import sys

import bittensor as bt

ALLOWED = ("test", "ws://127.0.0.1", "ws://localhost")


class Opening:
    def __init__(self, network: str, wallet):
        self.chain, self.wallet = bt.Subtensor(network), wallet
        self.me = wallet.coldkeypub.ss58_address

    def owned(self) -> list[int]:
        return [int(n) for n, who in self.chain.query_map(("SubtensorModule", "SubnetOwner")) if str(who) == self.me]

    def bill(self) -> str:
        have, price = self.chain.read("balance", coldkey_ss58=self.me), self.chain.read("subnet_registration_cost")
        return f"address  {self.me}\nyou have {have}\nit costs {price}"

    def open(self) -> int:
        r = self.chain.execute(bt.RegisterSubnet(hotkey_ss58=self.wallet.hotkey.ss58_address), self.wallet)
        got = self.owned()          # the chain is the receipt
        if not got:
            sys.exit(f"The subnet was not opened: {str(r)[:300]}")
        return max(got)

    def start(self, n: int) -> str:
        r = self.chain.execute(bt.StartCall(netuid=n), self.wallet)
        return "started" if r.success else f"not started yet, run this again later ({str(r)[:160]})"


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--network", default="test")
    p.add_argument("--wallet", default="tare")
    p.add_argument("--hotkey", default="owner")
    p.add_argument("--path", default="~/.bittensor/wallets")
    p.add_argument("--yes", action="store_true")
    a = p.parse_args()
    if not (a.network == ALLOWED[0] or a.network.startswith(ALLOWED[1:])):
        sys.exit("This tool only opens subnets on the testnet or on your own machine.")
    o = Opening(a.network, bt.Wallet(name=a.wallet, hotkey=a.hotkey, path=a.path))
    had = o.owned()
    if not had:
        print(o.bill())
        if not a.yes:
            sys.exit("Nothing was sent. Add --yes to open the subnet.")
    n = max(had) if had else o.open()
    if a.yes:
        print(o.start(n))
    print(f"NetUID {n}")


if __name__ == "__main__":
    main()

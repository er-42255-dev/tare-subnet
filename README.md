# Tare

**File a better codec. Earn a royalty on every byte it saves. After 90 days it belongs to everyone.**

Tare is a Bittensor subnet for lossless compression, run like a small patent office.

1. **File.** An author puts the hash of a codec on the chain, then publishes the code.
2. **Wait.** The codec is weighed only on data that did not exist when it was filed.
3. **Weigh.** Each validator packs and unpacks the same random pieces in a sealed sandbox. One wrong byte and the day is void.
4. **Earn.** The author is paid for the bytes saved beyond every earlier filing, and only for those.
5. **Expire.** After 90 days the codec is free. It still counts as known, so nobody can file it again.

[**Try it in the browser**](https://er-42255-dev.github.io/tare-subnet/): it fetches Bittensor blocks that are under a minute old and weighs three codecs in front of you. [Video](https://er-42255-dev.github.io/tare-subnet/demo.mp4), two minutes.

Testnet NetUID: **812**. First weighed on 30 December 2026. What is filed and what it earned: [docs/TESTNET.md](docs/TESTNET.md)

## What it does today

Sixteen random segments from two hours of new main network blocks, 7.9 MB, weighed under the validator's rules:

| Filed | Codec | Bytes | New saving | Share of the pot |
|---|---|---|---|---|
| zero | LZMA, strongest setting | 673,090 | | |
| 1 | Mix, a general context mixer | 671,174 | 0.5% | 2.2% |
| 2 | Drift, stores how much each payment changed | 650,796 | 2.5% | 9.9% |
| 3 | **Season**, Drift with 50 old blocks in memory | **555,232** | **15.0%** | **59.8%** |
| | burned | | | 28.2% |

On the data as it is stored, without the anti-cheating step, all three together leave **22% fewer bytes than LZMA**. We checked again on 29 December with the modules filed on testnet and 150 newer blocks: 21.8%. More, including what did not work, is in [docs/MEASUREMENTS.md](docs/MEASUREMENTS.md).

## Run it

Python 3.10 or newer. Linux, macOS or WSL.

```
git clone https://github.com/er-42255-dev/tare-subnet && cd tare-subnet
pip install ".[build,test]"
sh codecs/build.sh                                 # C to wasm

tare weigh build/drift.wasm build/season.wasm      # the newest blocks, the validator's rules
python scripts/planting.py                         # our most dangerous attack, and what stops it
pytest -n 4
```

Use a codec on your own files. The file remembers which codec packed it.

```
tare squeeze events.bin events.tare --codec build/season.wasm
tare restore events.tare back.bin --codec build/season.wasm
```

## Write a codec

Any language that compiles to WebAssembly. Export a memory and four functions, import nothing, stay under 512 KB:

```c
unsigned char *src(void);        /* where the input goes  */
unsigned char *dst(void);        /* where the output is   */
unsigned pack(unsigned n);       /* n bytes in, returns bytes out */
unsigned unpack(unsigned n);
```

`codecs/drift.c` is a good place to start: 28 lines on top of the mixer. `python scripts/season.py` trains a fresh Season, because old ones wear off.

Then file it:

```
pip install ".[subnet]"
tare file mycodec.wasm --netuid 812 --url https://example.com/mycodec.wasm          # shows the digest
tare file mycodec.wasm --netuid 812 --url https://example.com/mycodec.wasm --yes    # files it; now publish
```

## Validate

```
tare validate --netuid 812 --wallet tare --hotkey default
```

A validator reads one day of blocks, draws 16 segments with a block hash, weighs all filings and sets weights. It repeats them every two hours, because the chain stops listening to a quiet validator. No GPU. Eight cores are plenty for the first dozens of filings.

To see a whole subnet on your own machine, with two validators, three authors and six kinds of cheats:

```
docker run -d --name tare_chain -p 127.0.0.1:9945:9944 ghcr.io/raofoundation/subtensor-localnet:devnet
python scripts/localnet.py --network ws://127.0.0.1:9945
```

It takes about 50 minutes, because it waits for main network blocks that do not exist yet. Our run is written up in [docs/LOCALNET.md](docs/LOCALNET.md). `scripts/open_testnet.py` is what opened NetUID 812 on the public testnet.

## Read more

- [Rules, attacks and open problems](docs/MECHANISM.md)
- [On the public testnet](docs/TESTNET.md)
- [Measurements](docs/MEASUREMENTS.md)
- [Who pays for this](docs/PITCH.md)

## Good to know

This is new work, made for the 2026 Bittensor Global Hackathon. On the public testnet every key is still ours, and there are no customers yet. The best codec is slow, about 50 KB a second. Only one kind of data is on the scale so far.

Filing zero contains the LZMA SDK by Igor Pavlov, which is in the public domain. Everything else is MIT.

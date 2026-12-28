# The subnet on a private chain

On 24 December 2026 we ran all of Tare on one machine: a fresh Subtensor chain in Docker, a subnet on it, nine authors and two validators. The chain was private. The data on the scale was not: both weighings used Bittensor main network blocks that did not exist when the codecs were filed.

This is not the public testnet. For that see [TESTNET.md](TESTNET.md).

## How it was set up

- Chain: `ghcr.io/raofoundation/subtensor-localnet:devnet`, started empty.
- The two validators, north and south, are separate processes. Each has its own keys and its own register folder, fetches blocks and modules itself, and sets its own weights.
- Keys come from public development seeds. They hold nothing.
- Sealed weights (commit-reveal) are switched off, because a private chain does not follow the randomness beacon that opens them.
- The clock runs faster than in the real rules, so that a term can end during the run:

| | This run | Real rules |
|---|---|---|
| Window | 100 blocks, 20 minutes | 7,200 blocks, one day |
| Segments per weighing | 4 of 25 blocks | 16 of 25 blocks |
| Term of a filing | 25 minutes | 90 days |
| Time to publish the module | 10 minutes | one day |

## First weighing

Anna filed a general context mixer, Boris filed Drift. Four cheats filed next to them.

Window: main network blocks 9,791,382 to 9,791,482. Lot: the hash of block 9,791,482, `0x23b537ac57a4f9b3…`. Segments start at 9,791,382, 9,791,407, 9,791,432, 9,791,457; 1,754,097 raw bytes.

| Filed | Author | Bytes | New saving | Weight | Why |
|---|---|---|---|---|---|
| | filing zero, LZMA | 121,195 | | | |
| 17:30:10 | anna | 120,414 | 1.04% | 4.2% | royalty |
| 17:30:11 | boris | 113,977 | 4.84% | 19.3% | royalty |
| 17:30:14 | liar | - | 0.00% | 0.0% | not lossless today: came back different |
| 17:30:15 | smuggler | - | 0.00% | 0.0% | not lossless today: unpack failed: unpack returned 0 bytes |
| 17:30:18 | hog | - | 0.00% | 0.0% | not lossless today: pack failed: out of fuel |
| 17:30:19 | hoarder | 1,754,101 | 0.00% | 0.0% | nothing new |
| | burned | | | 76.5% | |

Both validators read the same size for every filing and segment and set the same weights. Incentive on the chain: owner 76.5%, anna 4.2%, boris 19.3%.

The liar claims 100 bytes and cannot give the data back. The smuggler keeps the data in memory and finds an empty sandbox when it unpacks. The hog never stops and runs out of fuel. The hoarder carries an older piece of the chain inside its module, and that piece is not on the scale.

## Second weighing

Chen filed Season. A copycat then filed the same module, and a tweaker filed it with one empty section added, which gives it a new hash. By the time this window closed, the terms of Anna and Boris were over.

Window: main network blocks 9,791,501 to 9,791,601. Lot: the hash of block 9,791,601, `0x3e66cfb47b6e8ecd…`. Segments start at 9,791,501, 9,791,526, 9,791,551, 9,791,576; 1,683,074 raw bytes.

| Filed | Author | Bytes | New saving | Weight | Why |
|---|---|---|---|---|---|
| | filing zero, LZMA | 104,433 | | | |
| 17:30:10 | anna | 102,115 | 1.99% | 0.0% | term over, free for all |
| 17:30:11 | boris | 96,666 | 6.37% | 0.0% | term over, free for all |
| 17:30:14 | liar | - | 0.00% | 0.0% | not lossless today: came back different |
| 17:30:15 | smuggler | - | 0.00% | 0.0% | not lossless today: unpack failed: unpack returned 0 bytes |
| 17:30:18 | hog | - | 0.00% | 0.0% | not lossless today: pack failed: out of fuel |
| 17:30:19 | hoarder | 1,683,078 | 0.00% | 0.0% | nothing new |
| 17:54:04 | chen | 79,883 | 15.69% | 62.7% | royalty |
| 17:54:06 | copycat | 79,883 | 0.00% | 0.0% | nothing new |
| 17:54:08 | tweaker | 79,883 | 0.00% | 0.0% | nothing new |
| | burned | | | 37.3% | |

The validators agreed again. Incentive on the chain: owner 37.3%, chen 62.7%.

Anna and Boris no longer earn, but their codecs still count as known. Chen is paid only for what Season saves beyond them. The two copies add nothing and get nothing.

## What went wrong, and what it changed

During the run our script read the incentive 100 seconds after each weighing and found zeros. The chain ignores a validator that has been quiet for 13.9 epochs. On this fast chain an epoch is 10 blocks, so that is about 35 seconds. We had both validators send the stored weights of each weighing again, on the same chain, and read the incentive right away. Those are the numbers above. The script now reads it in time. We have not repeated the full run since.

The same rule would have hurt on a public network. There the limit is about 5,000 blocks, and a validator that speaks once per window of 7,200 blocks would be ignored for almost a third of the time. `tare validate` now repeats its weights every two hours, and a test covers it.

## Limits of this run

- One machine and one operator. The two validators share a processor and an internet connection, so this shows that the rules give one answer, not that strangers agree over a real network.
- The window is so short that its four slots are all weighed, so the draw decided nothing here. It only decided the noise.
- Four segments are few. The percentages move more than they would with sixteen; see [MEASUREMENTS.md](MEASUREMENTS.md) for those.
- Nobody tried to manipulate stake.

## Repeat it

```
pip install ".[build,subnet]"
sh codecs/build.sh
docker run -d --name tare_chain -p 127.0.0.1:9945:9944 ghcr.io/raofoundation/subtensor-localnet:devnet
python scripts/localnet.py --network ws://127.0.0.1:9945
```

It takes about 50 minutes and uses the newest blocks, so your numbers will differ. The full result of our run is in [localnet.json](localnet.json).

## Log

```
17:30:03 subnet 2 is open
17:30:10 anna filed e4e8bab140ef
17:30:11 boris filed ada7404fbd36
17:30:14 liar filed 33aee90380f3
17:30:15 smuggler filed e359d71cda43
17:30:18 hog filed 857799eca6ba
17:30:19 hoarder filed 0cd4e61bbad8
17:31:03 first weighing: blocks 9791382 to 9791482, none of them exists yet
17:52:10 first weighing: both validators pay the same: True
17:52:11   anna      saved   1.04%  paid  royalty (ok)
17:52:11   boris     saved   4.84%  paid  royalty (ok)
17:52:11   liar      saved   0.00%  nothing  not lossless today (came back different)
17:52:11   smuggler  saved   0.00%  nothing  not lossless today (unpack failed: unpack returned 0 bytes)
17:52:11   hog       saved   0.00%  nothing  not lossless today (pack failed: out of fuel)
17:52:11   hoarder   saved   0.00%  nothing  nothing new (ok)
17:54:04 chen filed b17a92f90932
17:54:06 copycat filed e6bd24423f25
17:54:08 tweaker filed e7a6cef6d253
17:54:49 second weighing: blocks 9791501 to 9791601, none of them exists yet
18:16:34 second weighing: both validators pay the same: True
18:16:34   anna      saved   1.99%  nothing  term over, free for all (ok)
18:16:34   boris     saved   6.37%  nothing  term over, free for all (ok)
18:16:34   liar      saved   0.00%  nothing  not lossless today (came back different)
18:16:34   smuggler  saved   0.00%  nothing  not lossless today (unpack failed: unpack returned 0 bytes)
18:16:34   hog       saved   0.00%  nothing  not lossless today (pack failed: out of fuel)
18:16:34   hoarder   saved   0.00%  nothing  nothing new (ok)
18:16:34   chen      saved  15.69%  paid  royalty (ok)
18:16:34   copycat   saved   0.00%  nothing  nothing new (ok)
18:16:34   tweaker   saved   0.00%  nothing  nothing new (ok)
18:18:27 first weighing: weights {'owner': 50134, 'anna': 2725, 'boris': 12676}, incentive on chain {}
18:18:27 second weighing: weights {'owner': 24419, 'chen': 41116}, incentive on chain {}
```

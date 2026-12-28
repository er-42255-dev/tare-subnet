# Who pays for this

## The gap

Everyone compresses with a handful of general tools: gzip, zstd, LZMA. They know nothing about your data. A codec that does know it can be far better. Meta's OpenZL, told about the format, packs a star catalogue 2.06 to 1 where zstd reaches 1.31 and xz 1.64 ([Meta, October 2025](https://engineering.fb.com/2025/10/06/developer-tools/openzl-open-source-format-aware-compression-framework/)).

Few companies have such a codec, because somebody has to write it for their format and nobody is paid to. A patent on it is slow and hard to enforce. An open-source release earns nothing. So the work is not done.

Tare pays for it. An author files a codec, and for 90 days earns according to the bytes it saves beyond everything filed before. Then it is free for everyone, forever.

## Who buys

We sell to people who keep or move a lot of one kind of data and pay by the byte.

| Buyer | What a byte costs them today |
|---|---|
| Archives of logs, sensors and measurements | $0.023 per GB and month on S3 Standard, $0.09 per GB to send out ([AWS](https://aws.amazon.com/s3/pricing/), us-east-1) |
| Genome archives | NCBI's read archive grew from 26 to 31 petabytes in one year, 2023 to 2024 |
| Devices on satellite links | about $3.15 per extra 1,000 bytes on an entry Iridium plan |

One petabyte on S3 Standard is about $23,000 a month. A codec that takes 20% off is worth $4,600 of that, every month, for each petabyte. Selling this by result is an accepted model: Granica advertises 20% to 50% lower data lake cost with "outcome-based pricing" ([granica.ai](https://granica.ai/crunch)).

**The offer.** The customer gives us a sample feed. We open a lane for it. Authors compete on data that arrives after they file. The customer runs the winner on its own machines, with no data leaving after that, and pays a share of the measured saving. The codec is a wasm file under 512 KB without any access to files or network, so a security team can let it in.

**Where the money goes.** Lane fees buy the subnet's token and pay for the validators' work. Emission pays the authors. If a lane saves nothing, that share is burned and the customer pays nothing.

## What we can show today

The first lane is Bittensor's own event record. We chose it because anyone can check it, and new data arrives every 12 seconds. As a business this lane is small: 140 MB a day costs almost nothing to store. It is there to prove the scale is fair.

On 16 random segments from two hours of new blocks, our two filed codecs together leave 17.5% fewer bytes than LZMA, weighed under the validator's rules. On the same bytes without reseeding, which is what a user would store, it is 22.2%. [Details](MEASUREMENTS.md).

## Why a subnet, and not a prize

- **The work is hard and the check is easy.** Finding a codec takes days. Weighing it takes seconds and has one right answer.
- **It never runs dry.** Data changes, so codecs age. Our best codec learned from 50 blocks. A month later the same recipe is 15% larger than when it was fresh.
- **Newcomers have a reason to come.** Royalties end. The holder of the best codec has to beat it again.

## Who else is there

- **Subnet 1, Apex**, has run lossless compression contests on matrices and on Wikipedia text. It showed that miners will do this work: 16,028 submissions in 61 days for the matrix contest ([Macrocosmos](https://macrocosmosai.substack.com/p/when-does-compression-improve-transfer)). There the data set is given and the leader takes the round. Tare weighs on data that is created after filing, splits pay by what each author added, and ends the claim after 90 days.
- **Subnet 85, Vidaio**, compresses video and may lose detail. Tare gives back every bit.
- **OpenZL** is a toolkit for writing such codecs. An OpenZL codec compiled to wasm would be welcome on the scale.

## Cost of running it

A validator needs about 22 seconds of one processor core per segment for our heaviest codec, packing and unpacking. Fifty such filings on 16 segments come to about five core hours a day, a quarter of an hour on 20 cores. Work grows with the number of filings, and the rule that ignores steps under 0.5% also makes useless filings pointless to submit.

## Getting there

1. **January 2027.** The event lane has been open on testnet, NetUID 812, since 28 December. Invite the authors who took part in Apex's contests to beat it.
2. **First quarter.** Add two public lanes with other shapes: weather station records and machine sensor logs. Ask five archive owners for a sample and tell them what the scale says.
3. **Second quarter.** One paying lane. Price: a fifth of the measured saving.
4. **After that.** Speed classes, so that a live stream can be a customer too.

## What we do not know yet

We have no customer and have not interviewed one. On testnet every filing is still our own. The winner is slow: about 50 KB a second. Most of what it saves on this lane comes from remembering old blocks. That is allowed, it is what a dictionary does, and a customer's data may offer less of it.

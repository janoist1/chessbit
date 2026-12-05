# MANIFEST -- chessbit node v1.0

Frozen 2026-11-28 by the hardware design session.

This directory is **immutable**. It is the only link between a physical PCB of this revision and the source that produced it, because the repository is not under version control. Do not edit any file here; bump the version instead. See `../../VERSIONS.md`.

## WARNING -- retroactive freeze

This revision was fabricated before the versioning scheme existed, so it is frozen retroactively and two guarantees do NOT hold for it:

- silkscreen version mismatch: the board carries ['chessbit node v1'], expected 'chessbit node v1.0'. Boards of this revision cannot be identified by silkscreen alone at MINOR granularity.
- Nothing proves the files here are byte-identical to what was uploaded to the fab. Treat the mapping from any order to this release as an assertion, not a fact.

Every later revision is frozen before fabrication and carries neither caveat.

## Note

The design physically built and brought up: 150 boards fabricated as JLCPCB order [redacted] (10 panels of 5x3 V-cut, 120x82 mm), 32 assembled and reading correctly. Frozen retroactively on 2026-11-28 from the working copy, after the versioning scheme was defined. Silkscreen reads 'chessbit node v1' without a MINOR field, which is why v2.0 makes the full version string mandatory. Note: DECISIONS.md D7 records '36 pads'; the measured count is 39, the difference being the two mounting-hole pads and one more -- the 39 here is parsed from the board, not copied from the record.

## Board

| | |
|---|---|
| Family | node |
| Version | v1.0 |
| Outline | 24.00 x 24.00 mm |
| Nets | 7 |
| Pads | 39 |
| Silkscreen version strings found | chessbit node v1 |
| DRC | clean (no errors) |
| kicad-cli | 9.0.6 |
| Generator command | `/Applications/KiCad/KiCad.app/Contents/Frameworks/Python.framework/Versions/Current/bin/python3 hardware/generator/generate_node_pcb.py --size 24 --out ../kicad/sensor-node/sensor-node.kicad_pcb` |

Nets: 3V3, CLK, DATA_IN, DATA_OUT, GND, LOAD, S

## Redaction, 2026-12-05

Before this repository was made public, the order number, invoice and
shipment tracking number were removed from this manifest's note and from
the copy of `VERSIONS.md` in this directory, and the hash table below was
recomputed so it stays self-consistent. They are personal commercial
records and live in the gitignored `hardware/ORDERS.local.md`.

**No design file was touched.** The board, the schematic, both generator
scripts, the gerbers, the BOM, the CPL and the DRC report are byte-for-byte
as frozen, and they are what reproducibility depends on. Only the two
contextual documents changed.

## Files

| File | Bytes | SHA-256 |
|---|---|---|
| `sensor-node.kicad_pcb` | 118984 | `11cbd21cecb8709c89a05af55600c814b5fce4e56ff35b7036bdeaecfa75d2bb` |
| `sensor-node.kicad_sch` | 47617 | `4cd86f5ca792b7593b7bbc87894a7a0d0769f2df963223d6fc8cbbea5f756c6f` |
| `sensor-node.kicad_pro` | 8364 | `e7f51919a0a45985d3d9ab88044ba9185a1b99e8795fd461a1496f5465613dd9` |
| `render-bottom.png` | 53185 | `097b539b351a6e0dfe9d7082c1542432d8c1b8e870648616e17d72a3e70eaa17` |
| `render-top.png` | 80877 | `753fd78ef8eb31245122ad6d61213bab163d5aee7fde12922b4380a34f332586` |
| `sensor-node-24mm-gerbers.zip` | 34660 | `400aaf43981f96ff059edb0309ff5512718b9ddf15cec418a834d80cd15183bb` |
| `sensor-node-bom.csv` | 333 | `d790f5fd9afd7a89583f90cc2b36b189cde9caabcadc8e52a8f6e1b5051b4327` |
| `sensor-node-cpl.csv` | 270 | `6df10c4ce934e8192bcfd445337c2be0e0741a94bd7ceef1e09e4b0820f4f7cc` |
| `gerbers/sensor-node-B_Cu.gbl` | 25487 | `c2310ba98fa8455e29b639b56f1a6b0bd0818eec7f4d2317c0dc99c33b458dd9` |
| `gerbers/sensor-node-B_Mask.gbs` | 978 | `a243542e1f846aa021e7cb03c14d9d55397545785cf023f3240dcde8f076c48e` |
| `gerbers/sensor-node-B_Silkscreen.gbo` | 491 | `29af7365f1fbf6d36ab30ec60302f5dffbc025155322fcd9408f5673c94eebf9` |
| `gerbers/sensor-node-Edge_Cuts.gm1` | 658 | `44fd4e17051a47e1ee567d398fc84848c76e540e58699209f34d2c55f9dcbfdb` |
| `gerbers/sensor-node-F_Cu.gtl` | 42659 | `4ccf5e0950d10a64847c7a7bfaf578fe160587e4dd87a798e48eebf39f637596` |
| `gerbers/sensor-node-F_Mask.gts` | 2783 | `3be4de452527f4a82c27f9012f1b3833b4cf14be7dd41224a83499e843428838` |
| `gerbers/sensor-node-F_Paste.gtp` | 2295 | `b7841ed34b5c170dd1ea6ba0d0900c2059da440159dd5524e10b16168a3b2922` |
| `gerbers/sensor-node-F_Silkscreen.gto` | 30808 | `21a450c08e502cd2d50c081fbeed5010fce84ade623977288862fb6b3969d6ec` |
| `gerbers/sensor-node-drl_map.gbr` | 44630 | `13d067fe61be3e461342fbbce999d4450c24d40a127a1f69303012716adc78a0` |
| `gerbers/sensor-node-job.gbrjob` | 2587 | `503b71dc194d94e619c1aaeadb57b387c4034eba7bf08b409c1fee710b18505d` |
| `gerbers/sensor-node.drl` | 748 | `437fc51a6349e5199321eb9f6f3c90fedfecc5f60311b97a482a663c0a232461` |
| `generate_node_pcb.py` | 16079 | `822b9f999aa1e4f87d759711e0464ccbef204fbf616c978142aac7fcd4241e6e` |
| `generate_node_sch.py` | 11170 | `a9b226230b200c44dee778c45c75d6a4a0b8a7e385b22a5f80c51ce4d78aaf24` |
| `bom.csv` | 2598 | `e456b51312b2e575e0f942c0885bac15748c8a5636f326309104ad95ac7e07db` |
| `DECISIONS.md` | 13507 | `51a862476fae3e83af6c934cd600453eefc7d008e616d67ef5d2b3939f5c305b` |
| `VERSIONS.md` | 12169 | `aab9ae18e7e316d007ffe463d07ef523edd2f59e6131189676a5b5d847619862` |

Verify this release at any time with:

```bash
cd hardware/releases/node-v1.0 && \
  shasum -a 256 -c <(awk -F'|' '/^\| `/ {gsub(/[` ]/,"",$2); gsub(/[` ]/,"",$4); print $4"  "$2}' MANIFEST.md)
```

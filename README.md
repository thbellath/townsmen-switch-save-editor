# Townsmen – A Kingdom Rebuilt (Nintendo Switch) — Save File Format & Editor

Documentation of the **HGSV** save file format used by *Townsmen – A Kingdom Rebuilt*
(HandyGames) on Nintendo Switch, plus a small Python script to edit **Gold** and **Crowns**
in your own save files.

As far as I can tell this format was not documented anywhere before, so this repo exists
mainly so the next person searching for it does not have to start from zero.

Tested and working on a real console (July 2026).

---

## ⚠️ Before you start

* This edits **your own single-player save on your own console**. Townsmen has no
  multiplayer and no leaderboards, so nobody else is affected.
* **Always keep a backup.** JKSV creates an automatic ZIP before every restore — keep at
  least one known-good copy somewhere safe.
* A save edit is not a freeze. Values go down again as you play; just re-run the script
  when you want to top up.

---

## Requirements

* Nintendo Switch running CFW (Atmosphère) with **JKSV**
* A PC with **Python 3** (no third-party packages needed — `zlib` and `struct` are stdlib)
* A way to move files between SD card and PC. Easiest without ejecting the card:
  boot into **Hekate → Tools → USB Tools → SD Card**, then connect via USB-C.

---

## Quick start

1. **In-game:** note your **exact** current Crowns and Gold. The script searches for these
   values, so they must match precisely.
2. Save the game and quit to the Switch menu.
3. **JKSV** — two things that trip people up:
   * Launch it in **full RAM mode** (hold **R** while starting a game) or it may crash.
   * Press **L + R + ZL + ZR** inside JKSV. Townsmen uses a **device save**, so it is
     hidden until you enable that mode.
4. Select Townsmen → **New** → create a backup.
5. Copy the backup folder to your PC and locate `save00` (see layout below).
6. Run the script on `data` and `map`.
7. Copy the two modified files back into `save00`, replacing the originals.
8. **JKSV → Restore**, start the game, done.

---

## Backup folder layout

```
JKSV/Townsmen/<BackupName>/
├── profile              # achievements — leave alone
├── profile.bak
├── last                 # points at the town folder — DO NOT DELETE
└── <UUID>/              # one folder per town, e.g. ea9a99f9-27b8-...
    ├── last             # contains the string "save00" — DO NOT DELETE
    ├── autosave00/      # autosave — ignore
    └── save00/          # the manual save
        ├── data         # <- edit (global resource counters)
        ├── map          # <- edit (HQ warehouse stock)
        ├── save         # leave alone
        └── thumbnail.jpg
```

There are **two** `last` files and both matter. Deleting the inner one makes the save
invisible in-game — that cost me an evening.

---

## The HGSV container format

Every Townsmen save file (`data`, `map`, `save`, `profile`) uses the same container:

| Offset | Size | Content |
|---|---|---|
| 0 | 4 | Magic `HGSV` (`48 47 53 56`) |
| 4 | 5 | Flag / type bytes — differ per file type, copy unchanged |
| 9 | 4 | `uint32` LE: **exact length of the zlib stream**, including its Adler-32 |
| 13 | n | zlib stream (starts `78 9C`, default compression) |
| end | 4 | Footer: 4-byte hash, algorithm unknown |

### Two pitfalls that will corrupt your save

**1. The size field is the FULL stream length.**
Not `len(compressed) - 4`. The game reads exactly `size_field` bytes and hands them to the
decompressor. Too small → truncated stream → save is invisible or the game crashes on load.
This one cost me several test cycles because the symptom looks like a checksum rejection.

**2. Keep the original footer.**
The last 4 bytes are *not* part of the zlib stream. Extract them with
`zlib.decompressobj().unused_data` and append them again when rebuilding.

I could not identify the footer's algorithm — CRC-32 (all common variants), CRC-32C,
Adler-32, FNV-1/1a, djb2, sdbm, Jenkins one-at-a-time, MurmurHash2/3 and xxHash32 were all
tested against the decompressed content, the compressed stream and the whole file, with no
match. **Good news: it doesn't matter.** The game loads modified content fine with the old
footer still attached, so it is evidently not validated on load.

### Where resources live

**`data`** (decompressed) stores global resource counters as a run of
`[id_byte][float32 LE]` pairs:

| ID | Resource |
|---|---|
| `0x01` | Crowns |
| `0x02` | Gold |
| `0x14`, `0x16`, `0x18`, `0x32`, … | other resources (wood, planks, stone, food, …) — not yet mapped |

So Crowns and Gold sit next to each other and can be located with the byte pattern:

```python
b'\x01' + struct.pack('<f', crowns) + b'\x02' + struct.pack('<f', gold)
```

**`map`** (decompressed) stores the HQ warehouse stock, with gold again as
`b'\x01' + float32` following the `building_hq_*` entry.

Change **both** files, otherwise the global counter and the warehouse disagree.

All values are **float32**. Gold `999999` and Crowns `9999` are tested and stable.

---

## Usage

```bash
python3 townsmen_save_editor.py --crowns-now 15 --gold-now 1500 \
                                --crowns 9999 --gold 999999 \
                                --dir /path/to/save00
```

By default the script writes `data.new` / `map.new` next to the originals. Add
`--in-place` to overwrite directly (it creates `.bak` copies first).

See `townsmen_save_editor.py` for the full script.

---

## Troubleshooting

| Symptom | Cause / fix |
|---|---|
| Save not listed in-game | A `last` file is missing (main folder or UUID folder). Inner one must contain `save00` |
| Game crashes on load | Size field wrong or footer missing — see the two pitfalls above |
| Townsmen missing in JKSV | Press L+R+ZL+ZR (device save mode) |
| JKSV crashes | Launch in full RAM mode (hold R while starting a game) |
| "Pattern not found" | Your current in-game values don't match exactly. Re-check them |
| Values drop again while playing | Expected — this is a save edit, not a memory freeze. Re-run it |

---

## Notes and open questions

* Tested on the Switch release of *Townsmen – A Kingdom Rebuilt*, sandbox map. The script
  searches by **pattern**, not fixed offsets, so it should survive other maps and versions —
  but I have only been able to test my own saves. Reports welcome.
* The remaining resource IDs could be mapped the same way: note an exact in-game amount,
  search for it as float32, read the preceding ID byte.
* The footer hash is still unidentified. Harmless in practice, but if anyone recognises it,
  I would like to know.

## Credits

Format reverse engineered in a single evening of very stubborn trial and error,
in collaboration with Claude (Anthropic). Everything here was verified on real hardware.

## License

MIT — do whatever you like with it.

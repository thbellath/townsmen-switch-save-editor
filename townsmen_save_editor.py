#!/usr/bin/env python3
"""
Townsmen - A Kingdom Rebuilt (Nintendo Switch)
Save editor for Gold and Crowns.

Works on the HGSV container format used by HandyGames' Townsmen.
See README.md for the format documentation.

Usage:
    python3 townsmen_save_editor.py --crowns-now 15 --gold-now 1500 \
                                    --crowns 9999 --gold 999999 \
                                    --dir /path/to/save00

Requires Python 3 only (zlib and struct are in the standard library).
"""

import argparse
import os
import shutil
import struct
import sys
import zlib


# ---------------------------------------------------------------- container

def load_hgsv(path):
    """Return (prefix, content, footer) of an HGSV file.

    prefix  = 9 header bytes (magic + type flags), copied through unchanged
    content = decompressed payload as a bytearray
    footer  = 4 trailing bytes after the zlib stream, copied through unchanged
    """
    with open(path, "rb") as fh:
        raw = fh.read()

    if raw[:4] != b"HGSV":
        raise ValueError(f"{path}: not an HGSV file (magic is {raw[:4]!r})")

    prefix = raw[:9]
    dec = zlib.decompressobj()
    content = dec.decompress(raw[13:])
    footer = dec.unused_data

    if len(footer) != 4:
        raise ValueError(
            f"{path}: expected a 4-byte footer, found {len(footer)}. "
            "File may be truncated."
        )

    return prefix, bytearray(content), footer


def save_hgsv(path, prefix, content, footer, level=6):
    """Rebuild an HGSV file.

    Two things matter here:
      * the size field is the FULL zlib stream length (not length - 4)
      * the original footer must be appended again
    Getting either wrong makes the game refuse or crash on the save.
    """
    compressed = zlib.compress(bytes(content), level)
    size_field = struct.pack("<I", len(compressed))

    with open(path, "wb") as fh:
        fh.write(prefix + size_field + compressed + footer)


def verify(path):
    """Sanity check: re-read a written file and confirm the size field matches."""
    with open(path, "rb") as fh:
        raw = fh.read()
    size_field = struct.unpack("<I", raw[9:13])[0]
    dec = zlib.decompressobj()
    dec.decompress(raw[13:])
    stream_len = len(raw) - 13 - len(dec.unused_data)
    return size_field == stream_len, size_field, stream_len


# ---------------------------------------------------------------- editing

def f32(value):
    return struct.pack("<f", float(value))


def patch_data(path, out_path, crowns_now, gold_now, crowns_new, gold_new):
    """Global resource counters. Pattern: 01 <crowns f32> 02 <gold f32>."""
    prefix, content, footer = load_hgsv(path)

    pattern = b"\x01" + f32(crowns_now) + b"\x02" + f32(gold_now)
    pos = content.find(pattern)
    if pos == -1:
        raise LookupError(
            "Crowns/Gold pattern not found in 'data'. "
            "Do the --crowns-now / --gold-now values match the game exactly?"
        )
    if content.find(pattern, pos + 1) != -1:
        print("  note: pattern occurs more than once, patching the first match")

    content[pos + 1:pos + 5] = f32(crowns_new)
    content[pos + 6:pos + 10] = f32(gold_new)

    save_hgsv(out_path, prefix, content, footer)
    print(f"  data: crowns {crowns_now} -> {crowns_new}, "
          f"gold {gold_now} -> {gold_new}  (offset {pos})")


def patch_map(path, out_path, gold_now, gold_new):
    """HQ warehouse stock. Pattern: 01 <gold f32>."""
    prefix, content, footer = load_hgsv(path)

    pattern = b"\x01" + f32(gold_now)
    pos = content.find(pattern)
    if pos == -1:
        raise LookupError("Gold not found in 'map'. Check --gold-now.")

    content[pos + 1:pos + 5] = f32(gold_new)

    save_hgsv(out_path, prefix, content, footer)
    print(f"  map:  HQ gold {gold_now} -> {gold_new}  (offset {pos})")


# ---------------------------------------------------------------- cli

def main():
    ap = argparse.ArgumentParser(
        description="Edit Gold and Crowns in a Townsmen (Switch) save.",
        epilog="Back up your save first. JKSV's auto-ZIP is your friend.",
    )
    ap.add_argument("--dir", default=".",
                    help="folder containing 'data' and 'map' (your save00). Default: .")
    ap.add_argument("--crowns-now", type=float, required=True,
                    help="your CURRENT crowns, exactly as shown in game")
    ap.add_argument("--gold-now", type=float, required=True,
                    help="your CURRENT gold, exactly as shown in game")
    ap.add_argument("--crowns", type=float, default=9999.0,
                    help="new crowns value (default: 9999)")
    ap.add_argument("--gold", type=float, default=999999.0,
                    help="new gold value (default: 999999)")
    ap.add_argument("--in-place", action="store_true",
                    help="overwrite data/map directly (keeps .bak copies)")
    args = ap.parse_args()

    data_in = os.path.join(args.dir, "data")
    map_in = os.path.join(args.dir, "map")

    for path in (data_in, map_in):
        if not os.path.isfile(path):
            sys.exit(f"error: {path} not found. Point --dir at your save00 folder.")

    if args.in_place:
        for path in (data_in, map_in):
            shutil.copy2(path, path + ".bak")
        data_out, map_out = data_in, map_in
        print("Editing in place (.bak copies created):")
    else:
        data_out, map_out = data_in + ".new", map_in + ".new"
        print("Writing to .new files:")

    try:
        patch_data(data_in, data_out, args.crowns_now, args.gold_now,
                   args.crowns, args.gold)
        patch_map(map_in, map_out, args.gold_now, args.gold)
    except (LookupError, ValueError) as err:
        sys.exit(f"error: {err}")

    print("\nVerifying:")
    ok_all = True
    for path in (data_out, map_out):
        ok, size_field, stream_len = verify(path)
        ok_all &= ok
        state = "ok" if ok else "MISMATCH"
        print(f"  {os.path.basename(path)}: size field {size_field}, "
              f"stream {stream_len} -> {state}")

    if not ok_all:
        sys.exit("\nSomething is off. Do not copy these files to your console.")

    print("\nDone. Copy the files into save00, then restore with JKSV.")


if __name__ == "__main__":
    main()

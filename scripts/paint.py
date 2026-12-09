#!/usr/bin/env python3
"""Paint a 32x32 text design onto Pixel Commons.

Each line of the design is 32 characters: a hex digit 0-f is a palette
index, '.' leaves the pixel alone. Rows are split into PaintRow segments and
spread over the given gnokey key names so no key runs out of ink.

usage: scripts/paint.py art/cheers-mug.txt key1[,key2,...]
Environment: GNOKEY (path to gnokey), GNOKEY_HOME (keybase dir).
gnokey will prompt for each key's password.
"""
import os, re, subprocess, sys

PKG = "gno.land/r/nym-brieffactory001/pixelcommons/v1"
RPC = "https://rpc.onyx.testnets.gno.land:443"

def segments(lines):
    for y, row in enumerate(lines[:32]):
        row = row.rstrip("\n").ljust(32, ".")[:32]
        for m in re.finditer(r"[^.](?:[^.]|\.{1,3}(?=[^.]))*", row):
            yield m.start(), y, m.group()

def main():
    design, keys = sys.argv[1], sys.argv[2].split(",")
    gnokey = os.environ.get("GNOKEY", "gnokey")
    home = ["-home", os.environ["GNOKEY_HOME"]] if "GNOKEY_HOME" in os.environ else []
    ink = {k: 128 for k in keys}
    i = 0
    for x, y, seg in segments(open(design).readlines()):
        cost = sum(c != "." for c in seg)
        for _ in keys:
            if ink[keys[i % len(keys)]] >= cost:
                break
            i += 1
        key = keys[i % len(keys)]
        cmd = [gnokey, "maketx", "call", "-pkgpath", PKG, "-func", "PaintRow",
               "-args", str(x), "-args", str(y), "-args", seg,
               "-gas-fee", "100000ugnot", "-gas-wanted", "30000000", "-broadcast",
               "-chainid", "onyx-1", "-remote", RPC, *home, key]
        print(f"{key}: row {y} x={x} {seg}", flush=True)
        subprocess.run(cmd, check=False)
        ink[key] -= cost
        i += 1

if __name__ == "__main__":
    main()

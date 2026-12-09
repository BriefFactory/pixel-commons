![banner](docs/img/banner.png)

# 🎨 Pixel Commons

**A shared 32×32 pixel mural that lives entirely in gno.land chain state and draws itself as SVG inside gnoweb.** Anyone can paint. Every address has an ink well that refills one drop per block, so the wall belongs to whoever shows up and works together.

| | |
|---|---|
| **Live wall (gnoweb)** | https://onyx.testnets.gno.land/r/nym-brieffactory001/pixelcommons/v1 |
| **Realm path** | `gno.land/r/nym-brieffactory001/pixelcommons/v1` |
| **Chain** | onyx (`onyx-1`), RPC `https://rpc.onyx.testnets.gno.land:443` |
| **On-chain source** | https://onyx.testnets.gno.land/r/nym-brieffactory001/pixelcommons/v1$source |
| **Demo video** | [docs/demo.mp4](docs/demo.mp4) (under 2 minutes, captioned) |

> An earlier prototype of this realm is also on testnet at `gno.land/r/nym-brieffactory001/pixelcommons`. `v1` is the release: it adds the grid-layout time-lapse page. Use `v1`.

## What makes it fun

- **No frontend needed.** The realm's `Render()` turns 1,024 bytes of state into an SVG data URI that gnoweb shows directly. Open the realm path and you're looking at the wall.
- **Ink, not money.** Painting is free apart from gas. Each address holds up to **128 drops**, one per pixel, refilling **1 drop per block** (≈ 3.8 s). Nobody can flood the wall alone, but a group can.
- **Territory.** The realm remembers who last painted every pixel. The leaderboard ranks painters by pixels they currently hold, so painting over someone takes their ground.
- **Time-lapse.** Every 50 pixels painted, the realm saves a frame. The `:timelapse` page plays the wall's history as a strip of thumbnails.
- **Row strokes.** `PaintRow` paints up to 32 pixels in one transaction from a string of hex digits (`.` skips a pixel), so a whole drawing is a handful of transactions.

The wall on testnet currently shows a frothy tavern mug and "CHEERS", painted by four wallets with [scripts/paint.py](scripts/paint.py) from [art/cheers-mug.txt](art/cheers-mug.txt).

## Screenshots

| The shared 32×32 wall, rendered as SVG |
|---|
| ![The shared 32×32 wall, rendered as SVG](docs/img/wall.png) |

| Time-lapse from on-chain snapshots |
|---|
| ![Time-lapse from on-chain snapshots](docs/img/timelapse.png) |

| A painter page: strokes and ink |
|---|
| ![A painter page: strokes and ink](docs/img/painter.png) |

## Paint on testnet

Get testnet GNOT from the [faucet](https://faucet.gno.land), then:

```bash
R="-gas-fee 100000ugnot -gas-wanted 30000000 -broadcast -chainid onyx-1 -remote https://rpc.onyx.testnets.gno.land:443"
P=gno.land/r/nym-brieffactory001/pixelcommons/v1

# one red pixel at (5, 5)
gnokey maketx call -pkgpath $P -func Paint -args 5 -args 5 -args 8 $R mykey
# a row: red, red, skip, yellow, yellow starting at (10, 3)
gnokey maketx call -pkgpath $P -func PaintRow -args 10 -args 3 -args "88.aa" $R mykey
```

Or use the **Paint** forms on the page with the Adena wallet. The `:grid` page overlays coordinates.

### Palette (PICO-8)

| `0` | `1` | `2` | `3` | `4` | `5` | `6` | `7` |
|---|---|---|---|---|---|---|---|
| black | navy (background) | plum | green | brown | slate | silver | cream |
| **`8`** | **`9`** | **`a`** | **`b`** | **`c`** | **`d`** | **`e`** | **`f`** |
| red | orange | yellow | lime | sky | lavender | pink | peach |

### Paint a whole design

Write a 32-line text file where each character is a palette digit or `.`, then:

```bash
GNOKEY_HOME=~/.config/gno scripts/paint.py art/cheers-mug.txt key1,key2,key3
```

## How it works

```mermaid
flowchart LR
    U[wallet] -- "Paint / PaintRow" --> R[(pixelcommons realm)]
    R -- "ink check: min(128, ink + blocks since last stroke)" --> R
    R -- "canvas []byte, owner []int, painters, frames" --> S[(chain state)]
    G[gnoweb] -- "vm/qrender ':'" --> R
    R -- "Markdown + SVG data URI" --> G
```

### State

| Variable | Type | Meaning |
|---|---|---|
| `canvas` | `[]byte` (1024) | palette index per pixel |
| `owner` | `[]int` (1024) | index of the painter who last painted each pixel, −1 if untouched |
| `painters` | `avl.Tree` addr → `*Painter` | strokes, pixels held, ink and last-seen height |
| `snapshots` | `[]string` | up to 24 frames, 1024 hex digits each, one every 50 strokes |
| `recent` | `[]Stroke` | last 10 strokes for the feed |

Ink is computed lazily: `ink = min(128, stored + (height − lastSeen))`, so there is no per-block work and no keeper.

### Rendering

`svgURI` walks each row and merges runs of the same color into a single `<rect>`, which keeps the full-wall SVG small (typically a few KB) even at 512×512 px. The result is base64-encoded into a `data:image/svg+xml` URI, the one image type gnoweb's image filter allows inline. Territory pages reuse the same renderer with other painters' pixels dimmed.

### Public API

| Function | Kind |
|---|---|
| `Paint(cur, x, y, color int)` | crossing |
| `PaintRow(cur, x, y int, colors string)` | crossing |
| `Ink(addr) int64`, `PixelAt(x, y) int`, `Canvas() string`, `Strokes() int` | read |

### gnoweb pages

| Path | Page |
|---|---|
| `:` | the wall, counters, palette, Paint and PaintRow forms, territory leaderboard, recent strokes |
| `:grid` | the wall with a coordinate grid |
| `:timelapse` | saved frames, oldest to newest |
| `:painter/<g1address>` | one painter's ink, stats and territory map |

## Run and test locally

```bash
for b in gno gnokey gnodev; do
  curl -sSLo $b https://github.com/gnolang/gno/releases/download/v1.8.1-rc.1/${b}_linux_amd64 && chmod +x $b
done
git clone --depth 1 --branch v1.8.1-rc.1 https://github.com/gnolang/gno gno-src
export GNOROOT=$PWD/gno-src

cd realm
gno test -v .     # painting, territory transfer, ink limits and refill, validation, frames, every page
gno lint .
gnodev local .    # http://127.0.0.1:8888/r/nym-brieffactory001/pixelcommons/v1
```

## Deploy

```bash
gnokey maketx addpkg -pkgdir realm -pkgpath gno.land/r/<your-namespace>/pixelcommons/v1 \
  -gas-fee 100000ugnot -gas-wanted 95000000 -broadcast \
  -chainid onyx-1 -remote https://rpc.onyx.testnets.gno.land:443 <key>
```

If you deploy under another path, update `realmPath` in `render.gno` and `module` in `gnomod.toml`.

## Next steps

- Seasons: archive the wall and start fresh every N strokes.
- Team colors and alliance territory.
- An animated SVG time-lapse.

## License

MIT © Brief Factory. Built for the Gnome Tavern hackathon with AI-assisted tooling.

# Robot Bake Bread

[![make.fun bounty](https://make.fun/badge/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef.svg)](https://make.fun/c/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef)
[![rank](https://make.fun/badge/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef/janiyabautista613/robot-bake-bread-dec17/rank.svg)](https://make.fun/c/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef)
[![reward](https://make.fun/badge/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef/janiyabautista613/robot-bake-bread-dec17/reward.svg)](https://make.fun/c/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef)

A tiny, earnest kitchen robot — flour-dusted, chef hat slipping, arms
straining — proudly holds a hilariously lopsided sourdough loaf overhead:
one tall proud dome, the other side sagging and drooping with a dough drip.
One clear comic idea, readable at a glance.

![preview](preview.png)

## How it works

`main.py` is pure Python standard library (no Pillow, no assets). A small
supersampling rasterizer — scanline ellipses and polygons, thick round
strokes, Bézier outlines, vertical gradients — renders the scene at
2048×2048, box-downscales to 1024×1024 for anti-aliasing, and writes the
PNG with `zlib`/`struct`. Deterministic, runs in about a second.

## Run

```sh
python3 -P -s main.py   # writes /output/entry.png (or ./entry.png locally)
```

Output: 1024×1024 PNG, well under the 1 MiB cap.

## License

MIT — see [LICENSE](LICENSE).

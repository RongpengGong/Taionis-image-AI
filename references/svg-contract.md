# SVG contract for Taionis image-AI fragments

Coordinates: root `viewBox="0 0 W H"` equal to the reference image's pixel size (same for every fragment of a session). Output is `W*scale × H*scale` pt; y points down as in SVG.

## Supported

| SVG | Illustrator result |
|---|---|
| `path` (all commands incl. arcs, S/T), `rect` (rx/ry), `circle`, `ellipse`, `line`, `polyline`, `polygon` | `PathItem`, exact cubic anchors and handles |
| multiple subpaths in one `path` | `CompoundPathItem` (true holes; `fill-rule="evenodd"` honoured) |
| `fill`, `stroke`, `stroke-width`, `stroke-linecap/linejoin/miterlimit`, `stroke-dasharray` | native fill/stroke, dashes |
| `opacity`, `fill-opacity`, `stroke-opacity` | object opacity (different fill/stroke opacities are merged, with a warning) |
| `linearGradient`, `radialGradient` (stops, stop-opacity) | native gradient swatch; linear angle applied by rotating the fill. Gradient spans the object's bounds |
| `text` with `x`,`y` (baseline), `text-anchor`, `font-family/size/weight/style`, `fill`, `letter-spacing`, `transform` (rotate/translate/scale) | point text, anchored at the baseline |
| `tspan` without x/y: `baseline-shift="sub|super|<len>"`, `dy`, own font/fill | styled runs in the same text frame (sub/superscripts) |
| `tspan` with x/y | separate text object (one per line) |
| `g` with `id` | named `GroupItem`; `data-ai-layer="Name"` on a top-level `g` → named layer |
| `transform` (matrix, translate, scale, rotate, skew) | baked into path geometry exactly |
| `image href="relative/or/absolute.png"` (axis-aligned) | placed and embedded raster |

## Rejected (nothing is drawn)

`marker*`, `use`, `symbol`, `mask`, `filter`, `clip-path`, `pattern`, `textPath`, `foreignObject`, `data:` images, rotated images, duplicate ids, ids already sent in this session, a viewBox that differs from the session.

## Tips

- Arrows: draw the shaft as a path/line and the head as a small filled triangle.
- Rotated axis titles: `<text transform="rotate(-90 x y)" text-anchor="middle">`.
- Multi-colour words (logos): one `text` with coloured `tspan` runs.
- Paint order = file order; later fragments land on top. Layers created later sit above earlier layers.
- Chunk size: `--chunk 12` objects per Illustrator call gives visible progress; increase for speed.
- Fixing: `update` matches objects by id. A multi-line `<text>` becomes `id`, `id-2`, `id-3`… in Illustrator; resend the whole `<text>` to replace all of its lines.
- Colours: read them with `probe.py --colors` / `--grid` rather than estimating by eye.

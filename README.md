# Salzburg Alpine

An interactive 3D map demo of Salzburg and the Untersberg, built on MapTiler.

**Live demo:** https://dmter.github.io/salzburg-alpine-map/

## What's in it

| | |
|---|---|
| **Custom basemap** | Designed in MapTiler Map Designer, starting from *Outdoor* |
| **3D terrain** | MapTiler terrain-rgb, exaggerated ×1.4 |
| **3D buildings** | `fill-extrusion` on the MapTiler Planet `building` layer (`height`, `height_min`) |
| **glTF model** | A summit cross on the Salzburger Hochthron (1853 m), placed with `@maptiler/3d` |
| **Gaussian splat scan** | My own phone capture of the *Sphaera* on Kapitelplatz, georeferenced on the map as a glTF point cloud, plus a full splat viewer |
| **Guided tour** | Five views, each paired with the design decision visible there |
| **Style study** | [`style-study.html`](style-study.html): a second style for the same area, written by hand in the MapLibre style spec ([`style.json`](style.json)) |

## Design decisions

- **Calmer Outdoor map.** Hiking and cycling route overlays removed so terrain and settlements read first;
  warm paper background (`#F3EFE6`), muted woods (`#C3D4AE`), softer water that deepens with zoom
  (`#A7CDE0` → `#93C0D9`).
- **Decluttering for 3D.** Utility icons (bus stops, parking, food, shops) are hidden by default because in a
  tilted view they sit on top of the buildings. Sights, culture, castles, viewpoints and rail stations stay.
  Bus and rail stations share one layer in the style, so the filter is split in code.
- **One light direction.** 3D buildings are lit from the north-west (315°), matching the hillshade.
  Flat footprints share the extrusion colour, and the style's fake-3D "Building top" offset is switched off
  while real extrusions are on.
- **Symbolic scale for the model.** The summit cross is a 60-triangle, 5 KB `.glb` scaled ×15 (about 60 m tall) so it
  stays legible above the summit label from a mountain-scale camera. Its position comes from the highest terrain-rgb cell on the summit.
- **A scan placed by its walls.** The Sphaera was captured with Scaniverse (415,000 Gaussian splats, 103 MB `.ply`).
  The scan has real-world scale but no north, so `tools/sphaera_align.py` takes the building walls visible in the scan
  and fits them to the MapTiler building outlines around Kapitelplatz: rotation 238.5°, 84 % of wall points within
  1.5 m of an outline (the next-best rotation reaches 70 %). The fit also corrects the artwork point, which sits
  about 9 m off. On the map the scan is a 150,000-point glTF (2.4 MB, rotation baked in, heading 0); the viewer
  gets a 267,000-splat `.splat` (8.5 MB) cropped to 18 m around the sphere.
- **Street level belongs to the scan.** MapTiler building data stops at z15; overzoomed past ~z17 on exaggerated
  terrain the extrusions render as oversized walls, so they fade out by z17.5 and flat footprints take over.
- **Views centred on the free map.** Each tour view is padded by the size of the text panel, so its subject sits in
  the part of the map that stays visible. On phones the panel covers the lower part of the screen, so the summit step
  has its own camera, aimed at the cross from further back.

## Files

| File | What |
|---|---|
| `index.html` | The demo: MapTiler SDK JS 4.2.1, @maptiler/3d 4.0.1 |
| `models/summit-cross.glb` | The glTF model |
| `tools/make_summit_cross.py` | Generates the `.glb` (no dependencies; writes the glTF 2.0 container directly) |
| `models/sphaera-points.glb`, `models/sphaera.splat` | The Sphaera scan: point cloud for the map, Gaussian splat for the viewer |
| `tools/sphaera_align.py`, `tools/sphaera_export.py`, `tools/mvt.py` | Ground detection and wall-to-building fit (needs `numpy` and `MAPTILER_KEY`), export to GLB and `.splat`, a minimal vector-tile decoder. The raw 103 MB scan is not in the repo |
| `style-study.html`, `style.json` | Hand-written MapLibre style study (48 layers, contours, hillshade, custom icons) |
| `CHANGELOG.md` | Notable changes by date |

## Run locally

```bash
python3 -m http.server 8765
# open http://localhost:8765
```

## Workflow

The basemap was styled by hand in MapTiler Map Designer. The page code and the hand-written style were
built with an AI assistant (Claude) to speed up writing and checking code; design decisions, review and
tuning at each zoom level are mine.

## Data

© [MapTiler](https://www.maptiler.com/copyright/) © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright)

## License

[GNU General Public License v3.0](LICENSE)

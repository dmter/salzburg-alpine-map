# Changelog

Notable changes to this project, newest first. The format is based on
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/). The project has no numbered releases,
so entries are grouped by date.

## 2026-12-31

### Fixed

- Tour views are centred on the part of the map that the text panel leaves free.
- The summit cross stays in view on phones: the summit step has its own camera for small screens.

## 2026-12-30

### Fixed

- Style study: peaks without a height show only their name, with no empty height line.

## 2026-12-06

### Added

- GNU General Public License v3.0.

## 2026-11-30

### Added

- Tour step 5: my own scan of the *Sphaera* on Kapitelplatz, as a 150,000-point glTF on the map and a full
  Gaussian splat viewer.
- Scripts in `tools/` that georeference the scan against MapTiler building outlines and export it.

### Changed

- 3D buildings fade out by z17.5, where they rendered as oversized walls.

### Fixed

- Model heights are read again once the terrain under them has loaded.
- The camera's reference height is corrected on page load as well as after flights.
- The check after each flight compares bearings modulo 360.

## 2026-11-29

### Changed

- The text of tour step 4 names the model file, `summit-cross.glb`.

### Fixed

- The view no longer hangs about 2 km too high after flying from the Untersberg summit to the Old Town.

## 2026-11-28

### Changed

- The summit cross is scaled ×15 (about 60 m tall) so that it reads above the summit label.

### Fixed

- Tour step 4: the camera reaches the summit instead of stopping inside the slope.

## 2026-11-26

### Added

- First version: custom MapTiler basemap with 3D terrain and 3D buildings, a glTF summit cross, a guided
  four-step tour, and a hand-written MapLibre style study of the same area.

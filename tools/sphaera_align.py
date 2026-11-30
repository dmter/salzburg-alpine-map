"""Georeference the Sphaera scan: find ground level, then the rotation and shift that fit the walls in the
scan to MapTiler building outlines.  Usage:  MAPTILER_KEY=... python sphaera_align.py Altstadt-Sphaera.ply
Writes align.json, which sphaera_export.py reads.  Needs numpy."""
import json, math, sys
import numpy as np
import os; sys.path.insert(0, os.path.dirname(os.path.abspath(__file__))); import mvt

PLY = sys.argv[1]                      # raw Scaniverse export (.ply)
SPHAERA = (13.046050, 47.797384)

raw = open(PLY, "rb").read()
h = raw.index(b"end_header\n") + len(b"end_header\n")
props = [l.split()[-1].decode() for l in raw[:h].split(b"\n") if l.startswith(b"property")]
n = int([l for l in raw[:h].split(b"\n") if l.startswith(b"element vertex")][0].split()[-1])
A = np.frombuffer(raw, np.float32, n * len(props), h).reshape(n, len(props))
P = {p: i for i, p in enumerate(props)}

# y-down -> y-up (rotate 180 deg about X keeps handedness): (x, y, z) -> (x, -y, -z)
X, Y, Z = A[:, P["x"]], -A[:, P["y"]], -A[:, P["z"]]
op = 1 / (1 + np.exp(-A[:, P["opacity"]]))
col = 0.5 + 0.28209479 * A[:, [P["f_dc_0"], P["f_dc_1"], P["f_dc_2"]]]

gold = (col[:, 0] > 0.6) & (col[:, 1] > 0.45) & (col[:, 2] < 0.35) & (op > 0.5)
gx, gz = np.median(X[gold]), np.median(Z[gold])
print("gold centre (x,z):", round(gx, 2), round(gz, 2), " gold Y range", np.percentile(Y[gold], [2, 98]).round(2))

# ground: densest height layer in a ring 4-15 m around the sphere
r = np.hypot(X - gx, Z - gz)
ring = (r > 4) & (r < 15) & (op > 0.5)
hist, edges = np.histogram(Y[ring], bins=np.arange(-10, 10, 0.1))
ground = edges[hist.argmax()] + 0.05
print("ground Y:", round(ground, 2), " sphere bottom above ground:", round(np.percentile(Y[gold], 2) - ground, 2))

# wall points: 3-12 m above ground, 12-90 m from the sphere
wall = (Y > ground + 3) & (Y < ground + 12) & (r > 12) & (r < 90) & (op > 0.5)
wx, wz = X[wall] - gx, Z[wall] - gz
print("wall points:", wall.sum())
rng = np.random.default_rng(0)
idx = rng.choice(len(wx), min(25000, len(wx)), replace=False)
wx, wz = wx[idx], wz[idx]

# building outlines -> local metres (east, north) around the Sphaera
# building outlines from the MapTiler vector tile that contains the Sphaera (key from MAPTILER_KEY)
import os, gzip
tx_, ty_ = [int(v) for v in mvt.tile_xy(SPHAERA[0], SPHAERA[1], 14)]
data = mvt.fetch(f"https://api.maptiler.com/tiles/v3/14/{tx_}/{ty_}.pbf?key={os.environ['MAPTILER_KEY']}")
data = gzip.decompress(data) if data[:2] == b"\x1f\x8b" else data
L = mvt.decode(data)
B = {"tile": [14, tx_, ty_], "extent": L["building"]["extent"], "buildings": [f["rings"] for f in L["building"]["features"]]}
z, tx, ty = B["tile"]; ext = B["extent"]
m_per_deg_lat = 111132.0
m_per_deg_lon = 111320.0 * math.cos(math.radians(SPHAERA[1]))
CELL, HALF = 0.5, 120.0
N = int(2 * HALF / CELL)
grid = np.zeros((N, N), bool)
for rings in B["buildings"]:
    for ringpts in rings:
        pts = [mvt.to_lonlat(tx, ty, px, py, ext, z) for px, py in ringpts]
        en = [((lo - SPHAERA[0]) * m_per_deg_lon, (la - SPHAERA[1]) * m_per_deg_lat) for lo, la in pts]
        for (e0, n0), (e1, n1) in zip(en, en[1:]):
            L = max(1, int(math.hypot(e1 - e0, n1 - n0) / (CELL / 2)))
            for t in np.linspace(0, 1, L + 1):
                e, nn = e0 + t * (e1 - e0), n0 + t * (n1 - n0)
                i, j = int((e + HALF) / CELL), int((nn + HALF) / CELL)
                if 0 <= i < N and 0 <= j < N:
                    grid[i, j] = True
# tolerance band of +-1.5 m around each wall line
band = grid.copy()
for di in range(-3, 4):
    for dj in range(-3, 4):
        band |= np.roll(np.roll(grid, di, 0), dj, 1)


def score(theta, de, dn):
    # model frame: east = x, north = -z ; rotate by theta (counter-clockwise, degrees) about up
    c, s = math.cos(math.radians(theta)), math.sin(math.radians(theta))
    e0, n0 = wx, -wz
    e = c * e0 - s * n0 + de
    nn = s * e0 + c * n0 + dn
    i = ((e + HALF) / CELL).astype(int); j = ((nn + HALF) / CELL).astype(int)
    ok = (i >= 0) & (i < N) & (j >= 0) & (j < N)
    return band[i[ok], j[ok]].mean() if ok.any() else 0


# rotation search every 2 degrees with a +-15 m shift window, then a fine search around the winner
res = []
for t in range(0, 360, 2):
    b = max((score(t, de, dn), de, dn) for de in np.arange(-15, 15.1, 1.5) for dn in np.arange(-15, 15.1, 1.5))
    res.append((b[0], t, b[1], b[2]))
res.sort(reverse=True)
far = [r for r in res if min(abs(r[1] - res[0][1]), 360 - abs(r[1] - res[0][1])) > 20]
print("best: %.3f at %d deg; best rotation >20 deg away: %.3f" % (res[0][0], res[0][1], far[0][0]))
s0, t0, de0, dn0 = res[0]
best = (0, 0, 0, 0)
for t in np.arange(t0 - 2, t0 + 2.01, 0.25):
    for de in np.arange(de0 - 2, de0 + 2.01, 0.25):
        for dn in np.arange(dn0 - 2, dn0 + 2.01, 0.25):
            s = score(t, de, dn)
            if s > best[0]:
                best = (s, t, de, dn)
print("refined: score %.3f theta %.2f east %.2f north %.2f" % best)
json.dump({"theta": float(best[1]), "shift_e": float(best[2]), "shift_n": float(best[3]), "ground": float(ground),
           "gx": float(gx), "gz": float(gz), "score": float(best[0])}, open("align.json", "w"))

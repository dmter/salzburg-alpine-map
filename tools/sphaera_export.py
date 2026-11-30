"""Usage: python sphaera_export.py Altstadt-Sphaera.ply ../models [align.json]
Export the aligned Sphaera scan as (1) a coloured point-cloud GLB for the map, (2) a compact .splat for a splat viewer."""
import json, math, struct, sys
import numpy as np

PLY, OUT = sys.argv[1], sys.argv[2]          # input .ply, output folder (models/)
A_JSON = sys.argv[3] if len(sys.argv) > 3 else "align.json"
a = json.load(open(A_JSON))

raw = open(PLY, "rb").read()
h = raw.index(b"end_header\n") + len(b"end_header\n")
props = [l.split()[-1].decode() for l in raw[:h].split(b"\n") if l.startswith(b"property")]
n = int([l for l in raw[:h].split(b"\n") if l.startswith(b"element vertex")][0].split()[-1])
D = np.frombuffer(raw, np.float32, n * len(props), h).reshape(n, len(props))
P = {p: i for i, p in enumerate(props)}

# scan frame (y down) -> upright, centred on the sphere, ground at 0, rotated so that x = east, -z = north
x, y, z = D[:, P["x"]], -D[:, P["y"]], -D[:, P["z"]]
x, z, y = x - a["gx"], z - a["gz"], y - a["ground"]
th = math.radians(a["theta"])
c, s = math.cos(th), math.sin(th)
e0, n0 = x, -z
east = c * e0 - s * n0
north = s * e0 + c * n0
pos = np.stack([east, y, -north], 1).astype(np.float32)     # glTF axes: x east, y up, z south

opacity = 1 / (1 + np.exp(-D[:, P["opacity"]]))
rgb = np.clip(0.5 + 0.28209479 * D[:, [P["f_dc_0"], P["f_dc_1"], P["f_dc_2"]]], 0, 1)
scale = np.exp(D[:, [P["scale_0"], P["scale_1"], P["scale_2"]]])

r = np.hypot(east, north)
keep = (r < 32) & (y > -1.0) & (y < 22) & (scale.max(1) < 1.5)
print("splats kept for crop:", keep.sum(), "of", n)

# ---------------- 1. point cloud GLB (opaque, well-defined splats only) ----------------
pc = keep & (opacity > 0.55) & (scale.max(1) < 0.25)
pts, cols = pos[pc], (rgb[pc] * 255).round().astype(np.uint8)
if len(pts) > 260000:
    sel = np.random.default_rng(1).choice(len(pts), 260000, replace=False)
    pts, cols = pts[sel], cols[sel]
cols4 = np.concatenate([cols, np.full((len(cols), 1), 255, np.uint8)], 1)
pos_b, col_b = pts.tobytes(), cols4.tobytes()
gltf = {
    "asset": {"version": "2.0", "generator": "export.py (Sphaera scan)"},
    "scene": 0, "scenes": [{"nodes": [0]}],
    "nodes": [{"mesh": 0, "name": "sphaera-points"}],
    "meshes": [{"name": "sphaera-points", "primitives": [{"attributes": {"POSITION": 0, "COLOR_0": 1}, "mode": 0}]}],
    "accessors": [
        {"bufferView": 0, "componentType": 5126, "count": len(pts), "type": "VEC3",
         "min": pts.min(0).tolist(), "max": pts.max(0).tolist()},
        {"bufferView": 1, "componentType": 5121, "normalized": True, "count": len(pts), "type": "VEC4"}],
    "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": len(pos_b), "target": 34962},
                    {"buffer": 0, "byteOffset": len(pos_b), "byteLength": len(col_b), "target": 34962}],
    "buffers": [{"byteLength": len(pos_b) + len(col_b)}],
}
js = json.dumps(gltf, separators=(",", ":")).encode(); js += b" " * ((4 - len(js) % 4) % 4)
binb = pos_b + col_b; binb += b"\0" * ((4 - len(binb) % 4) % 4)
with open(f"{OUT}/sphaera-points.glb", "wb") as f:
    f.write(struct.pack("<4sII", b"glTF", 2, 12 + 8 + len(js) + 8 + len(binb)))
    f.write(struct.pack("<I4s", len(js), b"JSON") + js)
    f.write(struct.pack("<I4s", len(binb), b"BIN\0") + binb)
print("points:", len(pts))

# ---------------- 2. .splat (32 bytes per splat: pos f32x3, scale f32x3, rgba u8x4, quat u8x4) ----------------
# the viewer gets a tighter crop: the plaza rim was only captured in passing and renders as blur
sp = (r < 18) & (y > -1.0) & (y < 14) & (scale.max(1) < 1.0) & (opacity > 0.05)
q = D[sp][:, [P["rot_0"], P["rot_1"], P["rot_2"], P["rot_3"]]].astype(np.float64)   # w, x, y, z
q /= np.linalg.norm(q, axis=1, keepdims=True)
# same rotation as the positions: R = Ry(heading) * Rx(180)  (Rx(180): y -> -y, z -> -z)
qx = np.array([0.0, 1.0, 0.0, 0.0])                    # 180 deg about X
half = th / 2                                          # positions above: (x, z) -> (x cos t + z sin t, -x sin t + z cos t) == Ry(+t)
qy = np.array([math.cos(half), 0.0, math.sin(half), 0.0])


def qmul(a, b):
    aw, ax, ay, az = a[..., 0], a[..., 1], a[..., 2], a[..., 3]
    bw, bx, by, bz = b[..., 0], b[..., 1], b[..., 2], b[..., 3]
    return np.stack([aw*bw - ax*bx - ay*by - az*bz, aw*bx + ax*bw + ay*bz - az*by,
                     aw*by - ax*bz + ay*bw + az*bx, aw*bz + ax*by - ay*bx + az*bw], -1)


qr = qmul(qmul(np.broadcast_to(qy, q.shape), np.broadcast_to(qx, q.shape)), q)
order = np.argsort(-(scale[sp].prod(1) * opacity[sp]))   # big, opaque splats first (as in the .splat convention)
P3, S3 = pos[sp][order], scale[sp][order].astype(np.float32)
RGBA = np.concatenate([rgb[sp], opacity[sp][:, None]], 1)[order]
RGBA = (RGBA * 255).round().clip(0, 255).astype(np.uint8)
Q = (qr[order] * 128 + 128).round().clip(0, 255).astype(np.uint8)
rec = np.zeros(len(P3), dtype=[("p", "<f4", 3), ("s", "<f4", 3), ("c", "u1", 4), ("q", "u1", 4)])
rec["p"], rec["s"], rec["c"], rec["q"] = P3, S3, RGBA, Q
rec.tofile(f"{OUT}/sphaera.splat")
print("splats:", len(rec))

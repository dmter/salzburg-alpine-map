"""
Prepare a Gaussian-splat .ply (e.g. a Scaniverse export, in metres) for the
MapTiler GeoSplats SDK when it is loaded directly as a static file.

GeoSplats places a raw .ply at the SplatModel `center` with its own internal
units. Calibrated on 2026-11-29 against OpenStreetMap at Kapitelplatz,
Salzburg (a 62.1 m test bar from the Sphaera ended on the Kapitelschwemme):

    GeoSplats frame:  x = east, y = up, z = south
    scale:            1 metre  ->  cos(latitude) / 1024 units

This script:
  1. rotates the capture so its up axis becomes +y (--up),
  2. turns it about the vertical axis so it faces the right way (--yaw, degrees,
     clockwise seen from above),
  3. optionally keeps only splats within --crop metres (horizontal) of the object
     and above --floor metres, to drop the surroundings of the scan,
  4. moves the origin to the centre of the object's base, so `center` in the page
     is the object's real footprint and snapToTerrain puts it on the ground,
  5. scales positions and splat sizes to GeoSplats units,
  6. keeps colour (DC term) and drops higher-order spherical harmonics, which
     would need rotating too; this also makes the file ~3x smaller.

Usage:
    python3 tools/prepare_splat.py capture.ply models/sphaera.ply \
        --lat 47.7973834 --up y --yaw 0 --crop 6

No dependencies.
"""
import argparse, math, struct, sys

P = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
P.add_argument("src"); P.add_argument("dst")
P.add_argument("--lat", type=float, required=True, help="latitude of the object (degrees)")
P.add_argument("--up", default="y", choices=["y", "-y", "z", "-z"], help="up axis of the input")
P.add_argument("--yaw", type=float, default=0.0, help="rotation about the vertical axis, degrees clockwise")
P.add_argument("--crop", type=float, default=None, help="keep splats within this horizontal radius (m)")
P.add_argument("--floor", type=float, default=None, help="drop splats lower than this (m above the lowest kept splat)")
P.add_argument("--max-splats", type=int, default=None, help="keep at most this many (largest opacity first)")
A = P.parse_args()

TYPES = {"float": ("f", 4), "float32": ("f", 4), "double": ("d", 8), "uchar": ("B", 1),
         "uint8": ("B", 1), "int": ("i", 4), "int32": ("i", 4), "uint": ("I", 4), "short": ("h", 2), "ushort": ("H", 2)}

# ------------------------------------------------------------------ read
with open(A.src, "rb") as f:
    if f.readline().strip() != b"ply":
        sys.exit("not a .ply file")
    fmt, n, props = None, 0, []
    while True:
        line = f.readline().decode("ascii", "replace").strip()
        if line.startswith("format"):
            fmt = line.split()[1]
        elif line.startswith("element"):
            _, name, count = line.split()
            if name == "vertex":
                n = int(count)
            elif int(count) > 0:
                sys.exit(f"unsupported extra element: {name}")
        elif line.startswith("property") and "list" not in line:
            _, t, name = line.split()
            props.append((name, TYPES[t]))
        elif line == "end_header":
            break
    if fmt != "binary_little_endian":
        sys.exit(f"unsupported ply format: {fmt}")
    rec = "<" + "".join(t[0] for _, t in props)
    size = struct.calcsize(rec)
    names = [p for p, _ in props]
    need = ["x", "y", "z", "f_dc_0", "f_dc_1", "f_dc_2", "opacity",
            "scale_0", "scale_1", "scale_2", "rot_0", "rot_1", "rot_2", "rot_3"]
    missing = [k for k in need if k not in names]
    if missing:
        sys.exit(f"not a Gaussian splat .ply, missing: {missing}")
    idx = [names.index(k) for k in need]
    data = f.read(n * size)
rows = [tuple(v[i] for i in idx) for v in struct.iter_unpack(rec, data[: n * size])]
print(f"read {len(rows)} splats, {len(names)} properties each")

# ------------------------------------------------------------------ rotation
def qmul(a, b):
    aw, ax, ay, az = a; bw, bx, by, bz = b
    return (aw*bw - ax*bx - ay*by - az*bz, aw*bx + ax*bw + ay*bz - az*by,
            aw*by - ax*bz + ay*bw + az*bx, aw*bz + ax*by - ay*bx + az*bw)

def qaxis(axis, deg):
    h = math.radians(deg) / 2; s = math.sin(h)
    return (math.cos(h), axis[0]*s, axis[1]*s, axis[2]*s)

def qrot(q, v):
    w, x, y, z = qmul(qmul(q, (0, *v)), (q[0], -q[1], -q[2], -q[3]))
    return (x, y, z)

# 1) bring the input's up axis to +y
Q = {"y": (1, 0, 0, 0), "-y": qaxis((1, 0, 0), 180),
     "z": qaxis((1, 0, 0), -90), "-z": qaxis((1, 0, 0), 90)}[A.up]
# 2) yaw: clockwise seen from above (+y up, so a negative turn about +y)
Q = qmul(qaxis((0, 1, 0), -A.yaw), Q)

out = []
for x, y, z, r, g, b, op, s0, s1, s2, q0, q1, q2, q3 in rows:
    p = qrot(Q, (x, y, z))
    qn = math.sqrt(q0*q0 + q1*q1 + q2*q2 + q3*q3) or 1.0
    q = qmul(Q, (q0/qn, q1/qn, q2/qn, q3/qn))
    out.append([*p, r, g, b, op, s0, s1, s2, *q])

# ------------------------------------------------------------------ crop + base
def median(v):
    v = sorted(v); return v[len(v)//2]
cx, cz = median([o[0] for o in out]), median([o[2] for o in out])
if A.crop:
    out = [o for o in out if math.hypot(o[0]-cx, o[2]-cz) <= A.crop]
if A.floor is not None:
    y0 = min(o[1] for o in out)
    out = [o for o in out if o[1] >= y0 + A.floor]
if A.max_splats and len(out) > A.max_splats:
    out.sort(key=lambda o: o[6], reverse=True); out = out[: A.max_splats]
if not out:
    sys.exit("nothing left after cropping")
# base centre: horizontal centre of the lowest 5 % of splats, at their height
ys = sorted(o[1] for o in out); ycut = ys[max(0, len(ys)//20)]
low = [o for o in out if o[1] <= ycut]
bx, bz = sum(o[0] for o in low)/len(low), sum(o[2] for o in low)/len(low)
by = ys[len(ys)//200] if len(ys) > 200 else ys[0]

# ------------------------------------------------------------------ scale + write
K = math.cos(math.radians(A.lat)) / 1024.0
lnK = math.log(K)
ext = [max(o[i] for o in out) - min(o[i] for o in out) for i in (0, 1, 2)]
hdr = ["ply", "format binary_little_endian 1.0", f"element vertex {len(out)}"] + \
      [f"property float {k}" for k in need] + ["end_header"]
with open(A.dst, "wb") as f:
    f.write(("\n".join(hdr) + "\n").encode())
    for o in out:
        x, y, z = (o[0]-bx)*K, (o[1]-by)*K, (o[2]-bz)*K
        f.write(struct.pack("<14f", x, y, z, o[3], o[4], o[5], o[6],
                            o[7]+lnK, o[8]+lnK, o[9]+lnK, o[10], o[11], o[12], o[13]))
print(f"wrote {len(out)} splats -> {A.dst}")
print(f"object size (m): east-west {ext[0]:.1f}, height {ext[1]:.1f}, north-south {ext[2]:.1f}")

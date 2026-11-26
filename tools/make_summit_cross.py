"""Build a low-poly summit cross (Gipfelkreuz) as a binary glTF (.glb).

No dependencies: the glTF 2.0 container is written by hand so every byte is
accounted for. The model is Y-up, in metres, with its origin at the foot of
the cairn, so it sits on the terrain when placed with AltitudeReference.GROUND.

Usage:  python3 tools/make_summit_cross.py models/summit-cross.glb
"""
import json
import struct
import sys

# (name, rgba, list of boxes) -- each box is (xmin, xmax, ymin, ymax, zmin, zmax) in metres
PARTS = [
    ("wood", (0.42, 0.29, 0.18, 1.0), [
        (-0.12, 0.12, 0.45, 5.6, -0.12, 0.12),    # upright post
        (-1.35, 1.35, 3.70, 3.95, -0.11, 0.11),   # cross beam
    ]),
    ("stone", (0.61, 0.59, 0.55, 1.0), [
        (-0.70, 0.70, 0.00, 0.30, -0.70, 0.70),   # cairn, lower course
        (-0.45, 0.45, 0.30, 0.50, -0.45, 0.45),   # cairn, upper course
    ]),
    ("metal", (0.80, 0.66, 0.33, 1.0), [
        (-0.16, 0.16, 5.60, 5.72, -0.16, 0.16),   # cap on the post
    ]),
]


def box_faces(xmin, xmax, ymin, ymax, zmin, zmax):
    """Six faces, each as (normal, four corners in counter-clockwise order seen from outside)."""
    return [
        ((1, 0, 0),  [(xmax, ymin, zmax), (xmax, ymin, zmin), (xmax, ymax, zmin), (xmax, ymax, zmax)]),
        ((-1, 0, 0), [(xmin, ymin, zmin), (xmin, ymin, zmax), (xmin, ymax, zmax), (xmin, ymax, zmin)]),
        ((0, 1, 0),  [(xmin, ymax, zmax), (xmax, ymax, zmax), (xmax, ymax, zmin), (xmin, ymax, zmin)]),
        ((0, -1, 0), [(xmin, ymin, zmin), (xmax, ymin, zmin), (xmax, ymin, zmax), (xmin, ymin, zmax)]),
        ((0, 0, 1),  [(xmin, ymin, zmax), (xmax, ymin, zmax), (xmax, ymax, zmax), (xmin, ymax, zmax)]),
        ((0, 0, -1), [(xmax, ymin, zmin), (xmin, ymin, zmin), (xmin, ymax, zmin), (xmax, ymax, zmin)]),
    ]


def pad4(b, fill=b"\x00"):
    return b + fill * ((4 - len(b) % 4) % 4)


def build(path):
    bin_blob = b""
    buffer_views, accessors, materials, primitives = [], [], [], []

    def add_view(data, target):
        nonlocal bin_blob
        offset = len(bin_blob)
        bin_blob = pad4(bin_blob + data)
        buffer_views.append({"buffer": 0, "byteOffset": offset, "byteLength": len(data), "target": target})
        return len(buffer_views) - 1

    for name, rgba, boxes in PARTS:
        pos, nrm, idx = [], [], []
        for b in boxes:
            for normal, quad in box_faces(*b):
                base = len(pos)
                pos.extend(quad)
                nrm.extend([normal] * 4)
                idx.extend([base, base + 1, base + 2, base, base + 2, base + 3])

        pos_bytes = b"".join(struct.pack("<3f", *p) for p in pos)
        nrm_bytes = b"".join(struct.pack("<3f", *n) for n in nrm)
        idx_bytes = b"".join(struct.pack("<H", i) for i in idx)

        pv = add_view(pos_bytes, 34962)
        nv = add_view(nrm_bytes, 34962)
        iv = add_view(idx_bytes, 34963)

        accessors.append({"bufferView": pv, "componentType": 5126, "count": len(pos), "type": "VEC3",
                          "min": [min(p[i] for p in pos) for i in range(3)],
                          "max": [max(p[i] for p in pos) for i in range(3)]})
        pa = len(accessors) - 1
        accessors.append({"bufferView": nv, "componentType": 5126, "count": len(nrm), "type": "VEC3"})
        na = len(accessors) - 1
        accessors.append({"bufferView": iv, "componentType": 5123, "count": len(idx), "type": "SCALAR"})
        ia = len(accessors) - 1

        materials.append({"name": name, "pbrMetallicRoughness": {
            "baseColorFactor": list(rgba),
            "metallicFactor": 0.6 if name == "metal" else 0.0,
            "roughnessFactor": 0.45 if name == "metal" else 0.9}})
        primitives.append({"attributes": {"POSITION": pa, "NORMAL": na}, "indices": ia,
                           "material": len(materials) - 1})

    gltf = {
        "asset": {"version": "2.0", "generator": "make_summit_cross.py"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0, "name": "summit-cross"}],
        "meshes": [{"name": "summit-cross", "primitives": primitives}],
        "materials": materials,
        "accessors": accessors,
        "bufferViews": buffer_views,
        "buffers": [{"byteLength": len(bin_blob)}],
    }

    json_chunk = pad4(json.dumps(gltf, separators=(",", ":")).encode(), b" ")
    total = 12 + 8 + len(json_chunk) + 8 + len(bin_blob)
    with open(path, "wb") as f:
        f.write(struct.pack("<4sII", b"glTF", 2, total))
        f.write(struct.pack("<I4s", len(json_chunk), b"JSON") + json_chunk)
        f.write(struct.pack("<I4s", len(bin_blob), b"BIN\x00") + bin_blob)
    print(f"wrote {path}: {total} bytes, {sum(a['count'] for a in accessors if a['type'] == 'SCALAR') // 3} triangles")


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else "models/summit-cross.glb")

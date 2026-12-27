"""Pure-Python GLB inspector (no engine, no third-party deps).

Cross-checks the source .glb files the UE import consumed: joint counts per
skin, animation clip names and durations, triangle totals. Output is a JSON
report and a short table.

  python unreal\\tools\\inspect_glb.py [glb_dir]
"""

import json
import os
import struct
import sys

JSON_CHUNK = 0x4E4F534A


def read_glb(path):
    with open(path, "rb") as handle:
        magic, version, length = struct.unpack("<4sII", handle.read(12))
        if magic != b"glTF":
            raise ValueError("not a glb: %s" % path)
        while handle.tell() < length:
            chunk_len, chunk_type = struct.unpack("<II", handle.read(8))
            data = handle.read(chunk_len)
            if chunk_type == JSON_CHUNK:
                return json.loads(data.decode("utf-8"))
    raise ValueError("no JSON chunk in %s" % path)


def triangles(gltf):
    total = 0
    for mesh in gltf.get("meshes", []):
        for prim in mesh.get("primitives", []):
            indices = prim.get("indices")
            if indices is not None:
                total += gltf["accessors"][indices]["count"] // 3
            else:
                positions = prim.get("attributes", {}).get("POSITION")
                if positions is not None:
                    total += gltf["accessors"][positions]["count"] // 3
    return total


def clip_duration(gltf, anim):
    longest = 0.0
    for sampler in anim.get("samplers", []):
        accessor = gltf["accessors"][sampler["input"]]
        top = accessor.get("max")
        if top:
            longest = max(longest, float(top[0]))
    return longest


def inspect(path):
    gltf = read_glb(path)
    nodes = gltf.get("nodes", [])
    skins = gltf.get("skins", [])
    joints = []
    for skin in skins:
        names = [nodes[j].get("name", "joint%d" % j) for j in skin.get("joints", [])]
        joints.append({"count": len(names), "names": names})
    clips = [
        {"name": a.get("name", ""), "seconds": round(clip_duration(gltf, a), 4)}
        for a in gltf.get("animations", [])
    ]
    return {
        "file": os.path.basename(path),
        "bytes": os.path.getsize(path),
        "nodes": len(nodes),
        "meshes": len(gltf.get("meshes", [])),
        "materials": len(gltf.get("materials", [])),
        "triangles": triangles(gltf),
        "skins": joints,
        "clips": clips,
    }


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else "godot/assets/models"
    report = []
    for name in sorted(os.listdir(root)):
        if name.lower().endswith(".glb"):
            report.append(inspect(os.path.join(root, name)))

    out = os.environ.get(
        "VB_GLB_REPORT", os.path.join(os.environ.get("TEMP", "."), "glb_report.json")
    )
    with open(out, "w", encoding="utf-8") as handle:
        json.dump(report, handle, indent=2, ensure_ascii=False)

    for row in report:
        sk = ", ".join(str(s["count"]) for s in row["skins"]) or "-"
        clips = ", ".join("%s=%.2fs" % (c["name"], c["seconds"]) for c in row["clips"])
        print("%-28s joints=%-4s tris=%-8d clips: %s"
              % (row["file"], sk, row["triangles"], clips or "-"))
    print("\nreport: %s" % out)


if __name__ == "__main__":
    main()

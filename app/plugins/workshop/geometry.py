"""Short-lived, offline geometry worker. No Flask imports, database or credentials."""

import json
import math
import struct
import sys


def grid(tiles):
    """One metre per tile. The room origins and marker heights are estimates."""
    rooms = {}
    for uid, tile in tiles.items():
        name = tile["room"]
        if name not in rooms:
            i = len(rooms)
            rooms[name] = dict(
                id=f"grid-{i}",
                building="A",
                floor="0",
                elevation=0,
                name=name,
                x=(i % 5) * 13,
                z=(i // 5) * 13,
                width=12,
                depth=12,
                height=3,
                anchors=[],
                shelves=[],
            )
        rooms[name]["anchors"].append(dict(uid=uid, x=tile["x"] - 0.5, z=tile["y"] - 0.5, y=1))
    return dict(version=1, units="m", rooms=list(rooms.values()))


def glb(plan):
    """Share one indexed unit cube across the nodes of all rooms (Y up)."""
    vertices = [v for i in range(8) for v in (i & 1, (i >> 1) & 1, (i >> 2) & 1)]
    indices = [
        0,
        2,
        1,
        1,
        2,
        3,
        4,
        5,
        6,
        6,
        5,
        7,
        0,
        1,
        4,
        4,
        1,
        5,
        2,
        6,
        3,
        3,
        6,
        7,
        0,
        4,
        2,
        2,
        4,
        6,
        1,
        3,
        5,
        5,
        3,
        7,
    ]
    buffer = struct.pack("<24f36H", *vertices, *indices)
    colors = [[0.57, 0.69, 0.65, 1], [0.12, 0.36, 0.29, 1], [1, 0.44, 0.03, 1], [0.69, 0.78, 0.74, 1]]
    nodes, roots = [], []
    doc = dict(
        asset=dict(version="2.0", generator="Store Organizer"),
        scene=0,
        scenes=[dict(nodes=roots)],
        nodes=nodes,
        materials=[
            dict(
                doubleSided=True,
                pbrMetallicRoughness=dict(baseColorFactor=c, metallicFactor=0, roughnessFactor=0.85),
            )
            for c in colors
        ],
        meshes=[
            dict(primitives=[dict(attributes=dict(POSITION=0), indices=1, material=i)])
            for i in range(len(colors))
        ],
        buffers=[dict(byteLength=len(buffer))],
        bufferViews=[
            dict(buffer=0, byteLength=96, target=34962),
            dict(buffer=0, byteOffset=96, byteLength=72, target=34963),
        ],
        accessors=[
            dict(bufferView=0, componentType=5126, count=8, type="VEC3", min=[0, 0, 0], max=[1, 1, 1]),
            dict(bufferView=1, componentType=5123, count=36, type="SCALAR"),
        ],
    )
    buildings, floors = {}, {}
    for r in plan["rooms"]:
        children = []
        building = r["building"]
        level = (building, r["floor"])
        if building not in buildings:
            buildings[building] = []
            roots.append(len(nodes))
            nodes.append(dict(name=building, children=buildings[building]))
        if level not in floors:
            floors[level] = []
            buildings[building].append(len(nodes))
            nodes.append(
                dict(name=r["floor"], children=floors[level], translation=[0, r["elevation"], 0])
            )
        floors[level].append(len(nodes))
        nodes.append(
            dict(
                name=r["name"],
                children=children,
                translation=[r["x"], 0, r["z"]],
                extras=dict(room=r["id"]),
            )
        )

        def box(label, material, x, y, z, w, h, d, **extra):
            children.append(len(nodes))
            nodes.append(
                dict(name=label, mesh=material, translation=[x, y, z], scale=[w, h, d], extras=extra)
            )

        w, d, h = r["width"], r["depth"], r["height"]
        box("Floor", 0, 0, -0.05, 0, w, 0.05, d)
        box("Back", 3, 0, 0, -0.04, w, h, 0.04)
        box("Left", 3, -0.04, 0, 0, 0.04, h, d)
        for s in r["shelves"]:
            angle = s.get("yaw", 0)
            c, t = math.cos(angle), math.sin(angle)
            def component(u, y, width, height):
                dx, dz = u - s["width"]/2, -s["depth"]/2
                x = s["x"] + s["width"]/2 + c*dx - t*dz
                z = s["z"] + s["depth"]/2 + t*dx + c*dz
                box(s["name"], 1, x, s.get("y", 0) + y, z, width, height, s["depth"])
                nodes[-1]["rotation"] = [0, -math.sin(angle/2), 0, math.cos(angle/2)]
            for u in (0, s["width"] - .025):
                component(u, 0, .025, s["height"])
            for i in range(1, s["levels"] + 1):
                component(0, s["height"] * i / s["levels"] - .02, s["width"], .02)
        for o in r.get("objects", []):
            angle = o["yaw"]
            c, t = math.cos(angle), math.sin(angle)
            x = o["x"] - (o["width"] * c - o["depth"] * t) / 2
            z = o["z"] - (o["width"] * t + o["depth"] * c) / 2
            box(o["name"], 3 if o["kind"] in ("window", "wall") else 1,
                x, o["y"], z, o["width"], o["height"], o["depth"], id=o["id"], kind=o["kind"])
            nodes[-1]["rotation"] = [0, -math.sin(angle / 2), 0, math.cos(angle / 2)]
        for a in r["anchors"]:
            box(a["uid"], 2, a["x"] - 0.06, a["y"] - 0.06, a["z"] - 0.06, 0.12, 0.12, 0.12, uid=a["uid"])
    meta = json.dumps(doc, separators=(",", ":")).encode()
    meta += b" " * (-len(meta) % 4)
    return (
        struct.pack("<4sIII4s", b"glTF", 2, 28 + len(meta) + len(buffer), len(meta), b"JSON")
        + meta
        + struct.pack("<I4s", len(buffer), b"BIN\0")
        + buffer
    )


if __name__ == "__main__":
    import fcntl
    import resource

    with open(__file__, "rb") as gate:
        # A non-blocking advisory lock covers every Gunicorn worker in the container.
        fcntl.flock(gate, fcntl.LOCK_EX | fcntl.LOCK_NB)
        resource.setrlimit(resource.RLIMIT_CPU, (3, 3))
        resource.setrlimit(resource.RLIMIT_AS, (128 * 1024**2, 128 * 1024**2))
        source = json.loads(sys.stdin.buffer.read(512 * 1024 + 1))
        if sys.argv[1] == "grid":
            sys.stdout.buffer.write(json.dumps(grid(source)).encode())
        elif sys.argv[1] == "glb":
            sys.stdout.buffer.write(glb(source))

#!/usr/bin/env python3
"""
Generate ``models/fence_gate/model.obj``: the 3D model of the ``fence_gate`` element.

The gate leaf is made of round bars like ``fence_post`` (two uprights, two
rails and a diagonal brace from the bottom hinge corner to the top latch
corner) filled with chain-link mesh, textured like ``fence``.  Like the other
door models it is 0.9 m wide with the hinge side at x = 0, the origin at the
bottom-left corner and the bars centred in a 0.12 m deep frame space; it is
1.8 m tall, the default height of ``fence`` and ``fence_post``.

Usage:
    python scripts/gen_fence_gate_obj.py          # rewrites models/fence_gate/model.obj

Author: Krzysztof Bartczak
"""

import math
from pathlib import Path

WIDTH, HEIGHT, DEPTH = 0.9, 1.8, 0.12
BAR_DIAMETER = 0.07      # fence_post default diameter
MESH_THICKNESS = 0.02    # chain-link mesh panel
MESH_TILE = 0.06         # one diamond of landscape/chainlink.png, in metres
BAR_TILE = 0.5           # bar texture repeat along the bar, in metres
SEGMENTS = 16            # cylinder segments

OUT = Path(__file__).resolve().parent.parent / 'models' / 'fence_gate' / 'model.obj'


def _cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def _unit(v):
    length = math.sqrt(sum(c * c for c in v))
    return [c / length for c in v]


class ObjWriter:
    """Collects vertices (position + uv + normal, one index for all three) and faces."""

    def __init__(self):
        self.v, self.vt, self.vn, self.faces = [], [], [], []

    def vertex(self, position, uv, normal) -> int:
        self.v.append(position)
        self.vt.append(uv)
        self.vn.append(normal)
        return len(self.v)          # OBJ indices are 1-based

    def face(self, *indices):
        self.faces.append('f ' + ' '.join(f'{i}/{i}/{i}' for i in indices))

    def group(self, name, material):
        self.faces.append(f'\ng {name}\nusemtl {material}')

    def bar(self, start, end, radius):
        """Round bar (cylinder with flat ends) from ``start`` to ``end``; normals outwards."""
        axis = [e - s for s, e in zip(start, end)]
        length = math.sqrt(sum(c * c for c in axis))
        axis = [c / length for c in axis]
        helper = [0.0, 0.0, 1.0] if abs(axis[2]) < 0.9 else [1.0, 0.0, 0.0]
        u = _unit(_cross(axis, helper))
        w = _cross(axis, u)
        ring_start, ring_end, normals = [], [], []
        for s in range(SEGMENTS + 1):
            angle = 2 * math.pi * s / SEGMENTS
            n = [u[i] * math.cos(angle) + w[i] * math.sin(angle) for i in range(3)]
            normals.append(n)
            ring_start.append(self.vertex([start[i] + radius * n[i] for i in range(3)], (s / SEGMENTS, 0.0), n))
            ring_end.append(self.vertex([end[i] + radius * n[i] for i in range(3)],
                                        (s / SEGMENTS, length / BAR_TILE), n))
        for s in range(SEGMENTS):
            self.face(ring_start[s], ring_end[s + 1], ring_end[s])
            self.face(ring_start[s], ring_start[s + 1], ring_end[s + 1])
        # Flat ends
        for centre, normal, reverse in ((start, [-c for c in axis], True), (end, axis, False)):
            middle = self.vertex(list(centre), (0.5, 0.5), normal)
            ring = [self.vertex([centre[i] + radius * n[i] for i in range(3)],
                                (0.5 + 0.5 * math.cos(2 * math.pi * s / SEGMENTS),
                                 0.5 + 0.5 * math.sin(2 * math.pi * s / SEGMENTS)), normal)
                    for s, n in enumerate(normals)]
            for s in range(SEGMENTS):
                if reverse:
                    self.face(middle, ring[s + 1], ring[s])
                else:
                    self.face(middle, ring[s], ring[s + 1])

    def box(self, low, high, tile):
        """Axis-aligned box; the big faces (±Z) tile the texture every ``tile`` metres."""
        (x0, y0, z0), (x1, y1, z1) = low, high

        def quad(normal, corners, uv):
            self.face(*(self.vertex(list(p), uv(p), normal) for p in corners))

        quad([0, 0, -1], [(x0, y0, z0), (x0, y1, z0), (x1, y1, z0), (x1, y0, z0)], lambda p: (p[0] / tile, p[1] / tile))
        quad([0, 0, 1], [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], lambda p: (p[0] / tile, p[1] / tile))
        quad([-1, 0, 0], [(x0, y0, z0), (x0, y0, z1), (x0, y1, z1), (x0, y1, z0)], lambda p: (p[2] / tile, p[1] / tile))
        quad([1, 0, 0], [(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)], lambda p: (p[2] / tile, p[1] / tile))
        quad([0, -1, 0], [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], lambda p: (p[0] / tile, p[2] / tile))
        quad([0, 1, 0], [(x0, y1, z0), (x0, y1, z1), (x1, y1, z1), (x1, y1, z0)], lambda p: (p[0] / tile, p[2] / tile))

    def write(self, path: Path, header: str):
        lines = [header, 'mtllib model.mtl', '']
        lines += [f'v {x:.4f} {y:.4f} {z:.4f}' for x, y, z in self.v]
        lines += [''] + [f'vt {u:.4f} {v:.4f}' for u, v in self.vt]
        lines += [''] + [f'vn {x:.4f} {y:.4f} {z:.4f}' for x, y, z in self.vn]
        lines += self.faces + ['']
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('\n'.join(lines), encoding='utf-8')


def build() -> ObjWriter:
    r = BAR_DIAMETER / 2
    zc = DEPTH / 2
    obj = ObjWriter()
    obj.group('frame', 'post_mat')
    obj.bar((r, 0.0, zc), (r, HEIGHT, zc), r)                                  # hinge-side upright
    obj.bar((WIDTH - r, 0.0, zc), (WIDTH - r, HEIGHT, zc), r)                  # latch-side upright
    obj.bar((2 * r, r, zc), (WIDTH - 2 * r, r, zc), r)                         # bottom rail
    obj.bar((2 * r, HEIGHT - r, zc), (WIDTH - 2 * r, HEIGHT - r, zc), r)       # top rail
    obj.bar((2 * r, 2 * r, zc), (WIDTH - 2 * r, HEIGHT - 2 * r, zc), r)        # diagonal brace
    obj.group('mesh', 'mesh_mat')
    obj.box((2 * r, 2 * r, zc - MESH_THICKNESS / 2), (WIDTH - 2 * r, HEIGHT - 2 * r, zc + MESH_THICKNESS / 2),
            MESH_TILE)
    return obj


HEADER = f"""# Fence Gate - 3D model for Floor Planner (generated by scripts/gen_fence_gate_obj.py)
# {WIDTH} m wide x {HEIGHT} m tall, bars centred in a {DEPTH} m deep frame space.
# A gate leaf of round bars (like fence_post, diameter {BAR_DIAMETER} m): two uprights,
# two rails and a diagonal brace, filled with chain-link mesh (textured like fence).
# Units: meters  |  X = gate width (hinge side at x = 0), Y = height, Z = wall depth
#
# Parts:
#   post_mat - round bars
#   mesh_mat - chain-link mesh panel"""

if __name__ == '__main__':
    build().write(OUT, HEADER)
    print(f'written {OUT}')

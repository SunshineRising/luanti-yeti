#!/usr/bin/env python3
"""
Generate a low-poly Snow Yeti glTF Binary (.glb) model for Luanti.

Produces: models/yeti_yeti.glb
- ~300 triangle bipedal yeti mesh
- 13-bone skeleton
- Vertex skinning (proximity-based weights)
- 4 animations: Stand, Walk, Punch, Die
- Material referencing yeti_yeti_mesh.png

Uses only Python stdlib (struct, json, math).
"""

import struct
import json
import math
import os

# ─── GLB Writer Helpers ─────────────────────────────────────────────

def pack_float(values):
    return struct.pack(f'<{len(values)}f', *values)

def pack_ushort(values):
    return struct.pack(f'<{len(values)}H', *values)

def pack_ubyte(values):
    return struct.pack(f'<{len(values)}B', *values)

def align4(data):
    """Pad bytes to 4-byte alignment."""
    pad = (4 - len(data) % 4) % 4
    return data + b'\x00' * pad

def write_glb(filename, gltf_dict, bin_data):
    """Write a GLB file (glTF Binary container)."""
    json_str = json.dumps(gltf_dict, separators=(',', ':'))
    json_bytes = json_str.encode('utf-8')
    # Pad JSON to 4-byte alignment with spaces
    json_pad = (4 - len(json_bytes) % 4) % 4
    json_bytes += b' ' * json_pad
    # Pad bin to 4-byte alignment with zeros
    bin_pad = (4 - len(bin_data) % 4) % 4
    bin_data_padded = bin_data + b'\x00' * bin_pad

    total_length = 12 + 8 + len(json_bytes) + 8 + len(bin_data_padded)

    with open(filename, 'wb') as f:
        # GLB header
        f.write(struct.pack('<4sII', b'glTF', 2, total_length))
        # JSON chunk
        f.write(struct.pack('<I4s', len(json_bytes), b'JSON'))
        f.write(json_bytes)
        # BIN chunk
        f.write(struct.pack('<I4s', len(bin_data_padded), b'BIN\x00'))
        f.write(bin_data_padded)


# ─── Mesh Generation ────────────────────────────────────────────────

def make_box(cx, cy, cz, sx, sy, sz):
    """Create a box mesh centered at (cx,cy,cz) with half-extents (sx,sy,sz).
    Returns (vertices, triangles) where vertices are [x,y,z] and triangles are [i,j,k].
    """
    verts = []
    for dx in (-1, 1):
        for dy in (-1, 1):
            for dz in (-1, 1):
                verts.append([cx + dx * sx, cy + dy * sy, cz + dz * sz])
    # 6 faces, 2 triangles each = 12 triangles
    faces = [
        # -X face
        (0, 2, 6), (0, 6, 4),
        # +X face
        (1, 5, 7), (1, 7, 3),
        # -Y face
        (0, 1, 3), (0, 3, 2),
        # +Y face
        (4, 6, 7), (4, 7, 5),
        # -Z face
        (0, 4, 5), (0, 5, 1),
        # +Z face
        (2, 3, 7), (2, 7, 6),
    ]
    return verts, faces


def make_tapered_box(cx, cy, cz, sx_bot, sz_bot, sx_top, sz_top, sy):
    """Create a box tapered from bottom to top. Returns (verts, faces)."""
    verts = [
        # Bottom 4 vertices (y = cy - sy)
        [cx - sx_bot, cy - sy, cz - sz_bot],
        [cx + sx_bot, cy - sy, cz - sz_bot],
        [cx + sx_bot, cy - sy, cz + sz_bot],
        [cx - sx_bot, cy - sy, cz + sz_bot],
        # Top 4 vertices (y = cy + sy)
        [cx - sx_top, cy + sy, cz - sz_top],
        [cx + sx_top, cy + sy, cz - sz_top],
        [cx + sx_top, cy + sy, cz + sz_top],
        [cx - sx_top, cy + sy, cz + sz_top],
    ]
    faces = [
        (0, 1, 5), (0, 5, 4),  # front (-Z)
        (2, 3, 7), (2, 7, 6),  # back (+Z)
        (0, 4, 7), (0, 7, 3),  # left (-X)
        (1, 2, 6), (1, 6, 5),  # right (+X)
        (4, 5, 6), (4, 6, 7),  # top
        (0, 3, 2), (0, 2, 1),  # bottom
    ]
    return verts, faces


def merge_meshes(parts_with_bones):
    """Merge list of (verts, faces, bone_index, group_id) into single mesh.
    Returns (verts, faces, per_vertex_bone, per_vertex_group)."""
    all_verts = []
    all_faces = []
    all_bones = []
    all_groups = []
    offset = 0
    for verts, faces, bone_idx, group_id in parts_with_bones:
        all_verts.extend(verts)
        all_faces.extend([(a + offset, b + offset, c + offset) for a, b, c in faces])
        all_bones.extend([bone_idx] * len(verts))
        all_groups.extend([group_id] * len(verts))
        offset += len(verts)
    return all_verts, all_faces, all_bones, all_groups


def build_yeti_mesh():
    """Build the complete yeti mesh from box primitives.
    Returns (vertices, normals, faces, per_vertex_bone) - yeti standing upright,
    feet at y=0, facing -Z. Each vertex has a single bone assignment (no bleed).
    """
    # Each entry: (mesh_data, bone_index)
    # Bone indices: 0=Root, 1=Body, 2=Spine, 3=Chest, 4=Head,
    #   5=Arm_L, 6=Forearm_L, 7=Hand_L, 8=Arm_R, 9=Forearm_R, 10=Hand_R,
    #   11=Leg_L, 12=Shin_L, 13=Foot_L, 14=Leg_R, 15=Shin_R, 16=Foot_R
    parts = []

    # --- Torso (barrel-shaped, hunched) --- Group 0
    # Lower torso / pelvis area → Body bone (1)
    v, f = make_tapered_box(0, 0.9, 0, 0.35, 0.25, 0.40, 0.28, 0.25)
    parts.append((v, f, 1, 0))
    # Mid torso → Spine bone (2)
    v, f = make_tapered_box(0, 1.35, 0.02, 0.40, 0.28, 0.45, 0.30, 0.20)
    parts.append((v, f, 2, 0))
    # Upper torso / chest → Chest bone (3)
    v, f = make_tapered_box(0, 1.70, 0.05, 0.45, 0.30, 0.42, 0.27, 0.18)
    parts.append((v, f, 3, 0))

    # --- Head → Head bone (4) ---
    # Main head box → Group 1 (Head)
    v, f = make_box(0, 2.15, 0.03, 0.18, 0.16, 0.18)
    parts.append((v, f, 4, 1))
    # Brow ridge → Group 2 (Face)
    v, f = make_box(0, 2.20, -0.14, 0.20, 0.06, 0.05)
    parts.append((v, f, 4, 2))
    # Muzzle/snout → Group 2 (Face)
    v, f = make_box(0, 2.02, -0.05, 0.14, 0.06, 0.14)
    parts.append((v, f, 4, 2))

    # --- Left Arm --- Group 3 (Arms) / Group 4 (Hands)
    # Upper arm → Arm_L (5)
    v, f = make_tapered_box(-0.55, 1.55, 0.03, 0.12, 0.12, 0.10, 0.10, 0.22)
    parts.append((v, f, 5, 3))
    # Forearm → Forearm_L (6)
    v, f = make_tapered_box(-0.58, 1.10, 0.02, 0.10, 0.10, 0.09, 0.09, 0.22)
    parts.append((v, f, 6, 3))
    # Hand → Hand_L (7)
    v, f = make_box(-0.60, 0.75, 0.01, 0.11, 0.12, 0.08)
    parts.append((v, f, 7, 4))

    # --- Right Arm ---
    # Upper arm → Arm_R (8)
    v, f = make_tapered_box(0.55, 1.55, 0.03, 0.12, 0.12, 0.10, 0.10, 0.22)
    parts.append((v, f, 8, 3))
    # Forearm → Forearm_R (9)
    v, f = make_tapered_box(0.58, 1.10, 0.02, 0.10, 0.10, 0.09, 0.09, 0.22)
    parts.append((v, f, 9, 3))
    # Hand → Hand_R (10)
    v, f = make_box(0.60, 0.75, 0.01, 0.11, 0.12, 0.08)
    parts.append((v, f, 10, 4))

    # --- Left Leg --- Group 5 (Legs) / Group 6 (Feet)
    # Upper leg → Leg_L (11)
    v, f = make_tapered_box(-0.18, 0.45, 0, 0.14, 0.14, 0.12, 0.12, 0.22)
    parts.append((v, f, 11, 5))
    # Shin → Shin_L (12)
    v, f = make_tapered_box(-0.18, 0.15, -0.01, 0.12, 0.12, 0.13, 0.13, 0.15)
    parts.append((v, f, 12, 5))
    # Foot → Foot_L (13)
    v, f = make_box(-0.18, 0.04, -0.08, 0.14, 0.04, 0.18)
    parts.append((v, f, 13, 6))

    # --- Right Leg ---
    # Upper leg → Leg_R (14)
    v, f = make_tapered_box(0.18, 0.45, 0, 0.14, 0.14, 0.12, 0.12, 0.22)
    parts.append((v, f, 14, 5))
    # Shin → Shin_R (15)
    v, f = make_tapered_box(0.18, 0.15, -0.01, 0.12, 0.12, 0.13, 0.13, 0.15)
    parts.append((v, f, 15, 5))
    # Foot → Foot_R (16)
    v, f = make_box(0.18, 0.04, -0.08, 0.14, 0.04, 0.18)
    parts.append((v, f, 16, 6))

    # --- Fur tufts --- Group 7
    # Shoulder tufts → Chest bone (3)
    v, f = make_box(-0.50, 1.82, 0.02, 0.10, 0.06, 0.12)
    parts.append((v, f, 3, 7))
    v, f = make_box(0.50, 1.82, 0.02, 0.10, 0.06, 0.12)
    parts.append((v, f, 3, 7))
    # Chest tuft → Chest bone (3)
    v, f = make_box(0, 1.55, -0.28, 0.15, 0.10, 0.04)
    parts.append((v, f, 3, 7))
    # Back tuft → Spine bone (2)
    v, f = make_box(0, 1.60, 0.30, 0.12, 0.08, 0.04)
    parts.append((v, f, 2, 7))

    verts, faces, vert_bones, vert_groups = merge_meshes(parts)

    # Generate normals per-face (flat shading) by duplicating vertices
    out_verts = []
    out_normals = []
    out_faces = []
    out_bones = []
    out_groups = []
    idx = 0
    for a, b, c in faces:
        va, vb, vc = verts[a], verts[b], verts[c]
        # Compute face normal
        e1 = [vb[i] - va[i] for i in range(3)]
        e2 = [vc[i] - va[i] for i in range(3)]
        nx = e1[1] * e2[2] - e1[2] * e2[1]
        ny = e1[2] * e2[0] - e1[0] * e2[2]
        nz = e1[0] * e2[1] - e1[1] * e2[0]
        ln = math.sqrt(nx * nx + ny * ny + nz * nz)
        if ln > 0:
            nx /= ln; ny /= ln; nz /= ln
        out_verts.extend([va, vb, vc])
        out_normals.extend([[nx, ny, nz]] * 3)
        out_bones.extend([vert_bones[a], vert_bones[b], vert_bones[c]])
        out_groups.extend([vert_groups[a], vert_groups[b], vert_groups[c]])
        out_faces.append((idx, idx + 1, idx + 2))
        idx += 3

    return out_verts, out_normals, out_faces, out_bones, out_groups


# ─── Skeleton ───────────────────────────────────────────────────────

# Bone indices and hierarchy
BONES = [
    # (name, parent_index, head_position [x,y,z])
    ("Root",       -1,  [0, 0, 0]),
    ("Body",        0,  [0, 0.65, 0]),
    ("Spine",       1,  [0, 1.15, 0]),
    ("Chest",       2,  [0, 1.55, 0.03]),
    ("Head",        3,  [0, 1.95, 0.03]),
    ("Arm_L",       3,  [-0.48, 1.72, 0.03]),
    ("Forearm_L",   5,  [-0.56, 1.33, 0.02]),
    ("Hand_L",      6,  [-0.59, 0.88, 0.01]),
    ("Arm_R",       3,  [0.48, 1.72, 0.03]),
    ("Forearm_R",   8,  [0.56, 1.33, 0.02]),
    ("Hand_R",      9,  [0.59, 0.88, 0.01]),
    ("Leg_L",       1,  [-0.18, 0.65, 0]),
    ("Shin_L",     11,  [-0.18, 0.30, -0.01]),
    ("Foot_L",     12,  [-0.18, 0.04, -0.08]),
    ("Leg_R",       1,  [0.18, 0.65, 0]),
    ("Shin_R",     14,  [0.18, 0.30, -0.01]),
    ("Foot_R",     15,  [0.18, 0.04, -0.08]),
]

NUM_BONES = len(BONES)


def compute_inverse_bind_matrices():
    """Compute inverse bind matrix for each bone (translation only)."""
    matrices = []
    for name, parent, pos in BONES:
        # Inverse bind matrix = inverse of the bone's world transform
        # Since we only have translation, inverse is just negated translation
        # 4x4 column-major identity with translation
        m = [
            1, 0, 0, 0,
            0, 1, 0, 0,
            0, 0, 1, 0,
            -pos[0], -pos[1], -pos[2], 1,
        ]
        matrices.extend(m)
    return matrices


def assign_skin_weights_rigid(per_vertex_bone):
    """Assign rigid 1.0 weight per vertex — zero bleed between bones."""
    joints_data = []
    weights_data = []

    for bone_idx in per_vertex_bone:
        # Single bone, full weight — no blending
        joints_data.append([bone_idx, 0, 0, 0])
        weights_data.append([1.0, 0.0, 0.0, 0.0])

    return joints_data, weights_data


# ─── Animations ─────────────────────────────────────────────────────

def quat_from_euler(rx, ry, rz):
    """Euler XYZ (radians) to quaternion [x,y,z,w]."""
    cx, sx = math.cos(rx / 2), math.sin(rx / 2)
    cy, sy = math.cos(ry / 2), math.sin(ry / 2)
    cz, sz = math.cos(rz / 2), math.sin(rz / 2)
    return [
        sx * cy * cz - cx * sy * sz,
        cx * sy * cz + sx * cy * sz,
        cx * cy * sz - sx * sy * cz,
        cx * cy * cz + sx * sy * sz,
    ]


def lerp_quat(q1, q2, t):
    """Simple linear interpolation of quaternions (not slerp, fine for small angles)."""
    r = [q1[i] + (q2[i] - q1[i]) * t for i in range(4)]
    ln = math.sqrt(sum(x * x for x in r))
    return [x / ln for x in r]


def lerp_vec(v1, v2, t):
    return [v1[i] + (v2[i] - v1[i]) * t for i in range(len(v1))]


FPS = 15.0
IDENTITY_QUAT = [0, 0, 0, 1]


def build_animations():
    """Build a single merged animation on a continuous timeline.
    Luanti uses frame ranges into one timeline (like B3D), not separate clips.
    Frame layout matches init.lua:
      Stand: frames 1-40
      Walk:  frames 41-80
      Punch: frames 81-110
      Die:   frames 111-150
    Returns a single animation with all channels on absolute frame times.
    """
    all_channels = []

    # Helper: convert absolute frame number to time in seconds
    def ft(frame):
        return frame / FPS

    # ─── Stand (frames 1-40): Gentle breathing sway ───
    all_channels.append({
        'bone': 1, 'path': 'translation',
        'keyframes': [
            (ft(1), [0, 0.65, 0]),
            (ft(10), [0, 0.66, 0]),
            (ft(20), [0, 0.65, 0]),
            (ft(30), [0, 0.66, 0]),
            (ft(40), [0, 0.65, 0]),
        ]
    })
    all_channels.append({
        'bone': 3, 'path': 'rotation',
        'keyframes': [
            (ft(1), quat_from_euler(0, 0, 0)),
            (ft(10), quat_from_euler(0.03, 0, 0)),
            (ft(20), quat_from_euler(0, 0, 0)),
            (ft(30), quat_from_euler(0.03, 0, 0)),
            (ft(40), quat_from_euler(0, 0, 0)),
        ]
    })
    for bone_idx in [5, 8]:
        sign = -1 if bone_idx == 5 else 1
        all_channels.append({
            'bone': bone_idx, 'path': 'rotation',
            'keyframes': [
                (ft(1), quat_from_euler(0, 0, sign * 0.02)),
                (ft(20), quat_from_euler(0, 0, sign * -0.02)),
                (ft(40), quat_from_euler(0, 0, sign * 0.02)),
            ]
        })

    # ─── Walk (frames 41-80): Bipedal stride ───
    all_channels.append({
        'bone': 1, 'path': 'translation',
        'keyframes': [
            (ft(41), [0, 0.65, 0]),
            (ft(51), [0, 0.63, 0]),
            (ft(61), [0, 0.65, 0]),
            (ft(71), [0, 0.63, 0]),
            (ft(80), [0, 0.65, 0]),
        ]
    })
    all_channels.append({
        'bone': 11, 'path': 'rotation',
        'keyframes': [
            (ft(41), quat_from_euler(0, 0, 0)),
            (ft(51), quat_from_euler(-0.5, 0, 0)),
            (ft(61), quat_from_euler(0, 0, 0)),
            (ft(71), quat_from_euler(0.4, 0, 0)),
            (ft(80), quat_from_euler(0, 0, 0)),
        ]
    })
    all_channels.append({
        'bone': 12, 'path': 'rotation',
        'keyframes': [
            (ft(41), quat_from_euler(0, 0, 0)),
            (ft(51), quat_from_euler(0.4, 0, 0)),
            (ft(61), quat_from_euler(0, 0, 0)),
            (ft(71), quat_from_euler(0.2, 0, 0)),
            (ft(80), quat_from_euler(0, 0, 0)),
        ]
    })
    all_channels.append({
        'bone': 14, 'path': 'rotation',
        'keyframes': [
            (ft(41), quat_from_euler(0, 0, 0)),
            (ft(51), quat_from_euler(0.4, 0, 0)),
            (ft(61), quat_from_euler(0, 0, 0)),
            (ft(71), quat_from_euler(-0.5, 0, 0)),
            (ft(80), quat_from_euler(0, 0, 0)),
        ]
    })
    all_channels.append({
        'bone': 15, 'path': 'rotation',
        'keyframes': [
            (ft(41), quat_from_euler(0, 0, 0)),
            (ft(51), quat_from_euler(0.2, 0, 0)),
            (ft(61), quat_from_euler(0, 0, 0)),
            (ft(71), quat_from_euler(0.4, 0, 0)),
            (ft(80), quat_from_euler(0, 0, 0)),
        ]
    })
    all_channels.append({
        'bone': 5, 'path': 'rotation',
        'keyframes': [
            (ft(41), quat_from_euler(0, 0, 0)),
            (ft(51), quat_from_euler(0.4, 0, 0)),
            (ft(61), quat_from_euler(0, 0, 0)),
            (ft(71), quat_from_euler(-0.4, 0, 0)),
            (ft(80), quat_from_euler(0, 0, 0)),
        ]
    })
    all_channels.append({
        'bone': 8, 'path': 'rotation',
        'keyframes': [
            (ft(41), quat_from_euler(0, 0, 0)),
            (ft(51), quat_from_euler(-0.4, 0, 0)),
            (ft(61), quat_from_euler(0, 0, 0)),
            (ft(71), quat_from_euler(0.4, 0, 0)),
            (ft(80), quat_from_euler(0, 0, 0)),
        ]
    })
    all_channels.append({
        'bone': 2, 'path': 'rotation',
        'keyframes': [
            (ft(41), quat_from_euler(0, 0, 0)),
            (ft(51), quat_from_euler(0, 0.06, 0)),
            (ft(61), quat_from_euler(0, 0, 0)),
            (ft(71), quat_from_euler(0, -0.06, 0)),
            (ft(80), quat_from_euler(0, 0, 0)),
        ]
    })

    # ─── Punch (frames 81-110): Gorilla ground pound with full-body crouch ───
    # 81-86:  Wind-up — body rises, arms raise, chest leans back
    # 86-89:  Hold at peak — coiled stance
    # 89-94:  Explosive slam — deep crouch, arms slam, spine lunges forward
    # 94-110: Slow recovery back to rest
    # Arms: raise high then slam down hard
    for bone_idx in [5, 8]:
        all_channels.append({
            'bone': bone_idx, 'path': 'rotation',
            'keyframes': [
                (ft(81), quat_from_euler(0, 0, 0)),
                (ft(86), quat_from_euler(2.8, 0, 0)),
                (ft(89), quat_from_euler(2.9, 0, 0)),
                (ft(94), quat_from_euler(-1.4, 0, 0)),
                (ft(110), quat_from_euler(0, 0, 0)),
            ]
        })
    # Forearms: bend during raise, extend on slam
    for bone_idx in [6, 9]:
        all_channels.append({
            'bone': bone_idx, 'path': 'rotation',
            'keyframes': [
                (ft(81), quat_from_euler(0, 0, 0)),
                (ft(86), quat_from_euler(-1.0, 0, 0)),
                (ft(89), quat_from_euler(-1.1, 0, 0)),
                (ft(94), quat_from_euler(0.5, 0, 0)),
                (ft(110), quat_from_euler(0, 0, 0)),
            ]
        })
    # Spine: lean back on wind-up, lunge forward hard on slam
    all_channels.append({
        'bone': 2, 'path': 'rotation',
        'keyframes': [
            (ft(81), quat_from_euler(0, 0, 0)),
            (ft(86), quat_from_euler(-0.25, 0, 0)),
            (ft(89), quat_from_euler(-0.25, 0, 0)),
            (ft(94), quat_from_euler(0.6, 0, 0)),
            (ft(110), quat_from_euler(0, 0, 0)),
        ]
    })
    # Chest: extra forward thrust on slam
    all_channels.append({
        'bone': 3, 'path': 'rotation',
        'keyframes': [
            (ft(81), quat_from_euler(0, 0, 0)),
            (ft(86), quat_from_euler(-0.15, 0, 0)),
            (ft(89), quat_from_euler(-0.15, 0, 0)),
            (ft(94), quat_from_euler(0.35, 0, 0)),
            (ft(110), quat_from_euler(0, 0, 0)),
        ]
    })
    # Head: tilt back then thrust forward with the slam
    all_channels.append({
        'bone': 4, 'path': 'rotation',
        'keyframes': [
            (ft(81), quat_from_euler(0, 0, 0)),
            (ft(86), quat_from_euler(-0.2, 0, 0)),
            (ft(89), quat_from_euler(-0.2, 0, 0)),
            (ft(94), quat_from_euler(0.4, 0, 0)),
            (ft(110), quat_from_euler(0, 0, 0)),
        ]
    })
    # Body: rise slightly on wind-up, deep crouch on slam
    all_channels.append({
        'bone': 1, 'path': 'translation',
        'keyframes': [
            (ft(81), [0, 0.65, 0]),
            (ft(86), [0, 0.70, 0]),
            (ft(89), [0, 0.70, 0]),
            (ft(94), [0, 0.40, 0]),
            (ft(110), [0, 0.65, 0]),
        ]
    })
    # Legs: bend knees into crouch on slam
    for bone_idx in [11, 14]:
        all_channels.append({
            'bone': bone_idx, 'path': 'rotation',
            'keyframes': [
                (ft(81), quat_from_euler(0, 0, 0)),
                (ft(86), quat_from_euler(-0.1, 0, 0)),
                (ft(89), quat_from_euler(-0.1, 0, 0)),
                (ft(94), quat_from_euler(-0.45, 0, 0)),
                (ft(110), quat_from_euler(0, 0, 0)),
            ]
        })
    # Shins: bend forward to complete the crouch
    for bone_idx in [12, 15]:
        all_channels.append({
            'bone': bone_idx, 'path': 'rotation',
            'keyframes': [
                (ft(81), quat_from_euler(0, 0, 0)),
                (ft(86), quat_from_euler(0.05, 0, 0)),
                (ft(89), quat_from_euler(0.05, 0, 0)),
                (ft(94), quat_from_euler(0.5, 0, 0)),
                (ft(110), quat_from_euler(0, 0, 0)),
            ]
        })

    # ─── Die (frames 111-150): Collapse forward ───
    all_channels.append({
        'bone': 1, 'path': 'rotation',
        'keyframes': [
            (ft(111), quat_from_euler(0, 0, 0)),
            (ft(126), quat_from_euler(0.4, 0, 0)),
            (ft(141), quat_from_euler(1.4, 0, 0.1)),
            (ft(150), quat_from_euler(1.57, 0, 0.1)),
        ]
    })
    all_channels.append({
        'bone': 1, 'path': 'translation',
        'keyframes': [
            (ft(111), [0, 0.65, 0]),
            (ft(126), [0, 0.55, 0]),
            (ft(141), [0, 0.25, 0]),
            (ft(150), [0, 0.10, 0]),
        ]
    })
    all_channels.append({
        'bone': 4, 'path': 'rotation',
        'keyframes': [
            (ft(111), quat_from_euler(0, 0, 0)),
            (ft(126), quat_from_euler(0.3, 0, 0)),
            (ft(141), quat_from_euler(0.5, 0, 0.1)),
            (ft(150), quat_from_euler(0.6, 0, 0.15)),
        ]
    })
    for bone_idx in [5, 8]:
        sign = -1 if bone_idx == 5 else 1
        all_channels.append({
            'bone': bone_idx, 'path': 'rotation',
            'keyframes': [
                (ft(111), quat_from_euler(0, 0, 0)),
                (ft(126), quat_from_euler(-0.3, 0, sign * 0.2)),
                (ft(141), quat_from_euler(-0.5, 0, sign * 0.4)),
                (ft(150), quat_from_euler(-0.6, 0, sign * 0.5)),
            ]
        })

    # Return as a single animation on one continuous timeline
    return [{'name': 'YetiActions', 'channels': all_channels}]


# ─── UV Mapping ──────────────────────────────────────────────────────

# UV regions per texture group: (u0, v0, u1, v1)
UV_REGIONS = {
    0: (0.0,  0.0,  0.5,  0.5),   # Torso
    1: (0.5,  0.0,  0.75, 0.25),  # Head
    2: (0.75, 0.0,  1.0,  0.25),  # Face
    3: (0.5,  0.25, 0.75, 0.5),   # Arms
    4: (0.75, 0.25, 1.0,  0.5),   # Hands
    5: (0.0,  0.5,  0.25, 1.0),   # Legs
    6: (0.25, 0.5,  0.5,  1.0),   # Feet
    7: (0.5,  0.5,  1.0,  1.0),   # Fur tufts
}


def generate_uvs(per_vertex_group):
    """Map each vertex to the center of its texture group's UV region."""
    uvs = []
    for group_id in per_vertex_group:
        u0, v0, u1, v1 = UV_REGIONS[group_id]
        uvs.append([(u0 + u1) / 2.0, (v0 + v1) / 2.0])
    return uvs


# ─── glTF Assembly ──────────────────────────────────────────────────

def build_glb():
    """Assemble the complete GLB file."""
    vertices, normals, faces, per_vertex_bone, per_vertex_group = build_yeti_mesh()
    joints_data, weights_data = assign_skin_weights_rigid(per_vertex_bone)
    uvs = generate_uvs(per_vertex_group)
    inv_bind_matrices = compute_inverse_bind_matrices()
    animations = build_animations()

    print(f"Mesh: {len(vertices)} vertices, {len(faces)} triangles")

    # ─── Pack binary data ───
    bin_data = bytearray()
    buffer_views = []
    accessors = []

    def add_buffer_view(data, target=None):
        bv_index = len(buffer_views)
        offset = len(bin_data)
        padded = align4(bytes(data))
        bin_data.extend(padded)
        bv = {'buffer': 0, 'byteOffset': offset, 'byteLength': len(data)}
        if target is not None:
            bv['target'] = target
        buffer_views.append(bv)
        return bv_index

    def add_accessor(bv_index, component_type, count, acc_type, min_val=None, max_val=None):
        acc_index = len(accessors)
        acc = {
            'bufferView': bv_index,
            'componentType': component_type,
            'count': count,
            'type': acc_type,
        }
        if min_val is not None:
            acc['min'] = min_val
        if max_val is not None:
            acc['max'] = max_val
        accessors.append(acc)
        return acc_index

    # Constants
    FLOAT = 5126
    UNSIGNED_SHORT = 5123
    UNSIGNED_BYTE = 5121
    ARRAY_BUFFER = 34962
    ELEMENT_ARRAY_BUFFER = 34963

    # 1. Position data
    pos_flat = []
    for v in vertices:
        pos_flat.extend(v)
    pos_data = pack_float(pos_flat)
    pos_min = [min(v[i] for v in vertices) for i in range(3)]
    pos_max = [max(v[i] for v in vertices) for i in range(3)]
    pos_bv = add_buffer_view(pos_data, ARRAY_BUFFER)
    pos_acc = add_accessor(pos_bv, FLOAT, len(vertices), 'VEC3', pos_min, pos_max)

    # 2. Normal data
    norm_flat = []
    for n in normals:
        norm_flat.extend(n)
    norm_data = pack_float(norm_flat)
    norm_bv = add_buffer_view(norm_data, ARRAY_BUFFER)
    norm_acc = add_accessor(norm_bv, FLOAT, len(normals), 'VEC3')

    # 3. Index data
    idx_flat = []
    for f in faces:
        idx_flat.extend(f)
    idx_data = pack_ushort(idx_flat)
    idx_bv = add_buffer_view(idx_data, ELEMENT_ARRAY_BUFFER)
    idx_acc = add_accessor(idx_bv, UNSIGNED_SHORT, len(idx_flat), 'SCALAR',
                           [min(idx_flat)], [max(idx_flat)])

    # 4. Joint indices (UNSIGNED_BYTE, VEC4)
    joint_flat = []
    for j in joints_data:
        joint_flat.extend(j)
    joint_data = pack_ubyte(joint_flat)
    joint_bv = add_buffer_view(joint_data, ARRAY_BUFFER)
    joint_acc = add_accessor(joint_bv, UNSIGNED_BYTE, len(joints_data), 'VEC4')

    # 5. Weight data (FLOAT, VEC4)
    weight_flat = []
    for w in weights_data:
        weight_flat.extend(w)
    weight_data = pack_float(weight_flat)
    weight_bv = add_buffer_view(weight_data, ARRAY_BUFFER)
    weight_acc = add_accessor(weight_bv, FLOAT, len(weights_data), 'VEC4')

    # 6. UV data (FLOAT, VEC2)
    uv_flat = []
    for uv in uvs:
        uv_flat.extend(uv)
    uv_data = pack_float(uv_flat)
    uv_bv = add_buffer_view(uv_data, ARRAY_BUFFER)
    uv_acc = add_accessor(uv_bv, FLOAT, len(uvs), 'VEC2')

    # 7. Inverse bind matrices
    ibm_data = pack_float(inv_bind_matrices)
    ibm_bv = add_buffer_view(ibm_data)
    ibm_acc = add_accessor(ibm_bv, FLOAT, NUM_BONES, 'MAT4')

    # 8. Animation data
    # Merge channels that target the same (bone, path) into single channels
    # (glTF requires unique target per channel within an animation)
    anim_gltf = []
    for anim in animations:
        merged = {}
        for ch in anim['channels']:
            key = (ch['bone'], ch['path'])
            if key not in merged:
                merged[key] = {'bone': ch['bone'], 'path': ch['path'], 'keyframes': []}
            merged[key]['keyframes'].extend(ch['keyframes'])
        # Sort keyframes by time within each merged channel
        for ch in merged.values():
            ch['keyframes'].sort(key=lambda kf: kf[0])
        anim['channels'] = list(merged.values())

        samplers = []
        channels = []
        for ch in anim['channels']:
            keyframes = ch['keyframes']
            times = [kf[0] for kf in keyframes]
            values = [kf[1] for kf in keyframes]

            # Time accessor
            time_data = pack_float(times)
            time_bv = add_buffer_view(time_data)
            time_acc = add_accessor(time_bv, FLOAT, len(times), 'SCALAR',
                                    [min(times)], [max(times)])

            # Value accessor
            if ch['path'] == 'rotation':
                val_flat = []
                for v in values:
                    val_flat.extend(v)
                val_data = pack_float(val_flat)
                val_bv = add_buffer_view(val_data)
                val_acc = add_accessor(val_bv, FLOAT, len(values), 'VEC4')
            else:  # translation
                val_flat = []
                for v in values:
                    val_flat.extend(v)
                val_data = pack_float(val_flat)
                val_bv = add_buffer_view(val_data)
                val_acc = add_accessor(val_bv, FLOAT, len(values), 'VEC3')

            sampler_idx = len(samplers)
            samplers.append({
                'input': time_acc,
                'output': val_acc,
                'interpolation': 'LINEAR',
            })
            channels.append({
                'sampler': sampler_idx,
                'target': {
                    'node': ch['bone'],  # bone node index
                    'path': ch['path'],
                },
            })

        anim_gltf.append({
            'name': anim['name'],
            'samplers': samplers,
            'channels': channels,
        })

    # ─── Build glTF JSON ───

    # Nodes: bones + mesh node
    nodes = []
    bone_children = {i: [] for i in range(NUM_BONES)}
    for i, (name, parent, pos) in enumerate(BONES):
        if parent >= 0:
            bone_children[parent].append(i)

    for i, (name, parent, pos) in enumerate(BONES):
        node = {'name': name, 'translation': pos}
        # Convert world positions to local (relative to parent)
        if parent >= 0:
            parent_pos = BONES[parent][2]
            node['translation'] = [pos[j] - parent_pos[j] for j in range(3)]
        children = bone_children[i]
        if children:
            node['children'] = children
        nodes.append(node)

    # Mesh node (separate from skeleton)
    mesh_node_index = len(nodes)
    mesh_node = {
        'name': 'YetiMesh',
        'mesh': 0,
        'skin': 0,
    }
    nodes.append(mesh_node)

    # Scene root node that holds everything
    root_scene_node = len(nodes)
    nodes.append({
        'name': 'YetiRoot',
        'children': [0, mesh_node_index],  # bone root + mesh
    })

    # Skin
    skins = [{
        'name': 'YetiSkin',
        'inverseBindMatrices': ibm_acc,
        'joints': list(range(NUM_BONES)),
        'skeleton': 0,
    }]

    # Mesh
    meshes = [{
        'name': 'YetiBody',
        'primitives': [{
            'attributes': {
                'POSITION': pos_acc,
                'NORMAL': norm_acc,
                'TEXCOORD_0': uv_acc,
                'JOINTS_0': joint_acc,
                'WEIGHTS_0': weight_acc,
            },
            'indices': idx_acc,
            'material': 0,
        }],
    }]

    # Image / Texture / Material referencing the texture atlas
    images = [{
        'uri': 'yeti_yeti_mesh.png',
        'mimeType': 'image/png',
    }]
    textures = [{
        'source': 0,
    }]
    materials = [{
        'name': 'YetiMaterial',
        'pbrMetallicRoughness': {
            'baseColorTexture': {'index': 0},
            'metallicFactor': 0.0,
            'roughnessFactor': 0.9,
        },
    }]

    # Scene
    scenes = [{'name': 'Scene', 'nodes': [root_scene_node]}]

    # Assemble glTF
    gltf = {
        'asset': {'version': '2.0', 'generator': 'yeti-generator-py'},
        'scene': 0,
        'scenes': scenes,
        'nodes': nodes,
        'meshes': meshes,
        'images': images,
        'textures': textures,
        'materials': materials,
        'skins': skins,
        'animations': anim_gltf,
        'accessors': accessors,
        'bufferViews': buffer_views,
        'buffers': [{'byteLength': len(bin_data)}],
    }

    return gltf, bytes(bin_data)


def main():
    script_dir = os.path.dirname(os.path.abspath(__file__))
    models_dir = os.path.join(script_dir, 'models')
    os.makedirs(models_dir, exist_ok=True)

    output_path = os.path.join(models_dir, 'yeti_yeti.glb')

    print("Generating Snow Yeti model...")
    gltf, bin_data = build_glb()
    write_glb(output_path, gltf, bin_data)

    file_size = os.path.getsize(output_path)
    print(f"Written: {output_path} ({file_size:,} bytes)")
    print(f"Bones: {NUM_BONES}")
    print(f"Animations: {len(gltf['animations'])}")
    for anim in gltf['animations']:
        print(f"  - {anim['name']}: {len(anim['channels'])} channels")
    print("Done! Open in Blender (File > Import > glTF) or online glTF viewer to verify.")


if __name__ == '__main__':
    main()

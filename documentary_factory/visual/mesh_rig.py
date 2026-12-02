"""Deterministic 2D mesh-deformation rig (model-free).

This module provides a lightweight 2D triangular mesh + linear blend skinning
(LBS) system driven by the same joint/pose vocabulary used by the puppet
character rig. It is intentionally practical, not a production DCC/3D skeletal
system.

Coordinate conventions follow the existing character renderer:
- Local character space, origin near pelvis/top-of-leg area used by Character.draw.
- +Y points downward (screen space).
- Joint rotations are in degrees, matching CharacterPose joint semantics.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Iterable

import math

import numpy as np
import skia

from .palette import hex_color, lerp_color
from .primitives import Canvas


# ---------------------------------------------------------------------------
# Math helpers (2D affine: 3x3 homogeneous matrices, applied to [x,y,1])
# ---------------------------------------------------------------------------


def mat_identity() -> np.ndarray:
    return np.eye(3, dtype=np.float32)


def mat_translate(tx: float, ty: float) -> np.ndarray:
    m = np.eye(3, dtype=np.float32)
    m[0, 2] = float(tx)
    m[1, 2] = float(ty)
    return m


def mat_rotate_deg(deg: float) -> np.ndarray:
    r = math.radians(float(deg))
    c = math.cos(r)
    s = math.sin(r)
    m = np.eye(3, dtype=np.float32)
    m[0, 0] = c
    m[0, 1] = -s
    m[1, 0] = s
    m[1, 1] = c
    return m


def mat_scale(sx: float, sy: float) -> np.ndarray:
    m = np.eye(3, dtype=np.float32)
    m[0, 0] = float(sx)
    m[1, 1] = float(sy)
    return m


def mat_mul(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    return a @ b


def mat_apply(m: np.ndarray, pts: np.ndarray) -> np.ndarray:
    """Apply 3x3 affine matrix to Nx2 points."""
    if pts.size == 0:
        return pts.astype(np.float32)
    pts = np.asarray(pts, dtype=np.float32)
    ones = np.ones((pts.shape[0], 1), dtype=np.float32)
    h = np.concatenate([pts, ones], axis=1)  # Nx3
    out = (m @ h.T).T
    return out[:, :2].astype(np.float32)


def mat_inv(m: np.ndarray) -> np.ndarray:
    return np.linalg.inv(m).astype(np.float32)


# ---------------------------------------------------------------------------
# Skeleton / bones
# ---------------------------------------------------------------------------


@dataclass
class Bone2D:
    name: str
    parent: str | None
    # Local origin in parent bone space (bind pose)
    origin: tuple[float, float]
    # Bind/local rotation in degrees (usually 0; pose adds to this)
    bind_rotation: float = 0.0

    def __post_init__(self) -> None:
        self.origin = (float(self.origin[0]), float(self.origin[1]))


@dataclass
class BonePose:
    rotation: float = 0.0
    # Optional local offset for squash/stretch/root motion
    offset: tuple[float, float] = (0.0, 0.0)


class Skeleton2D:
    """Simple 2D bone hierarchy with deterministic world-transform evaluation."""

    def __init__(self, bones: Iterable[Bone2D]):
        self.bones: list[Bone2D] = list(bones)
        self.by_name: dict[str, int] = {b.name: i for i, b in enumerate(self.bones)}
        for b in self.bones:
            if b.parent is not None and b.parent not in self.by_name:
                raise ValueError(f"Unknown parent bone '{b.parent}' for '{b.name}'")
        self._bind_world: list[np.ndarray] | None = None
        self._bind_world_inv: list[np.ndarray] | None = None

    def bone_index(self, name: str) -> int:
        if name not in self.by_name:
            raise KeyError(f"Unknown bone '{name}'")
        return self.by_name[name]

    def evaluate(self, pose: dict[str, BonePose] | None = None) -> list[np.ndarray]:
        pose = pose or {}
        world: list[np.ndarray] = [mat_identity() for _ in self.bones]
        for i, b in enumerate(self.bones):
            bp = pose.get(b.name, BonePose())
            local = mat_translate(b.origin[0] + bp.offset[0], b.origin[1] + bp.offset[1])
            local = mat_mul(local, mat_rotate_deg(b.bind_rotation + bp.rotation))
            if b.parent is None:
                world[i] = local
            else:
                pi = self.by_name[b.parent]
                world[i] = mat_mul(world[pi], local)
        return world

    def bind_world(self) -> list[np.ndarray]:
        if self._bind_world is None:
            self._bind_world = self.evaluate({})
        return self._bind_world

    def bind_world_inv(self) -> list[np.ndarray]:
        if self._bind_world_inv is None:
            self._bind_world_inv = [mat_inv(m) for m in self.bind_world()]
        return self._bind_world_inv


# ---------------------------------------------------------------------------
# Mesh / LBS
# ---------------------------------------------------------------------------


@dataclass
class MeshPart:
    name: str
    vertices: np.ndarray  # Nx2 float32 in character-local bind space
    triangles: np.ndarray  # Mx3 int32
    # weights: list of (bone_names, bone_weights) or parallel arrays. We store
    # per-vertex bone indices and weights, fixed width K for vectorized LBS.
    bone_indices: np.ndarray  # NxK int32
    bone_weights: np.ndarray  # NxK float32, normalized
    fill: skia.Color4f
    stroke: skia.Color4f | None = None
    stroke_width: float = 1.8
    z: int = 0

    def copy_with_colors(self, fill: skia.Color4f | None = None, stroke: skia.Color4f | None = None) -> "MeshPart":
        return MeshPart(
            name=self.name,
            vertices=self.vertices.copy(),
            triangles=self.triangles.copy(),
            bone_indices=self.bone_indices.copy(),
            bone_weights=self.bone_weights.copy(),
            fill=fill if fill is not None else self.fill,
            stroke=self.stroke if stroke is None else stroke,
            stroke_width=self.stroke_width,
            z=self.z,
        )


def normalize_weights(w: np.ndarray) -> np.ndarray:
    w = np.asarray(w, dtype=np.float32)
    s = w.sum(axis=1, keepdims=True)
    s[s == 0] = 1.0
    return (w / s).astype(np.float32)


def lbs_deform(
    vertices: np.ndarray,
    bone_indices: np.ndarray,
    bone_weights: np.ndarray,
    bind_world_inv: list[np.ndarray],
    pose_world: list[np.ndarray],
) -> np.ndarray:
    """Linear blend skinning for Nx2 vertices."""
    v = np.asarray(vertices, dtype=np.float32)
    bi = np.asarray(bone_indices, dtype=np.int32)
    bw = normalize_weights(np.asarray(bone_weights, dtype=np.float32))
    out = np.zeros_like(v, dtype=np.float32)
    ones = np.ones((v.shape[0], 1), dtype=np.float32)
    vh = np.concatenate([v, ones], axis=1)  # Nx3
    # K influences per vertex; K is small (1-4), so looping over K is cheap.
    for k in range(bi.shape[1]):
        idx = bi[:, k]
        w = bw[:, k].reshape(-1, 1)
        # Skip zero-weight influences.
        if not np.any(w > 1e-6):
            continue
        # Gather matrices for this influence. For small bone counts, looping over bones
        # present in this column is efficient enough and keeps code simple.
        for bidx in np.unique(idx):
            if bidx < 0:
                continue
            mask = idx == bidx
            if not np.any(mask):
                continue
            m = mat_mul(pose_world[int(bidx)], bind_world_inv[int(bidx)])
            pts = (m @ vh[mask].T).T[:, :2]
            out[mask] += pts * w[mask]
    return out.astype(np.float32)


# ---------------------------------------------------------------------------
# Mesh builders
# ---------------------------------------------------------------------------


def _weights_single(n: int, bone_idx: int, k: int = 2) -> tuple[np.ndarray, np.ndarray]:
    bi = np.full((n, k), bone_idx, dtype=np.int32)
    bw = np.zeros((n, k), dtype=np.float32)
    bw[:, 0] = 1.0
    return bi, bw


def _weights_two_bones(n: int, b0: int, b1: int, t: np.ndarray, k: int = 2) -> tuple[np.ndarray, np.ndarray]:
    """Blend from b0 at t=0 to b1 at t=1."""
    t = np.clip(np.asarray(t, dtype=np.float32).reshape(-1), 0.0, 1.0)
    bi = np.zeros((n, k), dtype=np.int32)
    bw = np.zeros((n, k), dtype=np.float32)
    bi[:, 0] = b0
    bi[:, 1] = b1
    bw[:, 0] = 1.0 - t
    bw[:, 1] = t
    return bi, bw


def build_quad_strip(
    p0: tuple[float, float],
    p1: tuple[float, float],
    w0: float,
    w1: float,
    segments: int,
    bone0: int,
    bone1: int,
    blend_start: float = 0.0,
    blend_end: float = 1.0,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Build a triangulated strip along a centerline with LBS weights along it.

    blend_start/end control where weights transition from bone0 to bone1.
    """
    segments = max(1, int(segments))
    p0 = np.array(p0, dtype=np.float32)
    p1 = np.array(p1, dtype=np.float32)
    d = p1 - p0
    length = float(np.linalg.norm(d))
    if length < 1e-6:
        d = np.array([0.0, 1.0], dtype=np.float32)
        length = 1.0
    dirv = d / length
    perp = np.array([-dirv[1], dirv[0]], dtype=np.float32)

    verts = []
    ts = []
    for i in range(segments + 1):
        t = i / segments
        c = p0 + d * t
        half_w = (float(w0) + (float(w1) - float(w0)) * t) * 0.5
        left = c + perp * half_w
        right = c - perp * half_w
        verts.append(left)
        verts.append(right)
        # weight blend parameter
        if blend_end <= blend_start:
            bt = 1.0 if t >= blend_end else 0.0
        else:
            bt = np.clip((t - blend_start) / (blend_end - blend_start), 0.0, 1.0)
        ts.extend([bt, bt])

    verts_arr = np.array(verts, dtype=np.float32)
    tris = []
    for i in range(segments):
        a = i * 2
        b = a + 1
        c = a + 2
        d2 = a + 3
        tris.append([a, b, c])
        tris.append([b, d2, c])
    tri_arr = np.array(tris, dtype=np.int32)
    t_arr = np.array(ts, dtype=np.float32)
    bi, bw = _weights_two_bones(len(verts_arr), bone0, bone1, t_arr)
    return verts_arr, tri_arr, bi, bw


def build_ellipse_mesh(
    cx: float,
    cy: float,
    rx: float,
    ry: float,
    segments: int,
    bone_idx: int,
    rings: int = 1,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Triangulated ellipse/fan with optional inner rings (for smoother LBS)."""
    segments = max(8, int(segments))
    rings = max(1, int(rings))
    verts = [(float(cx), float(cy))]
    for r in range(1, rings + 1):
        fr = r / rings
        for i in range(segments):
            a = (i / segments) * math.tau
            verts.append((cx + math.cos(a) * rx * fr, cy + math.sin(a) * ry * fr))
    v = np.array(verts, dtype=np.float32)
    tris = []
    # center fan
    center = 0
    ring0_start = 1
    for i in range(segments):
        j = (i + 1) % segments
        tris.append([center, ring0_start + i, ring0_start + j])
    # ring quads
    for r in range(1, rings):
        rs = 1 + (r - 1) * segments
        rn = 1 + r * segments
        for i in range(segments):
            j = (i + 1) % segments
            a, b, c, d = rs + i, rs + j, rn + j, rn + i
            tris.append([a, b, c])
            tris.append([a, c, d])
    tri = np.array(tris, dtype=np.int32)
    bi, bw = _weights_single(len(v), bone_idx)
    return v, tri, bi, bw


# ---------------------------------------------------------------------------
# Character mesh rig
# ---------------------------------------------------------------------------


def _default_bones() -> list[Bone2D]:
    # Origins are in character-local bind space, matching Character.draw layout.
    # Pelvis is the root; children offsets are relative to parent.
    return [
        Bone2D("pelvis", None, (0.0, 40.0)),
        Bone2D("spine", "pelvis", (0.0, 0.0)),
        Bone2D("neck", "spine", (0.0, -50.0)),
        Bone2D("head", "neck", (0.0, -14.0)),
        Bone2D("shoulder_l", "spine", (-24.0, -35.0)),
        Bone2D("elbow_l", "shoulder_l", (0.0, 30.0)),
        Bone2D("wrist_l", "elbow_l", (0.0, 28.0)),
        Bone2D("shoulder_r", "spine", (24.0, -35.0)),
        Bone2D("elbow_r", "shoulder_r", (0.0, 30.0)),
        Bone2D("wrist_r", "elbow_r", (0.0, 28.0)),
        Bone2D("hip_l", "pelvis", (-12.0, 8.0)),
        Bone2D("knee_l", "hip_l", (0.0, 34.0)),
        Bone2D("ankle_l", "knee_l", (0.0, 32.0)),
        Bone2D("hip_r", "pelvis", (12.0, 8.0)),
        Bone2D("knee_r", "hip_r", (0.0, 34.0)),
        Bone2D("ankle_r", "knee_r", (0.0, 32.0)),
    ]


@dataclass
class CharacterMeshRig:
    """Builds and deforms a deterministic 2D character mesh from pose+spec."""

    skeleton: Skeleton2D
    parts: list[MeshPart]
    # Keep references for expression-driven local deformation
    head_part_names: list[str] = field(default_factory=list)
    mouth_part_names: list[str] = field(default_factory=list)

    @classmethod
    def build(cls, spec) -> "CharacterMeshRig":
        skel = Skeleton2D(_default_bones())
        b = skel.bone_index
        parts: list[MeshPart] = []

        # --- Torso (deformable mesh) ---
        torso_top = -10.0
        torso_bot = 52.0
        bw = 56.0 * float(getattr(spec, "body_width", 1.0))
        # Build torso as a strip from pelvis/spine area upward; blend spine influence.
        v, tri, bi, bwts = build_quad_strip(
            (0.0, 48.0), (0.0, torso_top), bw * 0.82, bw, segments=6,
            bone0=b("pelvis"), bone1=b("spine"), blend_start=0.15, blend_end=0.85,
        )
        parts.append(MeshPart("torso", v, tri, bi, bwts, spec.shirt, spec.outline, 2.0, z=10))

        # Hip/pelvis fill to avoid gap
        v, tri, bi, bwts = build_ellipse_mesh(0, 44, bw * 0.38, 14, segments=16, bone_idx=b("pelvis"), rings=2)
        parts.append(MeshPart("pelvis_fill", v, tri, bi, bwts, spec.shirt, spec.outline, 1.5, z=9))

        # Neck
        v, tri, bi, bwts = build_quad_strip((0, -10), (0, -24), 18, 16, 2, b("spine"), b("neck"), 0.2, 0.9)
        parts.append(MeshPart("neck", v, tri, bi, bwts, spec.skin, spec.outline, 1.8, z=11))

        # Head (deformable ellipse mesh). Head bone bind world is (0, -24).
        head_center = (0.0, -24.0)
        v, tri, bi, bwts = build_ellipse_mesh(head_center[0], head_center[1], 24, 24, segments=20, bone_idx=b("head"), rings=3)
        # Blend lower head vertices toward neck for smooth deformation at the neck joint.
        neck_idx = b("neck")
        head_idx = b("head")
        for i in range(len(v)):
            y = v[i, 1]
            if y > head_center[1] + 10:  # lower head / jaw region
                t = np.clip((y - (head_center[1] + 10)) / 16.0, 0.0, 0.45)
                bi[i, 0] = head_idx
                bi[i, 1] = neck_idx
                bwts[i, 0] = 1.0 - t
                bwts[i, 1] = t
        parts.append(MeshPart("head", v, tri, bi, bwts, spec.skin, spec.outline, 2.0, z=20))

        # Hair (mesh, follows head bone; simple style variants)
        hair_style = getattr(spec, "hair_style", "short")
        if hair_style == "long":
            hv, htri, hbi, hbw = build_ellipse_mesh(head_center[0], head_center[1] + 2, 27, 34, segments=20, bone_idx=b("head"), rings=2)
            # cut out face opening
            mask_keep = ~((hv[:, 1] > head_center[1] - 2) & (np.abs(hv[:, 0]) < 19))
        elif hair_style == "bob":
            hv, htri, hbi, hbw = build_ellipse_mesh(head_center[0], head_center[1] + 0, 26, 28, segments=20, bone_idx=b("head"), rings=2)
            mask_keep = ~((hv[:, 1] > head_center[1] - 2) & (np.abs(hv[:, 0]) < 18))
        else:  # short / bun / default cap
            hv, htri, hbi, hbw = build_ellipse_mesh(head_center[0], head_center[1] - 4, 24.5, 22, segments=20, bone_idx=b("head"), rings=2)
            mask_keep = hv[:, 1] <= head_center[1] + 4
        idx_map = -np.ones(len(hv), dtype=np.int32)
        idx_map[np.where(mask_keep)[0]] = np.arange(mask_keep.sum(), dtype=np.int32)
        new_tris = []
        for ttri in htri:
            mapped = idx_map[ttri]
            if np.all(mapped >= 0):
                new_tris.append(mapped)
        if new_tris:
            hv2, htri2, hbi2, hbw2 = hv[mask_keep], np.array(new_tris, dtype=np.int32), hbi[mask_keep], hbw[mask_keep]
            for i in range(len(hv2)):
                y = hv2[i, 1]
                if y > head_center[1] + 2:
                    t = np.clip((y - (head_center[1] + 2)) / 18.0, 0.0, 0.35)
                    hbi2[i, 0] = head_idx
                    hbi2[i, 1] = neck_idx
                    hbw2[i, 0] = 1.0 - t
                    hbw2[i, 1] = t
            parts.append(MeshPart("hair", hv2, htri2, hbi2, hbw2, spec.hair, None, 0.0, z=21))
        if hair_style == "bun":
            bun_y = head_center[1] - 28
            bv, btri, bbi, bbw = build_ellipse_mesh(0.0, bun_y, 7, 7, segments=12, bone_idx=b("head"), rings=1)
            parts.append(MeshPart("hair_bun", bv, btri, bbi, bbw, spec.hair, spec.outline, 1.2, z=22))

        # Ears (small meshes)
        for ex, name in [(-24.0, "ear_l"), (24.0, "ear_r")]:
            v, tri, bi, bwts = build_ellipse_mesh(ex, head_center[1] + 2, 4.2, 5.0, segments=10, bone_idx=b("head"), rings=1)
            parts.append(MeshPart(name, v, tri, bi, bwts, spec.skin, spec.outline, 1.2, z=19))

        # Limbs
        L = float(getattr(spec, "limb_length", 1.0))
        parts.extend(cls._build_arm(skel, spec, side="l", L=L))
        parts.extend(cls._build_arm(skel, spec, side="r", L=L))
        parts.extend(cls._build_leg(skel, spec, side="l", L=L))
        parts.extend(cls._build_leg(skel, spec, side="r", L=L))

        # Simple hands/feet are included by arm/leg builders.

        return cls(skeleton=skel, parts=parts, head_part_names=["head", "hair", "ear_l", "ear_r"])

    @staticmethod
    def _build_arm(skel: Skeleton2D, spec, side: str, L: float) -> list[MeshPart]:
        b = skel.bone_index
        s_sh = b(f"shoulder_{side}")
        s_el = b(f"elbow_{side}")
        s_wr = b(f"wrist_{side}")
        sign = -1.0 if side == "l" else 1.0
        sx = 24.0 * sign
        sy = 5.0
        # upper arm: shoulder -> elbow
        v, tri, bi, bw = build_quad_strip((sx, sy), (sx, sy + 30 * L), 14, 13, 4, s_sh, s_el, 0.0, 0.85)
        out = [MeshPart(f"upper_arm_{side}", v, tri, bi, bw, spec.shirt, spec.outline, 1.6, z=8 if side == "l" else 12)]
        # forearm: elbow -> wrist
        v, tri, bi, bw = build_quad_strip((sx, sy + 30 * L), (sx, sy + 58 * L), 12, 11, 4, s_el, s_wr, 0.0, 0.85)
        out.append(MeshPart(f"forearm_{side}", v, tri, bi, bw, spec.skin, spec.outline, 1.5, z=8 if side == "l" else 12))
        # hand
        v, tri, bi, bw = build_ellipse_mesh(sx, sy + 62 * L, 6.5, 7.0, 12, s_wr, rings=1)
        out.append(MeshPart(f"hand_{side}", v, tri, bi, bw, spec.skin, spec.outline, 1.4, z=8 if side == "l" else 12))
        return out

    @staticmethod
    def _build_leg(skel: Skeleton2D, spec, side: str, L: float) -> list[MeshPart]:
        b = skel.bone_index
        s_hip = b(f"hip_{side}")
        s_kn = b(f"knee_{side}")
        s_an = b(f"ankle_{side}")
        sign = -1.0 if side == "l" else 1.0
        sx = 12.0 * sign
        sy = 48.0
        # thigh
        v, tri, bi, bw = build_quad_strip((sx, sy), (sx, sy + 34 * L), 16, 15, 4, s_hip, s_kn, 0.0, 0.85)
        out = [MeshPart(f"thigh_{side}", v, tri, bi, bw, spec.pants, spec.outline, 1.6, z=6)]
        # shin
        v, tri, bi, bw = build_quad_strip((sx, sy + 34 * L), (sx, sy + 66 * L), 14, 13, 4, s_kn, s_an, 0.0, 0.85)
        out.append(MeshPart(f"shin_{side}", v, tri, bi, bw, spec.pants, spec.outline, 1.6, z=6))
        # foot
        fx = sx + (2.0 * sign)
        fy = sy + 68 * L
        v, tri, bi, bw = build_quad_strip((fx - 6, fy), (fx + 12, fy), 10, 10, 1, s_an, s_an, 0.0, 1.0)
        out.append(MeshPart(f"foot_{side}", v, tri, bi, bw, spec.shoes, spec.outline, 1.4, z=7))
        return out

    # ---- pose mapping ----
    def pose_from_character(self, pose) -> dict[str, BonePose]:
        """Map CharacterPose joints to bone rotations/offsets in mesh rig space."""
        j = pose.joints
        get = lambda name, default=0.0: float(j.get(name).rotation) if name in j else float(default)
        sit_drop = 26.0 * float(getattr(pose, "sit_amount", 0.0))

        # Character.draw applies rotations in a specific chain: pelvis at (0,40+sit_drop),
        # spine at (0,40+sit_drop), neck/head translated then rotated. Arms/legs are
        # drawn in that transformed space with joint rotations. Our bones mimic that
        # hierarchy; rotations are passed through as local bone rotations.
        bp: dict[str, BonePose] = {b.name: BonePose() for b in self.skeleton.bones}
        bp["pelvis"].rotation = get("pelvis")
        bp["pelvis"].offset = (0.0, sit_drop)
        bp["spine"].rotation = get("spine", getattr(pose, "torso_lean", 0.0))
        bp["neck"].rotation = get("neck", getattr(pose, "head_tilt", 0.0))
        bp["head"].rotation = 0.0

        bp["shoulder_l"].rotation = get("shoulder_l", getattr(pose, "left_arm_angle", 18.0))
        bp["elbow_l"].rotation = get("elbow_l", getattr(pose, "left_forearm_angle", 8.0))
        bp["wrist_l"].rotation = get("wrist_l")
        bp["shoulder_r"].rotation = get("shoulder_r", getattr(pose, "right_arm_angle", -18.0))
        bp["elbow_r"].rotation = get("elbow_r", getattr(pose, "right_forearm_angle", -8.0))
        bp["wrist_r"].rotation = get("wrist_r")

        bp["hip_l"].rotation = get("hip_l", getattr(pose, "left_leg_angle", 4.0))
        bp["knee_l"].rotation = get("knee_l", getattr(pose, "left_knee_angle", 0.0))
        bp["ankle_l"].rotation = get("ankle_l")
        bp["hip_r"].rotation = get("hip_r", getattr(pose, "right_leg_angle", -4.0))
        bp["knee_r"].rotation = get("knee_r", getattr(pose, "right_knee_angle", 0.0))
        bp["ankle_r"].rotation = get("ankle_r")
        return bp

    # ---- rendering ----
    def deform_parts(self, pose) -> list[tuple[MeshPart, np.ndarray]]:
        bp = self.pose_from_character(pose)
        pose_world = self.skeleton.evaluate(bp)
        bind_inv = self.skeleton.bind_world_inv()
        out: list[tuple[MeshPart, np.ndarray]] = []
        for part in self.parts:
            deformed = lbs_deform(part.vertices, part.bone_indices, part.bone_weights, bind_inv, pose_world)
            out.append((part, deformed))
        return out

    def draw(self, c: Canvas, pose, expression, spec) -> None:
        deformed_parts = self.deform_parts(pose)
        # Painter's order by z
        deformed_parts.sort(key=lambda x: x[0].z)

        # Draw filled triangles
        for part, verts in deformed_parts:
            self._draw_triangles(c, verts, part.triangles, part.fill)

        # Strokes/outlines (second pass for clean silhouette)
        for part, verts in deformed_parts:
            if part.stroke is not None and part.stroke_width > 0:
                self._draw_boundary(c, verts, part.triangles, part.stroke, part.stroke_width)

        # Face/expression features on top of deformed head (approximate using head bone transform)
        self._draw_face(c, pose, expression, spec)

    @staticmethod
    def _draw_triangles(c: Canvas, verts: np.ndarray, tris: np.ndarray, color: skia.Color4f) -> None:
        paint = skia.Paint(Color=color, AntiAlias=True, Style=skia.Paint.kFill_Style)
        # Path per triangle is robust across skia-python builds.
        path = skia.Path()
        for t in tris:
            p0 = verts[int(t[0])]
            p1 = verts[int(t[1])]
            p2 = verts[int(t[2])]
            path.moveTo(float(p0[0]), float(p0[1]))
            path.lineTo(float(p1[0]), float(p1[1]))
            path.lineTo(float(p2[0]), float(p2[1]))
            path.close()
        c.canvas.drawPath(path, paint)

    @staticmethod
    def _draw_boundary(c: Canvas, verts: np.ndarray, tris: np.ndarray, color: skia.Color4f, width: float) -> None:
        # Draw boundary edges only (edges used by one triangle) to avoid internal wireframe.
        edge_count: dict[tuple[int, int], int] = {}
        for t in tris:
            i0, i1, i2 = int(t[0]), int(t[1]), int(t[2])
            for a, b in ((i0, i1), (i1, i2), (i2, i0)):
                e = (a, b) if a < b else (b, a)
                edge_count[e] = edge_count.get(e, 0) + 1
        paint = skia.Paint(
            Color=color,
            AntiAlias=True,
            Style=skia.Paint.kStroke_Style,
            StrokeWidth=float(width),
        )
        paint.setStrokeCap(skia.Paint.kRound_Cap)
        paint.setStrokeJoin(skia.Paint.kRound_Join)
        path = skia.Path()
        for (a, b), count in edge_count.items():
            if count != 1:
                continue
            pa, pb = verts[a], verts[b]
            path.moveTo(float(pa[0]), float(pa[1]))
            path.lineTo(float(pb[0]), float(pb[1]))
        c.canvas.drawPath(path, paint)

    def _draw_face(self, c: Canvas, pose, expression, spec) -> None:
        # Head bone local coords: (0,0) is head pivot/center, matching old puppet head space.
        bp = self.pose_from_character(pose)
        pose_world = self.skeleton.evaluate(bp)
        head_m = pose_world[self.skeleton.bone_index("head")]
        neck_m = pose_world[self.skeleton.bone_index("neck")]
        spine_m = pose_world[self.skeleton.bone_index("spine")]

        def Ph(x: float, y: float) -> tuple[float, float]:
            pt = mat_apply(head_m, np.array([[x, y]], dtype=np.float32))[0]
            return float(pt[0]), float(pt[1])

        # Eyes
        eye_y = -2.0
        eye_h = 3.2 * max(0.15, float(getattr(expression, "eye_open", 1.0)))
        px_off = float(getattr(expression, "pupil_x", 0.0)) * 1.2
        py_off = float(getattr(expression, "pupil_y", 0.0)) * 1.0
        for ex in (-8.0, 8.0):
            cx, cy = Ph(ex, eye_y)
            self._draw_world_ellipse(c, cx, cy, 3.2, eye_h, skia.Color4f(1, 1, 1, 1), stroke=None)
            self._draw_world_ellipse(c, cx, cy, 3.2, eye_h, None, stroke=spec.outline, stroke_width=1.2)
            pcx, pcy = Ph(ex + px_off, eye_y + 0.3 + py_off)
            c.circle(pcx, pcy, 1.5 * min(1.0, float(getattr(expression, "eye_open", 1.0))), spec.eye_color)

        # Brows
        brow_raise = float(getattr(expression, "brow_raise", 0.0))
        brow_tilt = float(getattr(expression, "brow_tilt", 0.0))
        brow_y = -10.0 - brow_raise * 3.0
        tilt = brow_tilt * 4.0
        for sx, sy, ex, ey in [(-13, brow_y + tilt, -4, brow_y - tilt), (4, brow_y - tilt, 13, brow_y + tilt)]:
            p1 = Ph(sx, sy)
            p2 = Ph(ex, ey)
            c.line(p1[0], p1[1], p2[0], p2[1], spec.hair, stroke=2.2)

        # Mouth
        mouth_y = 10.0
        curve = float(getattr(expression, "mouth_curve", 0.0)) * 5.0
        open_amt = float(getattr(expression, "mouth_open", 0.0)) * 4.0
        if open_amt > 1.0:
            mcx, mcy = Ph(0.0, mouth_y + 1.0)
            self._draw_world_ellipse(c, mcx, mcy, 5.0, max(1.5, open_amt), hex_color("#6B2B2B"), stroke=None)
            self._draw_world_ellipse(c, mcx, mcy, 5.0, max(1.5, open_amt), None, stroke=spec.outline, stroke_width=1.4)
        else:
            l = Ph(-6.0, mouth_y - curve * 0.2)
            m = Ph(0.0, mouth_y + curve)
            r = Ph(6.0, mouth_y - curve * 0.2)
            c.line(l[0], l[1], m[0], m[1], spec.outline, stroke=2)
            c.line(m[0], m[1], r[0], r[1], spec.outline, stroke=2)

        # Accessories / clothing details in appropriate bone-local spaces.
        acc = getattr(spec, "accessory_type", "none")
        if acc == "glasses":
            for ex in (-8.0, 8.0):
                cx, cy = Ph(ex, -2.0)
                c.circle(cx, cy, 6, spec.outline, stroke=2)
            l = Ph(-2.0, -2.0)
            r = Ph(2.0, -2.0)
            c.line(l[0], l[1], r[0], r[1], spec.outline, stroke=2)
        elif acc == "cap":
            # Simple cap drawn in head-local space.
            cap_rect_pts = [Ph(-24, -20), Ph(24, -20), Ph(24, -10), Ph(-24, -10)]
            self._draw_local_quad(c, cap_rect_pts, spec.accessory, spec.outline)
            brim = [Ph(0, -14), Ph(28, -14), Ph(28, -8), Ph(0, -8)]
            self._draw_local_quad(c, brim, spec.accessory, spec.outline)
        elif acc == "headset":
            self._draw_world_ellipse(c, *Ph(0, -2), 25, 25, None, stroke=spec.outline, stroke_width=2.5)
            for sx, ex in [(-30, -22), (22, 30)]:
                pts = [Ph(sx, -4), Ph(ex, -4), Ph(ex, 14), Ph(sx, 14)]
                self._draw_local_quad(c, pts, spec.accessory, spec.outline)

        if acc == "badge":
            # Badge on torso in spine-local coordinates.
            bw = 56.0 * float(getattr(spec, "body_width", 1.0))
            left = -bw / 2
            bx, by = mat_apply(spine_m, np.array([[left + bw - 12, -10 + 20]], dtype=np.float32))[0]
            c.circle(float(bx), float(by), 4.5, spec.accessory)
            c.circle(float(bx), float(by), 4.5, spec.outline, stroke=1.2)

        # Simple clothing details on torso
        detail = getattr(spec, "clothing_detail", "plain")
        bw = 56.0 * float(getattr(spec, "body_width", 1.0))
        left = -bw / 2
        top = -10.0
        if detail == "collar":
            for a, bpt in [((-8, top + 2), (0, top + 16)), ((8, top + 2), (0, top + 16))]:
                p1 = mat_apply(spine_m, np.array([a], dtype=np.float32))[0]
                p2 = mat_apply(spine_m, np.array([bpt], dtype=np.float32))[0]
                c.line(float(p1[0]), float(p1[1]), float(p2[0]), float(p2[1]), spec.outline, stroke=2)
        elif detail == "jacket":
            p1 = mat_apply(spine_m, np.array([[0, top + 4]], dtype=np.float32))[0]
            p2 = mat_apply(spine_m, np.array([[0, top + 56]], dtype=np.float32))[0]
            c.line(float(p1[0]), float(p1[1]), float(p2[0]), float(p2[1]), lerp_color(spec.shirt, skia.Color4f(0, 0, 0, 1), 0.25), stroke=3)
        elif detail == "hoodie":
            pts = []
            for x0, y0 in [(left + 10, top + 2), (left + bw - 10, top + 2), (left + bw - 10, top + 20), (left + 10, top + 20)]:
                pts.append(tuple(mat_apply(spine_m, np.array([[x0, y0]], dtype=np.float32))[0]))
            self._draw_local_quad(c, [(float(x), float(y)) for x, y in pts], lerp_color(spec.shirt, skia.Color4f(0, 0, 0, 1), 0.12), None)

    @staticmethod
    def _draw_local_quad(c: Canvas, pts: list[tuple[float, float]], fill: skia.Color4f | None, stroke: skia.Color4f | None) -> None:
        if len(pts) != 4:
            return
        path = skia.Path()
        path.moveTo(pts[0][0], pts[0][1])
        for p in pts[1:]:
            path.lineTo(p[0], p[1])
        path.close()
        if fill is not None:
            c.canvas.drawPath(path, skia.Paint(Color=fill, AntiAlias=True, Style=skia.Paint.kFill_Style))
        if stroke is not None:
            c.canvas.drawPath(path, skia.Paint(Color=stroke, AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=1.5))

    @staticmethod
    def _draw_world_ellipse(c: Canvas, cx: float, cy: float, rx: float, ry: float, fill: skia.Color4f | None, stroke: skia.Color4f | None = None, stroke_width: float = 1.5) -> None:
        rect = skia.Rect.MakeXYWH(float(cx - rx), float(cy - ry), float(rx * 2), float(ry * 2))
        if fill is not None:
            p = skia.Paint(Color=fill, AntiAlias=True, Style=skia.Paint.kFill_Style)
            c.canvas.drawOval(rect, p)
        if stroke is not None:
            p = skia.Paint(Color=stroke, AntiAlias=True, Style=skia.Paint.kStroke_Style, StrokeWidth=float(stroke_width))
            c.canvas.drawOval(rect, p)

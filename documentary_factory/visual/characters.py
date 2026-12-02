"""Reusable 2D character system.

Characters support two deterministic 2D render modes:
- puppet (default): lightweight skeletal rig with rigid segment drawing.
- mesh: 2D triangular mesh with linear blend skinning (LBS) driven by the
  same joint/pose vocabulary. This is not 3D skeletal mesh deformation or a
  production DCC rig.

The public API remains compatible with the original demo:
- CharacterSpec
- CharacterExpression.from_name(...)
- CharacterPose.from_name(...)
- Character(spec).draw(canvas, x, y, pose, expression, facing)
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

import math
import skia

from .palette import hex_color, lerp_color
from .primitives import Canvas


ExpressionName = Literal[
    "neutral",
    "happy",
    "serious",
    "surprised",
    "sad",
    "angry",
    "thinking",
    "talking",
]
PoseName = Literal[
    "idle",
    "standing",
    "walking",
    "sitting",
    "presenting",
    "pointing",
    "talk",
    "sit",
    "celebrate",
]


JOINT_NAMES: tuple[str, ...] = (
    "pelvis",
    "spine",
    "neck",
    "shoulder_l",
    "elbow_l",
    "wrist_l",
    "shoulder_r",
    "elbow_r",
    "wrist_r",
    "hip_l",
    "knee_l",
    "ankle_l",
    "hip_r",
    "knee_r",
    "ankle_r",
)


@dataclass
class Joint:
    """A simple 2D joint rotation in degrees."""

    rotation: float = 0.0

    def copy(self) -> "Joint":
        return Joint(rotation=float(self.rotation))


def _joints(**kwargs: float) -> dict[str, Joint]:
    data = {name: Joint(0.0) for name in JOINT_NAMES}
    for k, v in kwargs.items():
        data[k] = Joint(float(v))
    return data


@dataclass
class CharacterExpression:
    name: ExpressionName = "neutral"
    eye_open: float = 1.0
    brow_raise: float = 0.0
    brow_tilt: float = 0.0
    mouth_curve: float = 0.0  # -1 sad, 0 neutral, 1 smile
    mouth_open: float = 0.0
    pupil_x: float = 0.0
    pupil_y: float = 0.0

    @staticmethod
    def from_name(name: ExpressionName) -> "CharacterExpression":
        table: dict[str, CharacterExpression] = {
            "neutral": CharacterExpression("neutral", 1.0, 0.0, 0.0, 0.0, 0.0),
            "happy": CharacterExpression("happy", 0.9, 0.1, 0.0, 0.8, 0.2),
            "serious": CharacterExpression("serious", 0.85, -0.1, 0.15, -0.1, 0.0),
            "surprised": CharacterExpression("surprised", 1.15, 0.35, 0.0, 0.0, 0.55),
            "sad": CharacterExpression("sad", 0.8, -0.15, -0.1, -0.7, 0.05),
            "angry": CharacterExpression("angry", 0.75, -0.25, 0.35, -0.35, 0.05),
            "thinking": CharacterExpression("thinking", 0.9, 0.15, -0.05, -0.05, 0.0, pupil_x=0.25, pupil_y=-0.1),
            "talking": CharacterExpression("talking", 1.0, 0.05, 0.0, 0.2, 0.35),
        }
        return table.get(name, CharacterExpression("neutral"))

    def copy(self) -> "CharacterExpression":
        return CharacterExpression(**self.__dict__)


_LEGACY_JOINT_MAP = {
    "torso_lean": "spine",
    "head_tilt": "neck",
    "left_arm_angle": "shoulder_l",
    "right_arm_angle": "shoulder_r",
    "left_forearm_angle": "elbow_l",
    "right_forearm_angle": "elbow_r",
    "left_leg_angle": "hip_l",
    "right_leg_angle": "hip_r",
    "left_knee_angle": "knee_l",
    "right_knee_angle": "knee_r",
}


@dataclass
class CharacterPose:
    name: PoseName = "idle"
    head_tilt: float = 0.0
    torso_lean: float = 0.0
    left_arm_angle: float = 18.0
    right_arm_angle: float = -18.0
    left_forearm_angle: float = 8.0
    right_forearm_angle: float = -8.0
    left_leg_angle: float = 4.0
    right_leg_angle: float = -4.0
    left_knee_angle: float = 0.0
    right_knee_angle: float = 0.0
    sit_amount: float = 0.0  # 0 standing, 1 sitting
    joints: dict[str, Joint] = field(default_factory=lambda: _joints())

    def __setattr__(self, key: str, value: object) -> None:
        object.__setattr__(self, key, value)
        # Keep legacy fields and joints in sync for compatibility.
        if key == "joints" and isinstance(value, dict):
            # If joints carry explicit non-default rotations, treat joints as authoritative.
            has_explicit = any(
                jname in value and abs(float(value[jname].rotation)) > 1e-9
                for jname in _LEGACY_JOINT_MAP.values()
            )
            if has_explicit:
                for legacy, jname in _LEGACY_JOINT_MAP.items():
                    if jname in value:
                        object.__setattr__(self, legacy, float(value[jname].rotation))
            else:
                for legacy, jname in _LEGACY_JOINT_MAP.items():
                    if legacy in self.__dict__ and jname in value:
                        value[jname].rotation = float(self.__dict__[legacy])
            return
        if key in _LEGACY_JOINT_MAP and "joints" in self.__dict__:
            jname = _LEGACY_JOINT_MAP[key]
            joints = self.__dict__["joints"]
            if jname in joints:
                joints[jname].rotation = float(value)  # type: ignore[arg-type]

    def copy(self) -> "CharacterPose":
        return CharacterPose(
            name=self.name,
            head_tilt=self.head_tilt,
            torso_lean=self.torso_lean,
            left_arm_angle=self.left_arm_angle,
            right_arm_angle=self.right_arm_angle,
            left_forearm_angle=self.left_forearm_angle,
            right_forearm_angle=self.right_forearm_angle,
            left_leg_angle=self.left_leg_angle,
            right_leg_angle=self.right_leg_angle,
            left_knee_angle=self.left_knee_angle,
            right_knee_angle=self.right_knee_angle,
            sit_amount=self.sit_amount,
            joints={k: v.copy() for k, v in self.joints.items()},
        )

    @staticmethod
    def from_joints(name: PoseName, joints: dict[str, Joint] | None = None, **legacy: float) -> "CharacterPose":
        pose = CharacterPose(name=name, **legacy)  # type: ignore[arg-type]
        if joints:
            for k, v in joints.items():
                pose.joints[k] = v.copy() if isinstance(v, Joint) else Joint(float(v))
        pose._sync_legacy_from_joints()
        return pose

    def _sync_legacy_from_joints(self) -> None:
        j = self.joints
        self.torso_lean = j.get("spine", Joint()).rotation
        self.head_tilt = j.get("neck", Joint()).rotation
        self.left_arm_angle = j.get("shoulder_l", Joint()).rotation
        self.right_arm_angle = j.get("shoulder_r", Joint()).rotation
        self.left_forearm_angle = j.get("elbow_l", Joint()).rotation
        self.right_forearm_angle = j.get("elbow_r", Joint()).rotation
        self.left_leg_angle = j.get("hip_l", Joint()).rotation
        self.right_leg_angle = j.get("hip_r", Joint()).rotation
        self.left_knee_angle = j.get("knee_l", Joint()).rotation
        self.right_knee_angle = j.get("knee_r", Joint()).rotation

    @staticmethod
    def from_name(name: PoseName, phase: float = 0.0, t: float | None = None) -> "CharacterPose":
        # phase/t drive deterministic cycles; t in seconds is accepted as alias.
        p = float(phase if t is None else t)
        if name == "idle":
            breathe = math.sin(p * math.tau) * 1.5
            return CharacterPose.from_joints(
                "idle",
                _joints(spine=breathe * 0.3, neck=breathe * 0.2, shoulder_l=16, shoulder_r=-16, elbow_l=6, elbow_r=-6, hip_l=3, hip_r=-3),
            )
        if name == "standing":
            return CharacterPose.from_joints(
                "standing",
                _joints(shoulder_l=15, shoulder_r=-15, elbow_l=5, elbow_r=-5, hip_l=2, hip_r=-2),
            )
        if name in ("walking", "walk"):
            return CharacterPose.walk_cycle(p)
        if name in ("sitting", "sit"):
            return CharacterPose.from_joints(
                "sit",
                _joints(
                    spine=-2,
                    neck=0,
                    shoulder_l=35,
                    shoulder_r=-35,
                    elbow_l=35,
                    elbow_r=-35,
                    hip_l=78,
                    hip_r=-78,
                    knee_l=75,
                    knee_r=-75,
                ),
                sit_amount=1.0,
            )
        if name == "presenting":
            return CharacterPose.from_joints(
                "presenting",
                _joints(spine=2, neck=4, shoulder_l=20, shoulder_r=-75, elbow_l=10, elbow_r=-15),
            )
        if name == "pointing":
            return CharacterPose.from_joints(
                "pointing",
                _joints(spine=1, neck=3, shoulder_l=18, shoulder_r=-85, elbow_l=8, elbow_r=-5, wrist_r=-5),
            )
        if name == "talk":
            gesture = math.sin(p * math.tau)
            return CharacterPose.from_joints(
                "talk",
                _joints(
                    spine=1 + gesture * 0.5,
                    neck=2 + gesture,
                    shoulder_l=28 + gesture * 10,
                    shoulder_r=-32 - gesture * 12,
                    elbow_l=20 + gesture * 8,
                    elbow_r=-25 - gesture * 8,
                    wrist_l=5,
                    wrist_r=-5,
                    hip_l=2,
                    hip_r=-2,
                ),
            )
        if name == "celebrate":
            wave = math.sin(p * math.tau * 2) * 12
            return CharacterPose.from_joints(
                "celebrate",
                _joints(
                    spine=-3,
                    neck=-2,
                    shoulder_l=150,
                    shoulder_r=-150,
                    elbow_l=25 + wave,
                    elbow_r=-25 - wave,
                    wrist_l=15,
                    wrist_r=-15,
                    hip_l=4,
                    hip_r=-4,
                ),
            )
        return CharacterPose.from_joints("idle", _joints(shoulder_l=18, shoulder_r=-18))

    @staticmethod
    def walk_cycle(phase: float) -> "CharacterPose":
        """Deterministic walk cycle driven by normalized phase [0,1]."""
        swing = math.sin(phase * math.tau) * 22
        counter = math.sin(phase * math.tau) * 18
        knee_l = max(0.0, math.sin(phase * math.tau + math.pi)) * 20
        knee_r = max(0.0, math.sin(phase * math.tau)) * 20
        bounce = abs(math.sin(phase * math.tau)) * 1.5
        return CharacterPose.from_joints(
            "walking",
            _joints(
                pelvis=bounce,
                spine=3,
                neck=2 - bounce * 0.3,
                shoulder_l=15 - counter,
                shoulder_r=-15 + counter,
                elbow_l=12 - counter * 0.25,
                elbow_r=-12 + counter * 0.25,
                hip_l=swing,
                hip_r=-swing,
                knee_l=knee_l,
                knee_r=knee_r,
                ankle_l=-knee_l * 0.25,
                ankle_r=-knee_r * 0.25,
            ),
        )


@dataclass
class CharacterSpec:
    skin: skia.Color4f = field(default_factory=lambda: hex_color("#E0AC8E"))
    hair: skia.Color4f = field(default_factory=lambda: hex_color("#3B2F2F"))
    shirt: skia.Color4f = field(default_factory=lambda: hex_color("#2B6CB0"))
    pants: skia.Color4f = field(default_factory=lambda: hex_color("#394B59"))
    shoes: skia.Color4f = field(default_factory=lambda: hex_color("#222222"))
    outline: skia.Color4f = field(default_factory=lambda: hex_color("#1A1A1A"))
    accessory: skia.Color4f = field(default_factory=lambda: hex_color("#D97745"))
    eye_color: skia.Color4f = field(default_factory=lambda: hex_color("#2D3748"))
    scale: float = 1.0
    hair_style: Literal["short", "bob", "bun", "long"] = "short"
    accessory_type: Literal["none", "glasses", "badge", "cap", "headset"] = "none"
    clothing_detail: Literal["plain", "collar", "jacket", "hoodie"] = "plain"
    body_width: float = 1.0
    limb_length: float = 1.0
    name: str = ""
    render_mode: Literal["puppet", "mesh"] = "puppet"


class Character:
    """A 2D character with puppet or mesh-deformation rendering.

    `render_mode` defaults to "puppet" for backward compatibility. The "mesh"
    mode uses a deterministic 2D triangular mesh with linear blend skinning
    (LBS) driven by the same CharacterPose/CharacterExpression API.
    """

    def __init__(self, spec: CharacterSpec | None = None, render_mode: str | None = None):
        self.spec = spec or CharacterSpec()
        if render_mode is not None:
            self.spec.render_mode = render_mode  # type: ignore[assignment]
        self._mesh_rig = None

    @property
    def name(self) -> str:
        return self.spec.name

    @property
    def render_mode(self) -> str:
        return getattr(self.spec, "render_mode", "puppet")

    def _get_mesh_rig(self):
        if self._mesh_rig is None:
            from .mesh_rig import CharacterMeshRig

            self._mesh_rig = CharacterMeshRig.build(self.spec)
        return self._mesh_rig

    def draw(
        self,
        c: Canvas,
        x: float,
        y: float,
        pose: CharacterPose | None = None,
        expression: CharacterExpression | None = None,
        facing: int = 1,
    ) -> None:
        pose = (pose or CharacterPose()).copy()
        expression = expression or CharacterExpression()
        spec = self.spec
        s = spec.scale
        facing = 1 if facing >= 0 else -1

        c.save()
        c.translate(x, y)
        c.scale(facing * s, s)

        if self.render_mode == "mesh":
            self._draw_mesh(c, pose, expression)
        else:
            self._draw_puppet(c, pose, expression)

        c.restore()

    def _draw_mesh(self, c: Canvas, pose: CharacterPose, expression: CharacterExpression) -> None:
        rig = self._get_mesh_rig()
        rig.draw(c, pose, expression, self.spec)

    def _draw_puppet(self, c: Canvas, pose: CharacterPose, expression: CharacterExpression) -> None:
        j = pose.joints
        sit_drop = 26 * pose.sit_amount
        pelvis_rot = j.get("pelvis", Joint()).rotation
        spine_rot = j.get("spine", Joint(pose.torso_lean)).rotation
        neck_rot = j.get("neck", Joint(pose.head_tilt)).rotation

        # Pelvis/root sway
        c.save()
        c.rotate(pelvis_rot, 0, 40 + sit_drop)

        # Legs attach at hips
        self._draw_leg(c, -12, 48 + sit_drop, j.get("hip_l", Joint(pose.left_leg_angle)).rotation, j.get("knee_l", Joint(pose.left_knee_angle)).rotation, j.get("ankle_l", Joint()).rotation, True)
        self._draw_leg(c, 12, 48 + sit_drop, j.get("hip_r", Joint(pose.right_leg_angle)).rotation, j.get("knee_r", Joint(pose.right_knee_angle)).rotation, j.get("ankle_r", Joint()).rotation, False)

        # Torso/spine chain
        c.save()
        c.rotate(spine_rot, 0, 40 + sit_drop)
        self._draw_torso(c, sit_drop)

        # Neck + head
        c.save()
        c.translate(0, -10 + sit_drop)
        self._draw_neck(c, 0)
        c.translate(0, -14)
        c.rotate(neck_rot, 0, 18)
        self._draw_head(c, expression)
        c.restore()

        # Arms attached to shoulders
        self._draw_arm(c, -24, 5 + sit_drop, j.get("shoulder_l", Joint(pose.left_arm_angle)).rotation, j.get("elbow_l", Joint(pose.left_forearm_angle)).rotation, j.get("wrist_l", Joint()).rotation, True)
        self._draw_arm(c, 24, 5 + sit_drop, j.get("shoulder_r", Joint(pose.right_arm_angle)).rotation, j.get("elbow_r", Joint(pose.right_forearm_angle)).rotation, j.get("wrist_r", Joint()).rotation, False)

        c.restore()  # spine/torso
        c.restore()  # pelvis

    # --- parts ---
    def _draw_torso(self, c: Canvas, sit_drop: float) -> None:
        spec = self.spec
        top = -10 + sit_drop
        bw = 56 * spec.body_width
        left = -bw / 2
        c.round_rect(left, top, bw, 62, 14, spec.shirt)
        c.round_rect(left, top, bw, 62, 14, spec.outline, stroke=2)
        if spec.clothing_detail == "collar":
            c.line(-8, top + 2, 0, top + 16, spec.outline, stroke=2)
            c.line(8, top + 2, 0, top + 16, spec.outline, stroke=2)
        elif spec.clothing_detail == "jacket":
            c.line(0, top + 4, 0, top + 56, lerp_color(spec.shirt, skia.Color4f(0, 0, 0, 1), 0.25), stroke=3)
            c.round_rect(left, top, bw, 62, 14, spec.outline, stroke=2)
        elif spec.clothing_detail == "hoodie":
            c.round_rect(left + 10, top + 2, bw - 20, 18, 8, lerp_color(spec.shirt, skia.Color4f(0, 0, 0, 1), 0.12))
            c.round_rect(left, top, bw, 62, 14, spec.outline, stroke=2)
        if spec.accessory_type == "badge":
            c.circle(left + bw - 12, top + 20, 4.5, spec.accessory)
            c.circle(left + bw - 12, top + 20, 4.5, spec.outline, stroke=1.2)

    def _draw_neck(self, c: Canvas, sit_drop: float) -> None:
        spec = self.spec
        c.rect(-8, -8 + sit_drop, 16, 12, spec.skin)
        c.rect(-8, -8 + sit_drop, 16, 12, spec.outline, stroke=2)

    def _draw_head(self, c: Canvas, expr: CharacterExpression) -> None:
        spec = self.spec
        c.circle(0, 0, 24, spec.skin)
        c.circle(0, 0, 24, spec.outline, stroke=2)

        self._draw_hair(c)

        c.circle(-24, 2, 4, spec.skin)
        c.circle(24, 2, 4, spec.skin)
        c.circle(-24, 2, 4, spec.outline, stroke=1.5)
        c.circle(24, 2, 4, spec.outline, stroke=1.5)

        eye_y = -2
        eye_h = 3.2 * max(0.15, expr.eye_open)
        px = expr.pupil_x * 1.2
        py = expr.pupil_y * 1.0
        for ex in (-8, 8):
            c.ellipse(ex, eye_y, 3.2, eye_h, skia.Color4f(1, 1, 1, 1))
            c.ellipse(ex, eye_y, 3.2, eye_h, spec.outline, stroke=1.2)
            c.circle(ex + px, eye_y + 0.3 + py, 1.5 * min(1.0, expr.eye_open), spec.eye_color)

        brow_y = -10 - expr.brow_raise * 3
        tilt = expr.brow_tilt * 4
        c.line(-13, brow_y + tilt, -4, brow_y - tilt, spec.hair, stroke=2.2)
        c.line(4, brow_y - tilt, 13, brow_y + tilt, spec.hair, stroke=2.2)

        mouth_y = 10
        curve = expr.mouth_curve * 5
        open_amt = expr.mouth_open * 4
        if open_amt > 1.0:
            c.ellipse(0, mouth_y + 1, 5, max(1.5, open_amt), hex_color("#6B2B2B"))
            c.ellipse(0, mouth_y + 1, 5, max(1.5, open_amt), spec.outline, stroke=1.4)
        else:
            path_points_left = (-6, mouth_y - curve * 0.2)
            path_points_mid = (0, mouth_y + curve)
            path_points_right = (6, mouth_y - curve * 0.2)
            c.line(*path_points_left, *path_points_mid, spec.outline, stroke=2)
            c.line(*path_points_mid, *path_points_right, spec.outline, stroke=2)

        self._draw_accessory(c)

    def _draw_hair(self, c: Canvas) -> None:
        spec = self.spec
        if spec.hair_style == "short":
            c.circle(0, -4, 24, spec.hair)
            c.rect(-24, -4, 48, 16, spec.skin)
            c.circle(0, 0, 24, spec.outline, stroke=2)
            c.round_rect(-20, -22, 40, 14, 8, spec.hair)
        elif spec.hair_style == "bob":
            c.round_rect(-26, -24, 52, 44, 20, spec.hair)
            c.ellipse(0, 4, 18, 18, spec.skin)
        elif spec.hair_style == "bun":
            c.circle(0, -4, 24, spec.hair)
            c.rect(-24, -2, 48, 16, spec.skin)
            c.circle(0, 0, 24, spec.outline, stroke=2)
            c.circle(0, -28, 7, spec.hair)
            c.circle(0, -28, 7, spec.outline, stroke=1.5)
        elif spec.hair_style == "long":
            c.round_rect(-27, -24, 54, 58, 22, spec.hair)
            c.ellipse(0, 2, 18, 20, spec.skin)
            c.round_rect(-20, -23, 40, 14, 8, spec.hair)

    def _draw_accessory(self, c: Canvas) -> None:
        spec = self.spec
        if spec.accessory_type == "glasses":
            c.circle(-8, -2, 6, spec.outline, stroke=2)
            c.circle(8, -2, 6, spec.outline, stroke=2)
            c.line(-2, -2, 2, -2, spec.outline, stroke=2)
        elif spec.accessory_type == "badge":
            c.circle(14, -12, 3.5, spec.accessory)
            c.circle(14, -12, 3.5, spec.outline, stroke=1.2)
        elif spec.accessory_type == "cap":
            c.round_rect(-24, -20, 48, 10, 4, spec.accessory)
            c.round_rect(0, -14, 28, 6, 3, spec.accessory)
            c.round_rect(-24, -20, 48, 10, 4, spec.outline, stroke=1.5)
        elif spec.accessory_type == "headset":
            c.circle(0, -2, 25, spec.outline, stroke=2.5)
            c.rect(-28, -2, 10, 16, spec.skin)  # open lower face area
            c.circle(0, 0, 24, spec.outline, stroke=2)
            c.round_rect(-30, -4, 8, 18, 3, spec.accessory)
            c.round_rect(22, -4, 8, 18, 3, spec.accessory)

    def _draw_arm(
        self,
        c: Canvas,
        sx: float,
        sy: float,
        upper_angle: float,
        forearm_angle: float,
        wrist_angle: float | bool = 0.0,
        left: bool = True,
    ) -> None:
        # Back-compat: old signature passed left as 6th arg.
        if isinstance(wrist_angle, bool):
            left = wrist_angle
            wrist_angle = 0.0
        spec = self.spec
        L = spec.limb_length
        c.save()
        c.translate(sx, sy)
        c.rotate(upper_angle, 0, 0)
        c.round_rect(-7, 0, 14, 34 * L, 6, spec.shirt)
        c.round_rect(-7, 0, 14, 34 * L, 6, spec.outline, stroke=1.8)
        c.translate(0, 30 * L)
        c.rotate(forearm_angle, 0, 0)
        c.round_rect(-6, 0, 12, 28 * L, 6, spec.skin)
        c.round_rect(-6, 0, 12, 28 * L, 6, spec.outline, stroke=1.6)
        c.translate(0, 28 * L)
        c.rotate(float(wrist_angle), 0, 0)
        c.circle(0, 3, 6, spec.skin)
        c.circle(0, 3, 6, spec.outline, stroke=1.5)
        c.restore()

    def _draw_leg(
        self,
        c: Canvas,
        sx: float,
        sy: float,
        upper_angle: float,
        knee_angle: float,
        ankle_angle: float | bool = 0.0,
        left: bool = True,
    ) -> None:
        # Back-compat: old signature passed left as 6th arg.
        if isinstance(ankle_angle, bool):
            left = ankle_angle
            ankle_angle = 0.0
        spec = self.spec
        L = spec.limb_length
        c.save()
        c.translate(sx, sy)
        c.rotate(upper_angle, 0, 0)
        c.round_rect(-8, 0, 16, 38 * L, 7, spec.pants)
        c.round_rect(-8, 0, 16, 38 * L, 7, spec.outline, stroke=1.8)
        c.translate(0, 34 * L)
        c.rotate(knee_angle, 0, 0)
        c.round_rect(-7, 0, 14, 34 * L, 7, spec.pants)
        c.round_rect(-7, 0, 14, 34 * L, 7, spec.outline, stroke=1.8)
        c.translate(0, 32 * L)
        c.rotate(float(ankle_angle), 0, 0)
        c.round_rect(-9, 0, 22, 10, 4, spec.shoes)
        c.round_rect(-9, 0, 22, 10, 4, spec.outline, stroke=1.5)
        c.restore()

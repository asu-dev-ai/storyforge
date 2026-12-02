"""Lightweight keyframe animation and choreography helpers.

This module is intentionally small and dependency-free (stdlib only). It is
designed for deterministic procedural renders where frame time is known.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

import math


EasingFn = Callable[[float], float]


def clamp01(t: float) -> float:
    return max(0.0, min(1.0, float(t)))


def linear(t: float) -> float:
    return clamp01(t)


def ease_in_out(t: float) -> float:
    t = clamp01(t)
    if t < 0.5:
        return 4 * t * t * t
    return 1 - (-2 * t + 2) ** 3 / 2


def ease_out_cubic(t: float) -> float:
    t = clamp01(t)
    return 1 - (1 - t) ** 3


def ease_in_cubic(t: float) -> float:
    t = clamp01(t)
    return t * t * t


def ease_out_back(t: float) -> float:
    t = clamp01(t)
    c1 = 1.70158
    c3 = c1 + 1
    return 1 + c3 * pow(t - 1, 3) + c1 * pow(t - 1, 2)


def step_end(t: float) -> float:
    return 1.0 if t >= 1.0 else 0.0


EASINGS: dict[str, EasingFn] = {
    "linear": linear,
    "ease_in_out": ease_in_out,
    "ease_out_cubic": ease_out_cubic,
    "ease_in_cubic": ease_in_cubic,
    "ease_out_back": ease_out_back,
    "step": step_end,
}


def get_easing(name: str | EasingFn | None) -> EasingFn:
    if name is None:
        return linear
    if callable(name):
        return name
    return EASINGS.get(name, linear)


def _is_number(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def lerp_value(a: Any, b: Any, t: float) -> Any:
    """Interpolate numbers, tuples/lists, dicts with numeric leaves, or fallback to step."""
    t = clamp01(t)
    if _is_number(a) and _is_number(b):
        return float(a) + (float(b) - float(a)) * t
    if isinstance(a, (tuple, list)) and isinstance(b, (tuple, list)) and len(a) == len(b):
        out = [lerp_value(x, y, t) for x, y in zip(a, b)]
        return type(a)(out)
    if isinstance(a, dict) and isinstance(b, dict):
        keys = set(a.keys()) | set(b.keys())
        out: dict[str, Any] = {}
        for k in keys:
            if k in a and k in b:
                out[k] = lerp_value(a[k], b[k], t)
            else:
                out[k] = b[k] if t >= 1.0 else a.get(k, b.get(k))
        return out
    return b if t >= 1.0 else a


@dataclass
class Keyframe:
    time: float
    value: Any
    easing: str | EasingFn = "linear"
    label: str | None = None


@dataclass
class Track:
    name: str
    keyframes: list[Keyframe] = field(default_factory=list)
    default: Any = None

    def add(self, time: float, value: Any, easing: str | EasingFn = "linear", label: str | None = None) -> "Track":
        self.keyframes.append(Keyframe(float(time), value, easing, label))
        self.keyframes.sort(key=lambda k: k.time)
        return self

    def value_at(self, t: float) -> Any:
        if not self.keyframes:
            return self.default
        t = float(t)
        kfs = self.keyframes
        if t <= kfs[0].time:
            return kfs[0].value
        if t >= kfs[-1].time:
            return kfs[-1].value
        for i in range(len(kfs) - 1):
            a, b = kfs[i], kfs[i + 1]
            if a.time <= t <= b.time:
                span = b.time - a.time
                local = 1.0 if span <= 1e-9 else (t - a.time) / span
                eased = get_easing(b.easing)(local)
                return lerp_value(a.value, b.value, eased)
        return kfs[-1].value


@dataclass
class CameraCut:
    time: float
    name: str = "cut"
    camera: Any = None


class Timeline:
    """Collection of named tracks evaluated at a given time."""

    def __init__(self) -> None:
        self.tracks: dict[str, Track] = {}
        self.cuts: list[CameraCut] = []
        self.events: list[dict[str, Any]] = []

    def track(self, name: str, default: Any = None) -> Track:
        if name not in self.tracks:
            self.tracks[name] = Track(name=name, default=default)
        return self.tracks[name]

    def set(self, name: str, time: float, value: Any, easing: str | EasingFn = "linear", label: str | None = None) -> "Timeline":
        self.track(name).add(time, value, easing=easing, label=label)
        return self

    def value(self, name: str, t: float, default: Any = None) -> Any:
        track = self.tracks.get(name)
        if track is None:
            return default
        v = track.value_at(t)
        return default if v is None else v

    def values_at(self, t: float) -> dict[str, Any]:
        return {name: tr.value_at(t) for name, tr in self.tracks.items()}

    def add_cut(self, time: float, name: str = "cut", camera: Any = None) -> "Timeline":
        self.cuts.append(CameraCut(float(time), name=name, camera=camera))
        self.cuts.sort(key=lambda c: c.time)
        return self

    def active_cut(self, t: float) -> CameraCut | None:
        active = None
        for cut in self.cuts:
            if cut.time <= t + 1e-9:
                active = cut
            else:
                break
        return active

    def add_event(self, time: float, name: str, **payload: Any) -> "Timeline":
        self.events.append({"time": float(time), "name": name, **payload})
        self.events.sort(key=lambda e: e["time"])
        return self

    def events_between(self, t0: float, t1: float) -> list[dict[str, Any]]:
        lo, hi = sorted([float(t0), float(t1)])
        return [e for e in self.events if lo <= e["time"] <= hi]


# ---------------------------------------------------------------------------
# Choreography helpers
# ---------------------------------------------------------------------------

def enter(t: float, start: float, duration: float = 0.6, *, easing: str | EasingFn = "ease_out_cubic", from_x: float = -120.0, from_alpha: float = 0.0) -> dict[str, float]:
    """Simple enter transition values for position/alpha."""
    p = get_easing(easing)(clamp01((t - start) / max(1e-9, duration)))
    return {
        "x_offset": (1.0 - p) * float(from_x),
        "alpha": float(from_alpha) + (1.0 - float(from_alpha)) * p,
        "progress": p,
        "active": t >= start,
    }


def exit(t: float, start: float, duration: float = 0.6, *, easing: str | EasingFn = "ease_in_cubic", to_x: float = 120.0, to_alpha: float = 0.0) -> dict[str, float]:
    """Simple exit transition values for position/alpha."""
    p = get_easing(easing)(clamp01((t - start) / max(1e-9, duration)))
    return {
        "x_offset": p * float(to_x),
        "alpha": 1.0 + (float(to_alpha) - 1.0) * p,
        "progress": p,
        "active": t <= start + duration,
    }


def move_to(t: float, start: float, duration: float, p0: tuple[float, float], p1: tuple[float, float], *, easing: str | EasingFn = "ease_in_out") -> tuple[float, float]:
    p = get_easing(easing)(clamp01((t - start) / max(1e-9, duration)))
    return (
        p0[0] + (p1[0] - p0[0]) * p,
        p0[1] + (p1[1] - p0[1]) * p,
    )


def gesture_at(t: float, start: float, duration: float = 0.8, *, hold: float = 0.2) -> float:
    """Returns 0..1 intensity for a gesture window with attack/hold/release."""
    if duration <= 0:
        return 0.0
    dt = t - start
    if dt < 0 or dt > duration:
        return 0.0
    attack = max(0.001, duration * 0.25)
    release = max(0.001, duration * 0.25)
    hold_d = max(0.0, min(duration - attack - release, hold))
    if dt < attack:
        return ease_out_cubic(dt / attack)
    if dt < attack + hold_d:
        return 1.0
    rel_t = dt - attack - hold_d
    rel_d = max(0.001, duration - attack - hold_d)
    return 1.0 - ease_in_cubic(rel_t / rel_d)


def camera_cut_marks(*times: float, prefix: str = "cut") -> list[CameraCut]:
    return [CameraCut(float(t), name=f"{prefix}_{i+1}") for i, t in enumerate(times)]


def hold_last(value: Any) -> Any:
    """Semantic helper for callers; Track already holds last value."""
    return value
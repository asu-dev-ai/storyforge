"""Model-free procedural visual module package for documentary_factory.

Provides deterministic 2D drawing primitives, reusable characters, backgrounds,
infographics, motion helpers, animation/choreography, reusable assets, and
basic quality checks built on skia, Pillow, and numpy.
"""

from .palette import Palette, hex_color, lerp_color, contrast_ratio
from .primitives import Canvas
from .characters import Character, CharacterPose, CharacterExpression, CharacterSpec, Joint, JOINT_NAMES
from .backgrounds import draw_office, draw_city, draw_landscape, draw_infographic_background
from .infographics import BarChart, LabelBox, animated_value
from .motion import Camera, ease_in_out, lerp, apply_camera, parallax_offset
from .quality import QualityReport, analyze_frame
from .asset_library import AssetLibrary, StylePreset, get_default_asset_library, get_style
from .animation import Timeline, Keyframe, Track, CameraCut, enter, exit, move_to, gesture_at

__all__ = [
    "Palette",
    "hex_color",
    "lerp_color",
    "contrast_ratio",
    "Canvas",
    "Character",
    "CharacterPose",
    "CharacterExpression",
    "CharacterSpec",
    "Joint",
    "JOINT_NAMES",
    "draw_office",
    "draw_city",
    "draw_landscape",
    "draw_infographic_background",
    "BarChart",
    "LabelBox",
    "animated_value",
    "Camera",
    "ease_in_out",
    "lerp",
    "apply_camera",
    "parallax_offset",
    "QualityReport",
    "analyze_frame",
    "AssetLibrary",
    "StylePreset",
    "get_default_asset_library",
    "get_style",
    "Timeline",
    "Keyframe",
    "Track",
    "CameraCut",
    "enter",
    "exit",
    "move_to",
    "gesture_at",
]

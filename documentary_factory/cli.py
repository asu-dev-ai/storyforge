from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

try:
    from .adapters.storyforge_adapter import adapt_to_storyforge, load_scene_or_project
    from .core.validate import validate_project, validate_scene
except ImportError:  # Allows `python documentary_factory/cli.py ...`
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from documentary_factory.adapters.storyforge_adapter import adapt_to_storyforge, load_scene_or_project
    from documentary_factory.core.validate import validate_project, validate_scene


def _load_json(path: str) -> dict:
    with Path(path).open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise ValueError("Input JSON must be an object")
    return data


def cmd_validate_scene(args: argparse.Namespace) -> int:
    data = _load_json(args.json)
    errors = validate_scene(data)
    if errors:
        print("INVALID")
        for err in errors:
            print(f"- {err}")
        return 1
    print("VALID")
    return 0


def cmd_to_storyforge(args: argparse.Namespace) -> int:
    data = load_scene_or_project(args.project_json)
    # Best-effort: accept scene or project payload.
    if "scene_id" in data and "project_id" not in data and "chapters" not in data and "scenes" not in data:
        errors = validate_scene(data)
    else:
        # allow project-like scene lists without project_id by synthesizing.
        if "project_id" not in data and "scenes" in data and isinstance(data.get("scenes"), list):
            data = dict(data)
            data.setdefault("project_id", data.get("id", "project"))
        errors = validate_project(data) if ("project_id" in data or "chapters" in data or "scenes" in data) else validate_scene(data)
    if errors:
        print("INVALID INPUT")
        for err in errors:
            print(f"- {err}")
        return 1

    result = adapt_to_storyforge(data, args.out)
    print(f"Wrote Storyforge files to {result['out_dir']}")
    print(f"- script.json: {result['script']}")
    print(f"- shots.json:  {result['shots']}")
    print(f"- cues.json:   {result['cues']}")
    print(f"Scenes: {result['scene_count']}  Duration: {result['duration_s']}s")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="documentary_factory", description="Model-free documentary factory utilities")
    sub = parser.add_subparsers(dest="command", required=True)

    p_validate = sub.add_parser("validate-scene", help="Validate a SceneSpec JSON file")
    p_validate.add_argument("json", help="Path to SceneSpec JSON")
    p_validate.set_defaults(func=cmd_validate_scene)

    p_storyforge = sub.add_parser("to-storyforge", help="Convert SceneSpec/Project JSON to Storyforge script/shots/cues")
    p_storyforge.add_argument("project_json", help="Path to project or scene JSON")
    p_storyforge.add_argument("--out", required=True, help="Output directory for script.json, shots.json, cues.json")
    p_storyforge.set_defaults(func=cmd_to_storyforge)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

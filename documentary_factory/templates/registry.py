"""Template/category registry for Documentary Factory.

Loads category JSON files from `templates/categories/` and exposes lookup helpers.
All data is local and model-free.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

CATEGORIES_DIR = Path(__file__).resolve().parent / "categories"

REQUIRED_CATEGORY_FIELDS = [
    "id",
    "name",
    "story_structure",
    "opening_style",
    "chapter_patterns",
    "pacing",
    "visual_language",
    "motion_presets",
    "camera_movements",
    "transitions",
    "sound_design",
    "infographic_styles",
    "thumbnail_style",
    "visual_template_variants",
]

REQUIRED_VARIANT_FIELDS = [
    "id",
    "name",
    "story_structure",
    "opening_style",
    "chapter_patterns",
    "pacing",
    "visual_language",
    "motion_presets",
    "camera_movements",
    "transitions",
    "sound_design",
    "infographic_styles",
    "thumbnail_style",
]


class TemplateRegistryError(ValueError):
    """Raised when category/template data is invalid."""


@dataclass(frozen=True)
class CategorySummary:
    id: str
    name: str
    description: str
    path: Path
    variant_ids: tuple[str, ...]


def _load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict):
        raise TemplateRegistryError(f"Category file must contain a JSON object: {path}")
    return data


def validate_category(data: dict[str, Any], *, source: str | Path = "<memory>") -> None:
    missing = [field for field in REQUIRED_CATEGORY_FIELDS if field not in data]
    if missing:
        raise TemplateRegistryError(f"Missing required fields in {source}: {', '.join(missing)}")

    variants = data.get("visual_template_variants")
    if not isinstance(variants, list) or len(variants) < 2:
        raise TemplateRegistryError(
            f"{source}: visual_template_variants must be a list with at least 2 variants"
        )

    seen: set[str] = set()
    for i, variant in enumerate(variants):
        if not isinstance(variant, dict):
            raise TemplateRegistryError(f"{source}: variant[{i}] must be an object")
        vmissing = [field for field in REQUIRED_VARIANT_FIELDS if field not in variant]
        if vmissing:
            raise TemplateRegistryError(
                f"{source}: variant[{i}] missing fields: {', '.join(vmissing)}"
            )
        vid = variant.get("id")
        if not isinstance(vid, str) or not vid.strip():
            raise TemplateRegistryError(f"{source}: variant[{i}] has invalid id")
        if vid in seen:
            raise TemplateRegistryError(f"{source}: duplicate variant id '{vid}'")
        seen.add(vid)


def load_category(category_id: str, categories_dir: Path | str = CATEGORIES_DIR) -> dict[str, Any]:
    """Load and validate a category by id."""
    path = Path(categories_dir) / f"{category_id}.json"
    if not path.exists():
        raise FileNotFoundError(f"Category not found: {category_id} ({path})")
    data = _load_json(path)
    validate_category(data, source=path)
    if data.get("id") != category_id:
        raise TemplateRegistryError(
            f"Category id mismatch: file {path} contains id={data.get('id')!r}"
        )
    return data


def list_categories(categories_dir: Path | str = CATEGORIES_DIR) -> list[CategorySummary]:
    """List available category files with basic metadata."""
    base = Path(categories_dir)
    if not base.exists():
        return []
    summaries: list[CategorySummary] = []
    for path in sorted(base.glob("*.json")):
        data = _load_json(path)
        validate_category(data, source=path)
        variants = data.get("visual_template_variants", [])
        summaries.append(
            CategorySummary(
                id=str(data["id"]),
                name=str(data.get("name", data["id"])),
                description=str(data.get("description", "")),
                path=path,
                variant_ids=tuple(v.get("id", "") for v in variants if isinstance(v, dict)),
            )
        )
    return summaries


class TemplateRegistry:
    """In-memory registry over local category template files."""

    def __init__(self, categories_dir: Path | str = CATEGORIES_DIR, autoload: bool = True):
        self.categories_dir = Path(categories_dir)
        self._categories: dict[str, dict[str, Any]] = {}
        if autoload:
            self.reload()

    def reload(self) -> None:
        self._categories.clear()
        if not self.categories_dir.exists():
            return
        for path in sorted(self.categories_dir.glob("*.json")):
            data = _load_json(path)
            validate_category(data, source=path)
            cid = str(data["id"])
            if cid in self._categories:
                raise TemplateRegistryError(f"Duplicate category id '{cid}' in {self.categories_dir}")
            self._categories[cid] = data

    def list_ids(self) -> list[str]:
        return sorted(self._categories.keys())

    def list(self) -> list[dict[str, Any]]:
        return [self._categories[k] for k in self.list_ids()]

    def get(self, category_id: str) -> dict[str, Any]:
        try:
            return self._categories[category_id]
        except KeyError as e:
            raise KeyError(f"Unknown category: {category_id}") from e

    def get_variant(self, category_id: str, variant_id: str) -> dict[str, Any]:
        category = self.get(category_id)
        for variant in category.get("visual_template_variants", []):
            if isinstance(variant, dict) and variant.get("id") == variant_id:
                return variant
        raise KeyError(f"Unknown variant '{variant_id}' in category '{category_id}'")

    def summary(self) -> list[dict[str, Any]]:
        rows = []
        for category in self.list():
            variants = category.get("visual_template_variants", [])
            rows.append(
                {
                    "id": category["id"],
                    "name": category.get("name"),
                    "description": category.get("description", ""),
                    "variant_count": len(variants),
                    "variant_ids": [v.get("id") for v in variants if isinstance(v, dict)],
                }
            )
        return rows

# Templates

Local category templates for documentary generation.

## Files

- `registry.py` - loads/validates categories from `categories/*.json`
- `categories/*.json` - 5 initial categories: `history`, `technology`, `business_finance`, `science`, `biography`

## Category fields

Each category includes:
- `story_structure`
- `opening_style`
- `chapter_patterns`
- `pacing`
- `visual_language`
- `motion_presets`
- `camera_movements`
- `transitions`
- `sound_design`
- `infographic_styles`
- `thumbnail_style`
- `visual_template_variants` (at least 2 variants per category)

## Usage

```python
from documentary_factory.templates import TemplateRegistry

reg = TemplateRegistry()
print(reg.summary())
category = reg.get("science")
variant = reg.get_variant("science", "science_wonder")
```

# Documentary Factory (Scaffolding)

Local, model-free scaffolding for a documentary production pipeline. This package provides template data, provider interfaces, prompt registries, and file-based job manifests. **No external AI calls are made by default.**

## Structure

```text
documentary_factory/
  ai/
    provider.py          # TextModelProvider protocol/base, MockProvider, IcemanProvider stub, config loader
    prompt_registry.py   # Versioned prompt templates for 3 stages
  jobs/
    queue.py             # File-based job manifests with scene-level retry metadata
  templates/
    registry.py          # Category template loader/registry
    categories/          # 5 initial category JSON templates
```

## Templates

Categories: `history`, `technology`, `business_finance`, `science`, `biography`.

Each category includes: `story_structure`, `opening_style`, `chapter_patterns`, `pacing`, `visual_language`, `motion_presets`, `camera_movements`, `transitions`, `sound_design`, `infographic_styles`, `thumbnail_style`, and `visual_template_variants` (2 variants per category).

```python
from documentary_factory.templates import TemplateRegistry

reg = TemplateRegistry()
print(reg.list_ids())
history = reg.get("history")
variant = reg.get_variant("history", "history_archive")
```

## AI Providers (model-free)

`MockProvider` is deterministic and local. `IcemanProvider` is a stub that raises `NotImplementedError` with a "verify docs first" message.

```python
from documentary_factory.ai import MockProvider, load_provider_config, create_provider, get_prompt

provider = MockProvider()
text = provider.generate("Summarize this idea", system="Be concise")

# Config-driven (JSON file or dict)
cfg = load_provider_config(overrides={"provider": "mock", "model": "mock-v1"})
provider = create_provider(cfg)

# Prompt template lookup
tpl = get_prompt("scriptwriter", version="v1")
```

Use `PromptRegistry` for rendering:

```python
from documentary_factory.ai import PromptRegistry

prompts = PromptRegistry()
msg = prompts.render(
    "idea_understanding",
    idea="The fall of the Roman Republic",
    audience="general",
    duration_minutes=12,
    category_hint="history",
)
# msg["system"], msg["user"]
```

## Jobs / Queue

Simple file-based JSON manifests. No daemon.

```python
from documentary_factory.jobs import JobQueue

q = JobQueue("./.jobs")
job = q.create_job(job_type="documentary", payload={"topic": "Rome"}, scenes=["intro", "act1", "act2"])
q.mark_scene_running(job["job_id"], "intro")
q.mark_scene_completed(job["job_id"], "intro")
q.mark_scene_failed(job["job_id"], "act1", "render error")
if q.can_retry_scene(job["job_id"], "act1"):
    q.retry_scene(job["job_id"], "act1")
print(q.get_job(job["job_id"])["status"])
```

Statuses: `pending`, `running`, `completed`, `failed`. Scene retry metadata includes `attempts`, `max_retries`, `last_error`, timestamps.

## Notes

- Local/model-free by design.
- No real external model API calls.
- Before implementing real providers, verify official docs/contracts/auth/terms.

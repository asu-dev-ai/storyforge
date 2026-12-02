# AI (Model-Free Scaffolding)

Provider interfaces and prompt templates for documentary pipeline stages. No external API calls are implemented.

## Provider

- `TextModelProvider` - protocol/base interface (`generate(prompt, system=None, **kwargs) -> str`)
- `MockProvider` - deterministic local provider for tests/offline use
- `IcemanProvider` - stub only; raises `NotImplementedError` with "verify docs first" message
- `load_provider_config` - loads JSON config file / dict overrides
- `create_provider` - factory from config

Example config (`provider.json`):

```json
{
  "provider": "mock",
  "model": "mock-v1",
  "temperature": 0.0,
  "max_tokens": 1024
}
```

## Prompt Registry

Versioned templates for 3 stages:
- `idea_understanding`
- `scriptwriter`
- `scene_director`

```python
from documentary_factory.ai import PromptRegistry

registry = PromptRegistry()
print(registry.stages())
msg = registry.render("scene_director", script_json={"title": "Demo"}, template_json={"id": "history"})
```

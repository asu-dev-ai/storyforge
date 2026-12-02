# 10 — AI Provider Abstraction Design

## Goal
Provider-independent text AI layer for research, script, scene planning, QA. No provider is mandatory for visual rendering.

## Interface (conceptual)
```python
class TextModelProvider(Protocol):
    name: str
    def capabilities(self) -> ProviderCapabilities: ...
    def generate(self, req: GenerationRequest) -> GenerationResponse: ...
```

## Core types
- `ProviderCapabilities`: streaming, json_schema, tool_calling, max_context, max_output, rate_limits_known.
- `GenerationRequest`: model, messages, system, temperature, max_tokens, response_format(json_schema?), metadata(stage, project_id).
- `GenerationResponse`: text, structured_json, usage(tokens/cost_estimate), provider, model, latency_ms, raw_id.
- `ProviderError`: auth, rate_limit, timeout, invalid_request, unsupported_feature, content_filter.

## Adapters
- `MockProvider` — deterministic tests, no network.
- `OpenAICompatibleProvider` — generic base for compatible APIs (only when verified).
- `IcemanProvider` — **placeholder until verified**; no fabricated endpoint.
- `LiteLLMProvider` — optional later if selected.

## Config
```yaml
ai:
  default_provider: mock
  providers:
    iceman:
      enabled: false
      base_url: ${ICEMAN_BASE_URL}
      api_key_env: ICEMAN_API_KEY
      model: ${ICEMAN_MODEL}
  stage_overrides:
    research: iceman
    scriptwriter: iceman
    fact_check: iceman
```

## Policies
- Retry with backoff on transient/rate-limit errors.
- Fallback provider per stage (optional).
- Structured output validation (Pydantic/JSON Schema) with repair retry.
- Usage/cost logging per stage; configurable limits.
- Secrets from env/secret store; never hardcode.
# 09 — Iceman Free Provider Verification

## Status: **Unverified / Not integrated**

## What was attempted
- Repository audit: no Iceman endpoint/model/auth details found in workspace.
- Public web search: no authoritative Iceman Free API documentation found via available search.

## Required before integration (per master prompt)
- API endpoint
- Authentication method
- Model identifier
- Request/response format
- Streaming support
- Context limits
- Rate limits
- Free usage restrictions
- Tool/function calling support
- Structured JSON output support

## Current decision
- **Do not invent API details.**
- **Do not hardcode Iceman as only provider.**
- Implement a provider-agnostic `TextModelProvider` interface and a `MockProvider` for tests.
- Add `IcemanProviderAdapter` only after real docs and a live test. If Iceman is OpenAI-compatible and documented, route through generic OpenAI-compatible adapter; otherwise build dedicated adapter.

## Missing information to obtain from user/docs
1. Official Iceman API base URL and docs link.
2. Auth header/token format.
3. Model name/id for "Iceman Free".
4. Example request/response and error codes.
5. Limits/terms for free usage.
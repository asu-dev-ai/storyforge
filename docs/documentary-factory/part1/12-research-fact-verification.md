# 12 — Research and Factual Accuracy Architecture

## Story modes
| Mode | Rules |
|---|---|
| `factual` | Verifiable claims only; citations required; unverified claims labeled; conflicts surfaced. |
| `fictional` | Original characters/events; clearly labeled fictional; no fake real evidence. |
| `inspired_by_real_events` | Separate factual vs fictional claims; no fabricated evidence presented as genuine. |

## Research adapter (provider-independent)
```text
ResearchQuery -> ResearchAdapter.search() -> SourceRecord[] -> EvidenceNote[] -> ClaimCitationMap
```
- `SourceRecord`: url, title, publisher, date, snippet, retrieved_at, license/usage_note.
- `EvidenceNote`: claim, support_type, source_ids, confidence, conflicts.
- `ClaimCitationMap`: script_span_id -> evidence_ids.

## Verification rules
- Never invent real quotations, historical events, sources, or statistics.
- Dates/names/locations in factual mode require evidence or explicit "unverified" label.
- Fact-check stage produces claim table; QA blocks factual render if critical claims unverified (configurable).
- All citations retained in project metadata and optional on-screen/source description output.

## Initial implementation
- Manual source input + web search adapter interface.
- No scraping behind paywalls; respect robots/terms.
- Store evidence as JSON alongside project.
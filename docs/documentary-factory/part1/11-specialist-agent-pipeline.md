# 11 — Specialist Agent Pipeline

## Stages (text-only)
| Stage | Input | Output | Validation |
|---|---|---|---|
| 1. Idea Understanding | short idea, settings | concept brief, intent, ambiguities | required fields |
| 2. Topic Analysis | brief | scope, subtopics, risks/sensitivity | no hallucinated facts |
| 3. Audience & Story Strategy | brief, topic | audience, tone, hook strategy | aligns with mode |
| 4. Research Planning | topic, mode | research questions, source plan | factual mode requires sources |
| 5. Research & Evidence | plan | evidence notes, citations, conflicts | citations attached |
| 6. Story Architect | brief+evidence | outline, chapters, arc | chapter timing budget |
| 7. Documentary Scriptwriter | outline | narration script, beat timing | readability, no repetition |
| 8. Narrative Editor | script | polished script, pacing notes | quality rubric |
| 9. Fact-checking | script, evidence | claim table: verified/unverified/fictional | no invented real quotes/stats |
| 10. Visual Creative Director | script, category | visual style bible, motif plan | model-free constraints |
| 11. Scene Director | script+style | SceneSpec JSON per scene | schema validation |
| 12. Continuity Supervisor | scenes/assets | continuity report, fixes | character/term consistency |
| 13. Quality Critic | all outputs | scorecard, pass/fail, revisions | measurable criteria |

## Orchestration
- Sequential by default; parallelizable where independent (e.g., research + style exploration).
- Checkpoint after each stage; store inputs/outputs/prompts/model/version.
- Human approval optional before render.
- Stage-level model override via config.

## Output contract
- Every stage emits `stage_result.json` with: `stage`, `version`, `provider`, `model`, `inputs_hash`, `output`, `validation`, `warnings`.
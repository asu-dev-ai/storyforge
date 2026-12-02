# 08 — AI Framework Candidate Evaluation (Documentation-Level)

> Evaluation is documentation-level as of audit date. No packages installed; no runtime claims. Licenses/capabilities must be re-verified against current upstream before adoption.

| Candidate | Intended role | Strengths | Risks/Cost | License (verify) | Recommendation |
|---|---|---|---|---|---|
| PydanticAI | Typed agents, structured outputs, validation/retries | Good fit for specialist stage schemas and output validation | Adds dependency; model/provider behavior still varies | MIT (verify upstream) | **Candidate** for agent/stage layer |
| LiteLLM | Provider-independent model interface, fallback, tracking | Useful if multiple LLM providers needed | Abstraction leaks; provider-specific features uneven | MIT (verify upstream) | **Candidate** if >=2 providers or OpenAI-compatible routing needed |
| LangGraph | Stateful workflows/checkpoints/HITL | Fits long-running multi-stage documentary jobs | Complexity/overhead; may overlap with simple job state machine | MIT (verify upstream) | **Defer** until long-running checkpointed workflows proven necessary |
| DSPy | Prompt optimization/eval-driven improvement | Useful for prompt regression/optimization studio | Learning curve; requires eval datasets; can overcomplicate early | MIT (verify upstream) | **Defer** for MVP; add behind prompt-eval interface |
| Promptfoo | Prompt/model eval, regression testing | Good for prompt QA and CI evals | Node/tooling integration; test dataset curation needed | MIT (verify upstream) | **Candidate** for prompt evaluation CI |

## Smallest viable combination (recommended)
- **Phase A:** custom lightweight provider abstraction + Pydantic schemas/validation (or PydanticAI if adopted) + simple JSON prompt registry.
- **Phase B:** add LiteLLM only when real provider switching/fallback needed.
- **Phase C:** add Promptfoo for prompt regression; add DSPy only after eval datasets exist.
- **Avoid now:** LangGraph unless job persistence/checkpoint/HITL requirements exceed simple state machine.

## Non-negotiables
- AI used only for text/research/planning/evaluation tasks.
- No AI framework becomes mandatory for visual rendering.
- Provider keys/config optional; mock/offline mode for tests.
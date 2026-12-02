# Part 1 — Project Audit, AI Intelligence, and Documentary Production Architecture

Status: **Drafted (audit + architecture plan)**. No large rewrite performed. Existing Storyforge app preserved.

## Scope completed in this pass
- Phase Zero audit of current repository (Storyforge/Remotion/GitHub Actions).
- Architecture, pipeline, dependency, reuse/replacement, bottleneck, integration, roadmap docs.
- AI framework candidate evaluation (documentation-level; no installs).
- Iceman Free provider investigation (no public API spec verified; abstraction designed, no fabricated integration).
- Specialist agent pipeline, research/fact-verification, category/template architecture designs.
- Implementation plan with dependencies and risks.

## Key finding
The existing repo is a **short-form procedural video pipeline** (Skia + FFmpeg + Fish Audio TTS + Remotion scaffold + GitHub Actions), not a full documentary platform. It is a good foundation for rendering/QC/CI adapters, but documentary research, long-form script, scene graph, asset library, job queue, project persistence, and frontend require new modular subsystems.

## Deliverables
- [00-existing-project-audit.md](00-existing-project-audit.md)
- [01-existing-architecture.md](01-existing-architecture.md)
- [02-current-pipeline.md](02-current-pipeline.md)
- [03-module-dependency-map.md](03-module-dependency-map.md)
- [04-reuse-vs-replacement.md](04-reuse-vs-replacement.md)
- [05-performance-bottlenecks.md](05-performance-bottlenecks.md)
- [06-integration-plan.md](06-integration-plan.md)
- [07-incremental-roadmap.md](07-incremental-roadmap.md)
- [08-ai-framework-evaluation.md](08-ai-framework-evaluation.md)
- [09-iceman-provider-verification.md](09-iceman-provider-verification.md)
- [10-ai-provider-abstraction.md](10-ai-provider-abstraction.md)
- [11-specialist-agent-pipeline.md](11-specialist-agent-pipeline.md)
- [12-research-fact-verification.md](12-research-fact-verification.md)
- [13-category-template-architecture.md](13-category-template-architecture.md)
- [14-implementation-plan-risks.md](14-implementation-plan-risks.md)

## Hard constraints respected
- No generative image/video/diffusion/neural visual pipeline added.
- No paid visual-generation API added.
- No mandatory Docker/cloud GPU added.
- Existing Storyforge workflows and outputs left functional.

---
name: prompt-engineering-studio
description: Design, parameterize, version, evaluate, chain, and export YouTube production prompts in AI Video Studio's Prompt Studio without paid API dependencies.
---

# Prompt Engineering Studio Skill

Use this skill whenever creating, refining, evaluating, chaining, or exporting prompts for AI Video Studio (`prompts/` module, `/api/prompts/*` endpoints, or the **Prompt Studio** UI page).

## 1. Standard Variable Contract

Always parameterize reusable prompts with double-brace variables so a single template adapts across projects:

- `{{niche}}` — Target YouTube niche or vertical
- `{{target_audience}}` — Viewer persona, skill level, and intent
- `{{video_length}}` — Target runtime (e.g. `8-12 minutes` or `45 seconds`)
- `{{tone}}` — Editorial voice (e.g. `analytical, documentary, high-clarity`)
- `{{language}}` — Target spoken/caption language (e.g. `English`)
- `{{platform}}` — Destination surface (e.g. `YouTube Long-Form`, `YouTube Shorts`)

Additional domain variables (`{{topic}}`, `{{verified_sources}}`, `{{hook_constraint}}`, `{{cta_goal}}`) are allowed when documented in `variables_json`.

## 2. Quality & Safety Rules

1. **Evidence Grounding:** Prompts for research, fact-checking, or scripting must instruct the model to cite provided `{{verified_sources}}` and explicitly mark unverified claims rather than inventing statistics or URLs.
2. **Originality:** Never instruct a model to copy another creator's script, title, or visual branding verbatim.
3. **Structured Deliverables:** Specify explicit output sections or JSON schemas, negative constraints, and target word/time budgets.
4. **Human Gate Preservation:** Production chains (`Research → Fact Check → Script → Review → Narration → Scene Plan → Editing → Thumbnail → SEO → Human Approval`) must pause for human review and never auto-publish.

## 3. Multi-Target Export Profiles

When exporting prompts via `/api/prompts/templates/{id}/export` or `prompts/engine.py`:
- `claude`: XML-tagged sections (`<context>`, `<instructions>`, `<constraints>`, `<output_format>`).
- `codex`: Concise developer/task spec with deterministic acceptance checks.
- `antigravity`: Agentic step workflow referencing local workspace tools and `D:\ai-video-studio-data` boundaries.
- `gemini`: System instruction + structured Markdown/JSON response contract.
- `local`: Compact, low-token instruction optimized for smaller local CPU/GGUF models.

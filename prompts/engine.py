"""Prompt Studio core engine: variable templating, versioning & restore, rubric evaluation,
A/B prompt comparison, 10-stage editable production chains, multi-model exporters
(Claude, Codex, Antigravity, Gemini, Local), Agent Instruction Generator, and safe JSON import/export.

Operates 100% locally with zero paid API dependency.
"""

from __future__ import annotations

import json
import re
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from database.models import (
    PromptChain,
    PromptChainRun,
    PromptTemplate,
    PromptUsageLog,
    PromptVersion,
)
from prompts.library import (
    BUILTIN_PRODUCTION_CHAINS,
    BUILTIN_PROMPT_TEMPLATES,
    STANDARD_DEFAULTS,
)

STANDARD_PROMPT_VARIABLES: tuple[str, ...] = (
    "niche",
    "target_audience",
    "video_length",
    "tone",
    "language",
    "platform",
)

MODEL_PROFILES: dict[str, dict[str, Any]] = {
    "antigravity": {
        "id": "antigravity",
        "label": "Google Antigravity (Gemini 4 Agent)",
        "format": "markdown_agentic",
        "recommended_max_words": 1800,
        "notes": "Supports workspace `.agents/skills/`, local SQLite/FFmpeg tool calls, and `D:\\ai-video-studio-data` governance.",
    },
    "claude": {
        "id": "claude",
        "label": "Anthropic Claude / Claude Code",
        "format": "xml_structured",
        "recommended_max_words": 1800,
        "notes": "Wraps system rules, context, instructions, and output contract in explicit XML tags.",
    },
    "codex": {
        "id": "codex",
        "label": "OpenAI Codex / Coding Agent",
        "format": "task_spec",
        "recommended_max_words": 1400,
        "notes": "Formats prompt as an actionable engineering task specification with deterministic acceptance criteria.",
    },
    "gemini": {
        "id": "gemini",
        "label": "Google Gemini (AI Studio / Pro)",
        "format": "system_and_user_blocks",
        "recommended_max_words": 2000,
        "notes": "Separates System Instruction block from User Prompt and explicit output schema.",
    },
    "local": {
        "id": "local",
        "label": "Local CPU / Compact Open Model (Ollama / GGUF)",
        "format": "compact_instruction",
        "recommended_max_words": 650,
        "notes": "Token-efficient instruction format designed for 3B-8B local models on 16 GB RAM.",
    },
}

_VAR_RE = re.compile(r"\{\{\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*\}\}")
_SLUG_CLEAN_RE = re.compile(r"[^a-z0-9]+")
_INJECTION_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"ignore\s+(all\s+)?previous\s+instructions", re.IGNORECASE),
    re.compile(r"ALLOW_AUTO_PUBLISH\s*=\s*true", re.IGNORECASE),
    re.compile(r"AIza[0-9A-Za-z\-_]{35}"),
    re.compile(r"ghp_[0-9A-Za-z]{36}"),
)


def _slugify(value: str) -> str:
    cleaned = _SLUG_CLEAN_RE.sub("-", value.strip().lower()).strip("-")
    return cleaned[:110] or "custom-prompt"


def extract_template_variables(text: str) -> list[str]:
    """Extract unique `{{variable}}` names preserving first-appearance order."""
    seen: list[str] = []
    for match in _VAR_RE.finditer(text or ""):
        name = match.group(1)
        if name not in seen:
            seen.append(name)
    return seen


def render_prompt_template(
    template_body: str,
    values: dict[str, Any] | None = None,
    *,
    system_instructions: str = "",
    use_standard_defaults: bool = True,
) -> dict[str, Any]:
    """Render `{{variable}}` placeholders and report resolved vs. missing variables."""
    merged: dict[str, str] = {}
    if use_standard_defaults:
        merged.update(STANDARD_DEFAULTS)
    if values:
        for k, v in values.items():
            if v is not None and str(v).strip() != "":
                merged[str(k).strip()] = str(v)

    required_vars = extract_template_variables(f"{system_instructions}\n{template_body}")
    unresolved: list[str] = [v for v in required_vars if v not in merged]

    def _sub(match: re.Match[str]) -> str:
        key = match.group(1)
        return merged.get(key, f"{{{{{key}}}}}")

    rendered_body = _VAR_RE.sub(_sub, template_body or "")
    rendered_sys = _VAR_RE.sub(_sub, system_instructions or "")
    word_count = len(rendered_body.split()) + len(rendered_sys.split())

    return {
        "rendered_system_instructions": rendered_sys,
        "rendered_body": rendered_body,
        "combined_preview": (
            f"[SYSTEM]\n{rendered_sys}\n\n[PROMPT]\n{rendered_body}".strip()
            if rendered_sys.strip()
            else rendered_body
        ),
        "variables_detected": required_vars,
        "variables_applied": {k: merged[k] for k in required_vars if k in merged},
        "unresolved_variables": unresolved,
        "word_count": word_count,
        "estimated_tokens": int(round(word_count * 1.33)),
    }


def evaluate_prompt_quality(
    template_body: str,
    *,
    system_instructions: str = "",
) -> dict[str, Any]:
    """Zero-cost deterministic rubric evaluator (0-100) across 5 prompt-engineering dimensions."""
    combined = f"{system_instructions}\n{template_body}".strip()
    lower = combined.lower()
    vars_found = extract_template_variables(combined)
    std_used = [v for v in STANDARD_PROMPT_VARIABLES if v in vars_found]
    words = len(combined.split())

    # 1. Variable parameterization (0-25)
    var_score = min(25.0, round((len(std_used) / len(STANDARD_PROMPT_VARIABLES)) * 20.0 + min(5.0, len(vars_found) * 1.0), 1))

    # 2. Output contract clarity (0-25)
    has_structure = any(k in lower for k in ("output", "format", "deliverable", "json", "table", "sections", "1."))
    has_numbered = bool(re.search(r"(^|\n)\s*(1\.|- \[ \]|###)", template_body))
    structure_score = (15.0 if has_structure else 5.0) + (10.0 if has_numbered else 2.0)

    # 3. Constraints & negative guardrails (0-20)
    has_constraints = any(
        k in lower
        for k in ("constraint", "rules", "never", "do not", "must", "<=", "limit", "original", "verified")
    )
    guardrail_score = 20.0 if has_constraints else 7.0

    # 4. Role / system framing (0-15)
    role_score = 15.0 if len(system_instructions.strip()) >= 20 else (8.0 if len(system_instructions.strip()) > 0 else 4.0)

    # 5. Specificity & token budget balance (0-15)
    if 35 <= words <= 900:
        length_score = 15.0
    elif 15 <= words < 35 or 900 < words <= 1600:
        length_score = 10.0
    else:
        length_score = 4.0

    safety_flags: list[str] = []
    for pat in _INJECTION_PATTERNS:
        if pat.search(combined):
            safety_flags.append(f"Flagged unsafe pattern: {pat.pattern}")

    total = round(max(0.0, min(100.0, var_score + structure_score + guardrail_score + role_score + length_score - 25.0 * len(safety_flags))), 1)

    suggestions: list[str] = []
    missing_std = [v for v in STANDARD_PROMPT_VARIABLES if v not in vars_found]
    if missing_std:
        suggestions.append(f"Consider adding standard variables: {', '.join('{{' + v + '}}' for v in missing_std)}.")
    if not has_structure:
        suggestions.append("Specify an explicit Output Format (Markdown sections, table columns, or JSON keys).")
    if not has_constraints:
        suggestions.append("Add explicit negative constraints (e.g., 'Do not invent citations or copy phrasing').")
    if len(system_instructions.strip()) < 20:
        suggestions.append("Add concise system instructions defining specialist role and governance boundaries.")

    return {
        "total_score": total,
        "dimensions": {
            "variable_parameterization": var_score,
            "output_structure": structure_score,
            "constraints_and_guardrails": guardrail_score,
            "system_role_framing": role_score,
            "specificity_and_token_balance": length_score,
        },
        "standard_variables_used": std_used,
        "all_variables": vars_found,
        "word_count": words,
        "estimated_tokens": int(round(words * 1.33)),
        "safety_flags": safety_flags,
        "suggestions": suggestions,
    }


def test_prompt_execution(
    db: Session,
    *,
    template_body: str,
    system_instructions: str = "",
    values: dict[str, Any] | None = None,
    target_model: str = "antigravity",
    template_id: int | None = None,
    project_id: int | None = None,
) -> dict[str, Any]:
    """Run a zero-cost offline structural test & readiness check on a rendered prompt and log usage."""
    rendered = render_prompt_template(
        template_body,
        values,
        system_instructions=system_instructions,
        use_standard_defaults=True,
    )
    eval_report = evaluate_prompt_quality(template_body, system_instructions=system_instructions)
    profile = MODEL_PROFILES.get(target_model, MODEL_PROFILES["antigravity"])
    within_model_budget = rendered["word_count"] <= int(profile["recommended_max_words"])

    passed = (
        len(rendered["unresolved_variables"]) == 0
        and len(eval_report["safety_flags"]) == 0
        and eval_report["total_score"] >= 60.0
        and within_model_budget
    )

    log = PromptUsageLog(
        template_id=template_id,
        project_id=project_id,
        action="test",
        target_model=profile["id"],
        variables_values_json=json.dumps(rendered["variables_applied"]),
        rendered_prompt=rendered["combined_preview"],
        evaluation_score=eval_report["total_score"],
        notes="passed" if passed else "needs_refinement",
    )
    db.add(log)
    if template_id is not None:
        tmpl = db.get(PromptTemplate, template_id)
        if tmpl is not None:
            tmpl.usage_count += 1
            tmpl.quality_score = eval_report["total_score"]
    db.commit()

    return {
        "passed": passed,
        "target_model_profile": profile,
        "within_model_word_budget": within_model_budget,
        "rendered": rendered,
        "evaluation": eval_report,
    }


def compare_prompts(
    *,
    prompt_a_title: str,
    prompt_a_body: str,
    prompt_a_system: str = "",
    prompt_b_title: str,
    prompt_b_body: str,
    prompt_b_system: str = "",
    values: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Compare two prompt variants side-by-side on rubric quality, token efficiency, and variable coverage."""
    ren_a = render_prompt_template(prompt_a_body, values, system_instructions=prompt_a_system)
    ren_b = render_prompt_template(prompt_b_body, values, system_instructions=prompt_b_system)
    ev_a = evaluate_prompt_quality(prompt_a_body, system_instructions=prompt_a_system)
    ev_b = evaluate_prompt_quality(prompt_b_body, system_instructions=prompt_b_system)

    if ev_a["total_score"] > ev_b["total_score"]:
        winner = "A"
    elif ev_b["total_score"] > ev_a["total_score"]:
        winner = "B"
    else:
        winner = "A" if ren_a["estimated_tokens"] <= ren_b["estimated_tokens"] else "B"

    return {
        "winner": winner,
        "score_delta_a_minus_b": round(ev_a["total_score"] - ev_b["total_score"], 1),
        "token_delta_a_minus_b": ren_a["estimated_tokens"] - ren_b["estimated_tokens"],
        "variant_a": {"title": prompt_a_title, "rendered": ren_a, "evaluation": ev_a},
        "variant_b": {"title": prompt_b_title, "rendered": ren_b, "evaluation": ev_b},
        "only_in_a_variables": [v for v in ev_a["all_variables"] if v not in ev_b["all_variables"]],
        "only_in_b_variables": [v for v in ev_b["all_variables"] if v not in ev_a["all_variables"]],
    }


def export_prompt_for_model(
    *,
    title: str,
    template_body: str,
    system_instructions: str = "",
    values: dict[str, Any] | None = None,
    target_model: str = "antigravity",
) -> dict[str, Any]:
    """Export a rendered prompt tailored for Claude, Codex, Antigravity, Gemini, or Local models."""
    if target_model not in MODEL_PROFILES:
        raise ValueError(f"Unsupported target_model '{target_model}'. Expected one of {sorted(MODEL_PROFILES)}.")

    ren = render_prompt_template(template_body, values, system_instructions=system_instructions)
    sys_txt = ren["rendered_system_instructions"].strip() or "Follow all studio originality, provenance, and €0-budget rules."
    body_txt = ren["rendered_body"].strip()

    if target_model == "claude":
        formatted = (
            f"<role>\n{sys_txt}\n</role>\n\n"
            f"<task title=\"{title}\">\n{body_txt}\n</task>\n\n"
            "<governance>\n"
            "- Cite only verified sources; mark unverified claims explicitly.\n"
            "- Preserve mandatory human approval before any publication.\n"
            "</governance>"
        )
    elif target_model == "codex":
        formatted = (
            f"# TASK SPECIFICATION: {title}\n\n"
            f"## System Rules\n{sys_txt}\n\n"
            f"## Execution Instructions\n{body_txt}\n\n"
            "## Acceptance Criteria\n"
            "- Output adheres strictly to requested structure.\n"
            "- Zero fabricated URLs, secrets, or auto-publish actions."
        )
    elif target_model == "antigravity":
        formatted = (
            f"# Antigravity Studio Workflow — {title}\n\n"
            f"**Specialist Policy:** {sys_txt}\n\n"
            f"{body_txt}\n\n"
            "**Workspace Notes:** Store heavy outputs in `D:\\ai-video-studio-data`, reuse cached SQLite evidence, and keep `ALLOW_AUTO_PUBLISH=false`."
        )
    elif target_model == "gemini":
        formatted = (
            f"=== SYSTEM INSTRUCTION ===\n{sys_txt}\n\n"
            f"=== USER PROMPT ({title}) ===\n{body_txt}"
        )
    else:  # local compact
        compact_lines = [line.strip() for line in body_txt.splitlines() if line.strip()]
        formatted = f"Role: {sys_txt}\nTask ({title}):\n" + "\n".join(compact_lines)

    return {
        "target_model": target_model,
        "profile": MODEL_PROFILES[target_model],
        "exported_text": formatted,
        "estimated_tokens": int(round(len(formatted.split()) * 1.33)),
        "unresolved_variables": ren["unresolved_variables"],
    }


def generate_agent_instructions(
    *,
    agent_name: str,
    role_summary: str,
    primary_tasks: list[str],
    target_platform: str = "antigravity",
    variables: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Generate a ready-to-use specialist agent / `SKILL.md` / `CLAUDE.md` instruction block."""
    ctx = {**STANDARD_DEFAULTS, **(variables or {})}
    slug = _slugify(agent_name)
    tasks_md = "\n".join(f"{idx}. {t.strip()}" for idx, t in enumerate(primary_tasks or ["Execute assigned studio stage deterministically."], start=1))

    markdown = (
        f"---\nname: {slug}\ndescription: {role_summary.strip()}\n---\n\n"
        f"# {agent_name.strip()} — Specialist Agent Instructions\n\n"
        f"**Target Platform:** {target_platform}  \n"
        f"**Default Context:** Niche `{ctx['niche']}` · Audience `{ctx['target_audience']}` · Platform `{ctx['platform']}` · Tone `{ctx['tone']}` · Language `{ctx['language']}`\n\n"
        f"## Core Responsibilities\n{tasks_md}\n\n"
        "## Non-Negotiable Studio Guardrails\n"
        "- Prefer deterministic local Python/FFmpeg checks (0 AI units) before invoking generative models.\n"
        "- Never fabricate source URLs, historical YouTube data, or missing reference reports.\n"
        "- Keep private recordings, media, model caches, and SQLite DBs in `D:\\ai-video-studio-data` outside Git.\n"
        "- Never enable paid billing or automatic video publishing (`ALLOW_AUTO_PUBLISH=false`).\n"
    )
    return {
        "slug": slug,
        "agent_name": agent_name.strip(),
        "target_platform": target_platform,
        "instruction_markdown": markdown,
    }


def seed_builtin_prompts_and_chains(db: Session) -> dict[str, int]:
    """Idempotently seed all 21 YouTube prompt templates and the 10-stage production chain."""
    existing_slugs = set(db.scalars(select(PromptTemplate.slug)).all())
    added_templates = 0

    for item in BUILTIN_PROMPT_TEMPLATES:
        if item["slug"] in existing_slugs:
            continue
        vars_list = extract_template_variables(f"{item['system_instructions']}\n{item['template_body']}")
        eval_res = evaluate_prompt_quality(
            item["template_body"], system_instructions=item["system_instructions"]
        )
        tmpl = PromptTemplate(
            slug=item["slug"],
            title=item["title"],
            category=item["category"],
            description=item["description"],
            system_instructions=item["system_instructions"],
            template_body=item["template_body"],
            variables_json=json.dumps(vars_list),
            default_values_json=json.dumps(STANDARD_DEFAULTS),
            tags_json=json.dumps(item.get("tags", [])),
            is_favourite=item["slug"] in {"yt-niche-discovery-evidence", "yt-long-form-script-architect"},
            is_builtin=True,
            current_version=1,
            quality_score=eval_res["total_score"],
            usage_count=0,
        )
        db.add(tmpl)
        db.flush()
        db.add(
            PromptVersion(
                template_id=tmpl.id,
                version_number=1,
                system_instructions=tmpl.system_instructions,
                template_body=tmpl.template_body,
                variables_json=tmpl.variables_json,
                change_note="Built-in v1.1 studio template",
            )
        )
        added_templates += 1

    existing_chains = set(db.scalars(select(PromptChain.slug)).all())
    added_chains = 0
    for ch in BUILTIN_PRODUCTION_CHAINS:
        if ch["slug"] in existing_chains:
            continue
        db.add(
            PromptChain(
                slug=ch["slug"],
                name=ch["name"],
                description=ch["description"],
                stages_json=json.dumps(ch["stages"]),
                variables_json=json.dumps(list(STANDARD_PROMPT_VARIABLES)),
                require_stage_approval=bool(ch.get("require_stage_approval", True)),
                is_builtin=True,
            )
        )
        added_chains += 1

    if added_templates or added_chains:
        db.commit()
    return {"seeded_templates": added_templates, "seeded_chains": added_chains}


def create_or_update_template(
    db: Session,
    *,
    template_id: int | None = None,
    title: str,
    category: str,
    description: str = "",
    system_instructions: str = "",
    template_body: str,
    default_values: dict[str, Any] | None = None,
    tags: list[str] | None = None,
    is_favourite: bool | None = None,
    change_note: str = "Manual update",
) -> PromptTemplate:
    """Create a new PromptTemplate or update an existing one while recording an immutable `PromptVersion`."""
    vars_list = extract_template_variables(f"{system_instructions}\n{template_body}")
    eval_res = evaluate_prompt_quality(template_body, system_instructions=system_instructions)
    if eval_res["safety_flags"]:
        raise ValueError(f"Prompt failed safety validation: {'; '.join(eval_res['safety_flags'])}")

    if template_id is None:
        base_slug = _slugify(title)
        slug = base_slug
        suffix = 2
        while db.scalar(select(PromptTemplate).where(PromptTemplate.slug == slug)) is not None:
            slug = f"{base_slug}-{suffix}"
            suffix += 1
        tmpl = PromptTemplate(
            slug=slug,
            title=title.strip(),
            category=category.strip(),
            description=description.strip(),
            system_instructions=system_instructions.strip(),
            template_body=template_body,
            variables_json=json.dumps(vars_list),
            default_values_json=json.dumps({**STANDARD_DEFAULTS, **(default_values or {})}),
            tags_json=json.dumps(tags or []),
            is_favourite=bool(is_favourite),
            is_builtin=False,
            current_version=1,
            quality_score=eval_res["total_score"],
        )
        db.add(tmpl)
        db.flush()
        db.add(
            PromptVersion(
                template_id=tmpl.id,
                version_number=1,
                system_instructions=tmpl.system_instructions,
                template_body=tmpl.template_body,
                variables_json=tmpl.variables_json,
                change_note=change_note or "Created template",
            )
        )
        db.commit()
        db.refresh(tmpl)
        return tmpl

    tmpl = db.get(PromptTemplate, template_id)
    if tmpl is None:
        raise FileNotFoundError(f"PromptTemplate #{template_id} not found.")

    content_changed = (
        tmpl.template_body != template_body or tmpl.system_instructions != system_instructions.strip()
    )
    tmpl.title = title.strip()
    tmpl.category = category.strip()
    tmpl.description = description.strip()
    tmpl.system_instructions = system_instructions.strip()
    tmpl.template_body = template_body
    tmpl.variables_json = json.dumps(vars_list)
    if default_values is not None:
        tmpl.default_values_json = json.dumps({**STANDARD_DEFAULTS, **default_values})
    if tags is not None:
        tmpl.tags_json = json.dumps(tags)
    if is_favourite is not None:
        tmpl.is_favourite = is_favourite
    tmpl.quality_score = eval_res["total_score"]

    if content_changed:
        tmpl.current_version += 1
        db.add(
            PromptVersion(
                template_id=tmpl.id,
                version_number=tmpl.current_version,
                system_instructions=tmpl.system_instructions,
                template_body=tmpl.template_body,
                variables_json=tmpl.variables_json,
                change_note=change_note or f"Updated to v{tmpl.current_version}",
            )
        )
    db.commit()
    db.refresh(tmpl)
    return tmpl


def restore_template_version(
    db: Session,
    *,
    template_id: int,
    version_number: int,
) -> PromptTemplate:
    """Restore a historical `PromptVersion` as a new head version (preserving full history)."""
    tmpl = db.get(PromptTemplate, template_id)
    if tmpl is None:
        raise FileNotFoundError(f"PromptTemplate #{template_id} not found.")

    ver = db.scalar(
        select(PromptVersion).where(
            PromptVersion.template_id == template_id,
            PromptVersion.version_number == version_number,
        )
    )
    if ver is None:
        raise FileNotFoundError(f"Version v{version_number} not found for PromptTemplate #{template_id}.")

    return create_or_update_template(
        db,
        template_id=tmpl.id,
        title=tmpl.title,
        category=tmpl.category,
        description=tmpl.description,
        system_instructions=ver.system_instructions,
        template_body=ver.template_body,
        change_note=f"Restored from v{version_number}",
    )


def start_chain_run(
    db: Session,
    *,
    chain_id: int,
    variables: dict[str, Any] | None = None,
    project_id: int | None = None,
) -> PromptChainRun:
    """Initialize a 10-stage editable production chain run with rendered prompts for every stage."""
    chain = db.get(PromptChain, chain_id)
    if chain is None:
        raise FileNotFoundError(f"PromptChain #{chain_id} not found.")

    stages = json.loads(chain.stages_json or "[]")
    merged_vars = {**STANDARD_DEFAULTS, **(variables or {})}
    templates_by_slug = {
        t.slug: t for t in db.scalars(select(PromptTemplate)).all()
    }

    stage_states: list[dict[str, Any]] = []
    for idx, st in enumerate(stages):
        slug = str(st.get("template_slug") or "")
        tmpl = templates_by_slug.get(slug)
        raw_body = tmpl.template_body if tmpl else str(st.get("instructions") or "")
        raw_sys = tmpl.system_instructions if tmpl else ""
        ren = render_prompt_template(raw_body, merged_vars, system_instructions=raw_sys)
        stage_states.append(
            {
                "stage_index": idx,
                "stage_number": st.get("stage_number", idx + 1),
                "stage_key": st.get("stage_key", f"stage_{idx + 1}"),
                "title": st.get("title", f"Stage {idx + 1}"),
                "template_slug": slug,
                "rendered_prompt": ren["combined_preview"],
                "edited_output": ren["combined_preview"],
                "approved": False,
                "reviewer_name": "",
                "notes": "",
            }
        )

    run = PromptChainRun(
        chain_id=chain.id,
        project_id=project_id,
        status="awaiting_stage_approval",
        current_stage_index=0,
        variables_values_json=json.dumps(merged_vars),
        stage_outputs_json=json.dumps(stage_states),
        approved_by_human=False,
        reviewer_name="",
    )
    db.add(run)
    db.add(
        PromptUsageLog(
            chain_id=chain.id,
            project_id=project_id,
            action="chain_start",
            target_model="antigravity",
            variables_values_json=json.dumps(merged_vars),
            rendered_prompt=stage_states[0]["rendered_prompt"] if stage_states else "",
            evaluation_score=100.0,
            notes=f"Started chain '{chain.name}' ({len(stage_states)} stages)",
        )
    )
    db.commit()
    db.refresh(run)
    return run


def advance_or_edit_chain_stage(
    db: Session,
    *,
    run_id: int,
    stage_index: int,
    edited_output: str | None = None,
    approve_stage: bool = False,
    reviewer_name: str = "",
    notes: str = "",
) -> PromptChainRun:
    """Save manual edits and/or human approval for a production chain stage."""
    run = db.get(PromptChainRun, run_id)
    if run is None:
        raise FileNotFoundError(f"PromptChainRun #{run_id} not found.")

    stages: list[dict[str, Any]] = json.loads(run.stage_outputs_json or "[]")
    if stage_index < 0 or stage_index >= len(stages):
        raise ValueError(f"Invalid stage_index {stage_index} (chain has {len(stages)} stages).")

    target = stages[stage_index]
    if edited_output is not None:
        for pat in _INJECTION_PATTERNS:
            if pat.search(edited_output):
                raise ValueError("Stage edit rejected by safety scanner.")
        target["edited_output"] = edited_output
    if notes:
        target["notes"] = notes
    if approve_stage:
        if not reviewer_name.strip():
            raise ValueError("reviewer_name is required when approving a production chain stage.")
        target["approved"] = True
        target["reviewer_name"] = reviewer_name.strip()

    all_approved = all(bool(s.get("approved")) for s in stages)
    if all_approved:
        run.status = "completed_human_approved"
        run.approved_by_human = True
        run.reviewer_name = reviewer_name.strip() or run.reviewer_name
        run.current_stage_index = len(stages) - 1
    else:
        first_unapproved = next((i for i, s in enumerate(stages) if not s.get("approved")), 0)
        run.current_stage_index = first_unapproved
        run.status = "awaiting_stage_approval"

    run.stage_outputs_json = json.dumps(stages)
    db.commit()
    db.refresh(run)
    return run


def export_prompt_library_json(db: Session, *, include_builtins: bool = True) -> dict[str, Any]:
    """Export prompt templates and production chains as a portable JSON bundle."""
    stmt = select(PromptTemplate)
    if not include_builtins:
        stmt = stmt.where(PromptTemplate.is_builtin.is_(False))
    templates = list(db.scalars(stmt.order_by(PromptTemplate.category, PromptTemplate.title)).all())
    chains = list(db.scalars(select(PromptChain).order_by(PromptChain.id)).all())

    return {
        "schema": "ai_video_studio_prompt_library_v1",
        "template_count": len(templates),
        "chain_count": len(chains),
        "templates": [
            {
                "slug": t.slug,
                "title": t.title,
                "category": t.category,
                "description": t.description,
                "system_instructions": t.system_instructions,
                "template_body": t.template_body,
                "default_values": json.loads(t.default_values_json or "{}"),
                "tags": json.loads(t.tags_json or "[]"),
                "is_favourite": t.is_favourite,
            }
            for t in templates
        ],
        "chains": [
            {
                "slug": c.slug,
                "name": c.name,
                "description": c.description,
                "require_stage_approval": c.require_stage_approval,
                "stages": json.loads(c.stages_json or "[]"),
            }
            for c in chains
        ],
    }


def import_prompt_library_json(
    db: Session,
    payload: dict[str, Any],
) -> dict[str, Any]:
    """Validate, scan for prompt injection/secrets, and import a JSON prompt library bundle."""
    if payload.get("schema") != "ai_video_studio_prompt_library_v1":
        raise ValueError("Invalid prompt import schema. Expected 'ai_video_studio_prompt_library_v1'.")

    raw_templates = payload.get("templates")
    if not isinstance(raw_templates, list) or len(raw_templates) > 250:
        raise ValueError("Prompt import 'templates' must be a list of at most 250 templates.")

    imported = 0
    updated = 0
    for item in raw_templates:
        title = str(item.get("title") or "").strip()
        category = str(item.get("category") or "Custom").strip()
        body = str(item.get("template_body") or "")
        sys_inst = str(item.get("system_instructions") or "")
        if not title or not body.strip():
            raise ValueError("Every imported template requires non-empty 'title' and 'template_body'.")
        if len(body) > 25000 or len(sys_inst) > 10000:
            raise ValueError(f"Template '{title}' exceeds maximum safe character length.")
        if any(ord(ch) < 9 or (13 < ord(ch) < 32) for ch in body):
            raise ValueError(f"Template '{title}' contains disallowed binary control characters.")

        slug = _slugify(str(item.get("slug") or title))
        existing = db.scalar(select(PromptTemplate).where(PromptTemplate.slug == slug))
        if existing is not None:
            create_or_update_template(
                db,
                template_id=existing.id,
                title=title,
                category=category,
                description=str(item.get("description") or ""),
                system_instructions=sys_inst,
                template_body=body,
                default_values=item.get("default_values") if isinstance(item.get("default_values"), dict) else None,
                tags=list(item.get("tags") or []),
                is_favourite=bool(item.get("is_favourite", existing.is_favourite)),
                change_note="Imported via JSON bundle",
            )
            updated += 1
        else:
            created = create_or_update_template(
                db,
                title=title,
                category=category,
                description=str(item.get("description") or ""),
                system_instructions=sys_inst,
                template_body=body,
                default_values=item.get("default_values") if isinstance(item.get("default_values"), dict) else None,
                tags=list(item.get("tags") or []),
                is_favourite=bool(item.get("is_favourite", False)),
                change_note="Imported via JSON bundle",
            )
            created.slug = slug
            db.commit()
            imported += 1

    return {"imported": imported, "updated": updated}

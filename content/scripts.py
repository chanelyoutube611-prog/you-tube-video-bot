"""Script Studio: original concepts, structured storytelling, scene beats, B-roll cues, and scoring."""

from __future__ import annotations

import re
from typing import Any

STORY_STRUCTURES: dict[str, list[tuple[str, str]]] = {
    "problem_solution": [
        ("Hook & Core Tension", "Open on a concrete, surprising problem or Stakes question in <=8 seconds."),
        ("Context & Why It Matters", "Establish background facts backed by verified sources."),
        ("Root Cause Breakdown", "Explain the underlying mechanism step by step with visual diagrams/B-roll."),
        ("Resolution & Practical Takeaway", "Deliver the clear resolution and actionable insight."),
        ("Payoff & Call to Action", "Close the opening loop concisely and invite viewer reflection."),
    ],
    "mystery_reveal": [
        ("Anomaly Hook", "Present the unexplained observation or counter-intuitive outcome immediately."),
        ("Competing Hypotheses", "Walk through what observers initially assumed and why it fell short."),
        ("Key Evidence Turn", "Reveal the decisive technical or historical evidence."),
        ("Full Picture & Close", "Connect the reveal back to the opening hook."),
    ],
    "case_study": [
        ("Outcome Hook", "Start at the critical moment of the case study."),
        ("System & Constraints", "Show the baseline setup and operating constraints."),
        ("Turning Point", "Analyze the pivotal decision or failure mode."),
        ("Lessons Learned", "Extract transferable lessons for the audience."),
    ],
    "listicle": [
        ("Promise Hook", "State the exact value and why the final point changes perspective."),
        ("Point 1 — Foundation", "Deliver a fast, high-clarity win."),
        ("Point 2 — Deeper Mechanism", "Raise stakes with a non-obvious insight."),
        ("Point 3 — Core Payoff", "Deliver the strongest evidence-backed takeaway."),
    ],
    "chronological": [
        ("Flash-Forward Hook", "Preview the decisive climax before rewinding to day one."),
        ("Phase 1 — Origins", "Set the initial timeline milestone."),
        ("Phase 2 — Escalation", "Track the compounding events."),
        ("Phase 3 — Aftermath", "Summarize the lasting outcome."),
    ],
}


def score_script_quality(
    hook_text: str,
    scenes: list[dict[str, Any]],
    cta_text: str,
    script_format: str = "long_form",
) -> dict[str, Any]:
    """Deterministic Script Doctor rubric (0 AI units): evaluates hook, pacing, B-roll cues, and length."""
    hook_words = len(re.findall(r"\S+", hook_text))
    total_narration = " ".join(
        filter(
            None,
            [hook_text] + [str(s.get("narration", "")) for s in scenes] + [cta_text],
        )
    )
    word_count = len(re.findall(r"\S+", total_narration))
    est_duration_sec = round((word_count / 145.0) * 60.0, 1)

    score = 55.0
    feedback: list[str] = []

    if 6 <= hook_words <= 40:
        score += 15.0
    else:
        feedback.append("Keep opening hook between 6 and 40 words for immediate retention.")

    if any(ch in hook_text for ch in ("?", "!")) or re.search(
        r"\b(why|how|what|secret|mistake|hidden|never|actually|truth|\d+)\b",
        hook_text.lower(),
    ):
        score += 10.0
    else:
        feedback.append("Add a concrete curiosity gap, number, or 'why/how' question to the hook.")

    if len(scenes) >= (2 if script_format == "shorts" else 3):
        score += 10.0
    else:
        feedback.append("Add more distinct scene beats to maintain visual pacing.")

    broll_filled = sum(1 for s in scenes if str(s.get("broll_instruction", "")).strip())
    if scenes and broll_filled == len(scenes):
        score += 10.0
    else:
        feedback.append("Specify B-roll or visual instructions for every scene.")

    if script_format == "shorts" and est_duration_sec > 60.0:
        score -= 12.0
        feedback.append(f"Estimated duration ({est_duration_sec}s) exceeds 60s Shorts ceiling.")

    return {
        "word_count": word_count,
        "estimated_duration_sec": max(3.0, est_duration_sec),
        "quality_score": round(max(0.0, min(100.0, score)), 1),
        "feedback": feedback,
    }


def generate_structured_script(
    *,
    title: str,
    topic_summary: str = "",
    script_format: str = "long_form",
    story_structure: str = "problem_solution",
    source_Lock_titles: list[str] | None = None,
) -> dict[str, Any]:
    """Build an original, editable scene-by-scene script draft using deterministic story templates."""
    beats = STORY_STRUCTURES.get(story_structure, STORY_STRUCTURES["problem_solution"])
    if script_format == "shorts":
        beats = beats[:3]

    clean_title = title.strip()
    context_line = topic_summary.strip() or f"An evidence-based breakdown of {clean_title}."
    cite_hint = (
        f" Anchored by recorded research ({', '.join(source_Lock_titles[:2])})."
        if source_Lock_titles
        else ""
    )

    hook_text = f"Why does {clean_title} work differently than most people assume? Let's look at the real evidence."
    cta_text = (
        "Follow for more evidence-based breakdowns."
        if script_format == "shorts"
        else "If you value transparent, research-backed analysis, subscribe and share which topic we should test next."
    )

    scenes: list[dict[str, Any]] = []
    per_scene_dur = 8.0 if script_format == "shorts" else 14.0

    for idx, (beat_title, beat_guide) in enumerate(beats, start=1):
        if idx == 1:
            narration = f"{hook_text} {context_line}"
        elif idx == len(beats):
            narration = f"Bringing it together on {clean_title}:{cite_hint} {cta_text}"
        else:
            narration = f"In stage {idx}, examining {beat_title.lower()} for {clean_title}.{cite_hint}"

        scenes.append(
            {
                "scene_number": idx,
                "beat_title": beat_title,
                "duration_sec": per_scene_dur,
                "narration": narration.strip(),
                "overlay_text": f"{idx}. {beat_title[:36]}",
                "broll_instruction": f"Clean diagram or rights-cleared B-roll illustrating {beat_title.lower()} ({beat_guide})",
                "transition": "fade" if idx > 1 else "none",
            }
        )

    body_lines = [f"# {clean_title}", "", f"**Concept:** {context_line}", "", f"## Opening Hook", hook_text, ""]
    for sc in scenes:
        body_lines.extend(
            [
                f"### Scene {sc['scene_number']}: {sc['beat_title']} ({sc['duration_sec']}s)",
                f"- **Narration:** {sc['narration']}",
                f"- **On-Screen Text:** {sc['overlay_text']}",
                f"- **Visual / B-Roll:** {sc['broll_instruction']}",
                "",
            ]
        )
    body_lines.extend(["## Call to Action", cta_text])

    metrics = score_script_quality(hook_text, scenes, cta_text, script_format=script_format)
    return {
        "title": clean_title,
        "concept": context_line,
        "script_format": script_format,
        "story_structure": story_structure,
        "hook_text": hook_text,
        "body_markdown": "\n".join(body_lines),
        "cta_text": cta_text,
        "scenes": scenes,
        **metrics,
    }

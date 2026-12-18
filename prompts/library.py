"""Comprehensive 21-category YouTube Prompt Library and 10-stage editable production chain definitions."""

from __future__ import annotations

from typing import Any

STANDARD_DEFAULTS: dict[str, str] = {
    "niche": "Applied Engineering & Systems Explained",
    "target_audience": "Curious technical viewers and makers (ages 20-45)",
    "video_length": "10 minutes",
    "tone": "analytical, documentary, high-clarity",
    "language": "English",
    "platform": "YouTube Long-Form",
}

BUILTIN_PROMPT_CATEGORIES: list[str] = [
    "Niche Discovery",
    "Competitor Research",
    "Topic Research",
    "Fact Checking",
    "Long-Form Scripts",
    "Shorts Scripts",
    "Storytelling",
    "Hooks",
    "Retention Optimization",
    "Narration",
    "Subtitles",
    "B-Roll Planning",
    "Editing Instructions",
    "Thumbnail Design",
    "SEO",
    "Titles",
    "Descriptions",
    "Analytics",
    "Content Repurposing",
    "Publishing Checklists",
    "Agent Development",
]

BUILTIN_PROMPT_TEMPLATES: list[dict[str, Any]] = [
    {
        "slug": "yt-niche-discovery-evidence",
        "title": "Evidence-Based Niche Discovery Matrix",
        "category": "Niche Discovery",
        "description": "Evaluate candidate YouTube sub-niches using outlier demand signals, production feasibility, and saturation gaps.",
        "tags": ["discovery", "opportunity-radar", "strategy"],
        "system_instructions": "Act as an evidence-driven YouTube strategist. Never promise monetization or invent view counts.",
        "template_body": (
            "Evaluate 5 focused sub-niche angles within {{niche}} tailored for {{target_audience}} on {{platform}} in {{language}}.\n"
            "Target format length: {{video_length}} | Editorial tone: {{tone}}.\n\n"
            "Constraints:\n"
            "- Do NOT invent view statistics or guarantee earnings.\n"
            "- Distinguish observable audience pain points from unverified assumptions.\n\n"
            "Output Format (Markdown Table + Action Plan):\n"
            "1. Sub-Niche Angle\n"
            "2. Viewer Problem / Curiosity Trigger\n"
            "3. Required Primary Evidence Sources\n"
            "4. Local Zero-Budget Production Feasibility (1-10)\n"
            "5. Recommended Validation Experiment"
        ),
    },
    {
        "slug": "yt-competitor-gap-audit",
        "title": "Competitor Content-Gap & Outlier Deconstruction",
        "category": "Competitor Research",
        "description": "Identify unanswered audience questions and structural pacing weaknesses across competing videos without copying.",
        "tags": ["competitors", "content-gap", "research"],
        "system_instructions": "Extract transferable structural patterns and unanswered questions only. Never copy titles, scripts, or branding.",
        "template_body": (
            "Analyze observed competitor topics in {{niche}} for {{target_audience}} on {{platform}} ({{language}}).\n"
            "Planned runtime: {{video_length}} | Tone: {{tone}}.\n\n"
            "Identify:\n"
            "1. Three recurring explanations competitors oversimplify or leave unverified.\n"
            "2. Audience questions unanswered in existing coverage.\n"
            "3. Structural differentiation angles for an original {{video_length}} production.\n"
            "4. Explicit originality guardrails so zero phrasing or visual trade dress is copied."
        ),
    },
    {
        "slug": "yt-topic-research-dossier",
        "title": "Primary-Source Topic Research Dossier",
        "category": "Topic Research",
        "description": "Compile a citation-ready research brief separating verified facts from open hypotheses.",
        "tags": ["research", "sources", "dossier"],
        "system_instructions": "Cite only verifiable primary documents or explicitly mark items '[NEEDS_PRIMARY_SOURCE]'.",
        "template_body": (
            "Build a structured research dossier for a {{video_length}} {{platform}} video in {{niche}}.\n"
            "Audience: {{target_audience}} | Language: {{language}} | Tone: {{tone}}.\n\n"
            "Deliverables:\n"
            "1. Core Thesis Statement (1-2 sentences).\n"
            "2. Key Technical/Historical Mechanisms to Explain.\n"
            "3. Primary Source Checklist (papers, standards, official data) required before scripting.\n"
            "4. High-Risk Claims requiring `[NEEDS_PRIMARY_SOURCE]` verification."
        ),
    },
    {
        "slug": "yt-fact-check-audit",
        "title": "Claim-to-Source Fact-Checking Audit",
        "category": "Fact Checking",
        "description": "Audit every factual assertion in a draft against recorded primary citations.",
        "tags": ["fact-check", "provenance", "qa"],
        "system_instructions": "Be strict: any claim lacking a verified primary source must be flagged 'UNSUPPORTED' or 'NEEDS_CITATION'.",
        "template_body": (
            "Audit factual claims for our {{niche}} episode on {{platform}} ({{language}}, {{video_length}}, {{tone}}) for {{target_audience}}.\n\n"
            "Rules:\n"
            "- Never fabricate URLs or study authors.\n"
            "- Flag numerical claims, superlatives, dates, and causal assertions.\n\n"
            "Output JSON array with keys: `claim_text`, `risk_level` (`high|standard`), `verdict` (`supported|needs_source|reword`), and `safe_revision`."
        ),
    },
    {
        "slug": "yt-long-form-script-architect",
        "title": "High-Retention Long-Form Documentary Script",
        "category": "Long-Form Scripts",
        "description": "Write an original scene-by-scene 16:9 script with visual proof cues, chapters, and grounded citations.",
        "tags": ["script", "long-form", "16:9"],
        "system_instructions": "Write original spoken narration paired with concrete visual B-roll directions. Cite only verified sources.",
        "template_body": (
            "Write an original {{video_length}} script for {{platform}} in {{niche}} ({{language}}).\n"
            "Target Audience: {{target_audience}} | Tone: {{tone}}.\n\n"
            "Structure:\n"
            "1. Cold Open Hook (0:00-0:35): Immediate visual contrast + open curiosity question.\n"
            "2. Context & Stakes: Why conventional explanations fall short.\n"
            "3. Three Escalating Evidence Chapters with mid-video pattern interrupts.\n"
            "4. Synthesis & Payoff answering the opening loop.\n"
            "5. Organic Next-Step CTA.\n\n"
            "Format every beat with `[SCENE # | DURATION | VISUAL / B-ROLL | SPOKEN NARRATION | SOURCE CITATION]`."
        ),
    },
    {
        "slug": "yt-shorts-script-kinetic",
        "title": "60-Second Standalone YouTube Shorts Script",
        "category": "Shorts Scripts",
        "description": "Craft a self-contained vertical 9:16 script with a 2-second visual hook and loopable payoff.",
        "tags": ["shorts", "script", "9:16"],
        "system_instructions": "Optimize for immediate spoken clarity at 145-160 WPM with zero filler intros.",
        "template_body": (
            "Draft an original {{video_length}} script for {{platform}} in {{niche}} ({{language}}).\n"
            "Audience: {{target_audience}} | Tone: {{tone}}.\n\n"
            "Constraints:\n"
            "- First sentence (0-2.5s) must state the surprising tension or visual proof immediately.\n"
            "- Change visual cue every 2.5-4 seconds.\n"
            "- Keep sentences under 14 words for clean 9:16 safe-margin captions.\n\n"
            "Output Table: `Timestamp | 9:16 Visual Action | Spoken Line | On-Screen Caption (<=5 words)`."
        ),
    },
    {
        "slug": "yt-storytelling-tension-arc",
        "title": "Documentary Curiosity & Tension Arc Planner",
        "category": "Storytelling",
        "description": "Map open loops, stakes escalation, and payoff timing before writing prose.",
        "tags": ["storytelling", "narrative", "arc"],
        "system_instructions": "Design authentic intellectual suspense without clickbait exaggeration.",
        "template_body": (
            "Design a narrative tension blueprint for a {{video_length}} {{platform}} story in {{niche}} ({{language}}, {{tone}}) for {{target_audience}}.\n\n"
            "Provide:\n"
            "1. Primary Open Loop (posed in first 20 seconds, resolved in final 20%).\n"
            "2. Two Secondary Micro-Loops bridging Acts 1->2 and Acts 2->3.\n"
            "3. Moment of Maximum Contrast / Surprising Reveal.\n"
            "4. Emotional/Intellectual Takeaway."
        ),
    },
    {
        "slug": "yt-hook-variants-lab",
        "title": "Opening 30-Second Hook Variants Generator",
        "category": "Hooks",
        "description": "Generate 5 distinct opening hook frameworks aligned with thumbnail and title promise.",
        "tags": ["hooks", "intro", "ctr-retention"],
        "system_instructions": "Deliver immediate value in frame 1; ban 'Hey guys, welcome back to my channel'.",
        "template_body": (
            "Create 5 original opening hooks (first 15-30 seconds) for a {{video_length}} {{platform}} video in {{niche}} ({{language}}, {{tone}}) targeting {{target_audience}}.\n\n"
            "Include one variant each for:\n"
            "A. Counter-Intuitive Proof Hook\n"
            "B. Concrete Failure / Mystery Case Study Hook\n"
            "C. Visual Comparison / Split-Screen Hook\n"
            "D. High-Stakes Question Hook\n"
            "E. Direct Data Anomaly Hook\n\n"
            "For each variant, specify: `First Frame Visual`, `Opening 2 Sentences`, and `Thumbnail Alignment Check`."
        ),
    },
    {
        "slug": "yt-retention-dropoff-doctor",
        "title": "Retention Drop-Off & Pacing Doctor",
        "category": "Retention Optimization",
        "description": "Diagnose dead air, repetitive exposition, and tangent risks in a draft script.",
        "tags": ["retention", "pacing", "script-doctor"],
        "system_instructions": "Identify concrete viewer drop-off triggers and rewrite slow passages tightly.",
        "template_body": (
            "Review a {{video_length}} {{platform}} script in {{niche}} ({{language}}, {{tone}}) for {{target_audience}}.\n\n"
            "Audit Checklist:\n"
            "1. Intro Delay: Does the core tension start within 5 seconds?\n"
            "2. Exposition Bloat: Flag paragraphs >45 words without a new visual beat.\n"
            "3. Mid-Video Sag (35%-65%): Insert a concrete reset, diagram, or mini-experiment.\n"
            "4. Outro Bleed: Replace 'Wrapping up...' signposting with an immediate final insight."
        ),
    },
    {
        "slug": "yt-narration-vocal-prep",
        "title": "Narration Delivery & Pronunciation Markup",
        "category": "Narration",
        "description": "Prepare TTS- and human-friendly spoken copy with breath pauses, emphasis, and phonetic substitutions.",
        "tags": ["narration", "voiceover", "tts", "sapi"],
        "system_instructions": "Convert written prose into natural spoken cadence without tongue-twisters or ambiguous acronyms.",
        "template_body": (
            "Prepare spoken narration script for {{platform}} ({{video_length}}, {{language}}, {{tone}}) in {{niche}} for {{target_audience}}.\n\n"
            "Tasks:\n"
            "1. Rewrite dense clauses into crisp spoken sentences (12-18 words avg).\n"
            "2. Mark `[PAUSE 0.4s]` at major transitions and `*emphasis*` on key contrast words.\n"
            "3. Extract a JSON pronunciation dictionary (`term` -> `phonetic_replacement`) for technical terms and acronyms."
        ),
    },
    {
        "slug": "yt-subtitles-safe-captions",
        "title": "Readable Subtitle & Safe-Margin Caption Chunker",
        "category": "Subtitles",
        "description": "Segment spoken lines into mobile-safe SRT/VTT caption blocks respecting reading-speed limits.",
        "tags": ["subtitles", "srt", "captions", "accessibility"],
        "system_instructions": "Keep cues <= 42 chars/line (16:9) or <= 22 chars/line (9:16 Shorts) and <= 22 chars/sec.",
        "template_body": (
            "Format spoken transcript cues for {{platform}} ({{video_length}}, {{language}}, {{tone}}) in {{niche}} for {{target_audience}}.\n\n"
            "Rules:\n"
            "- Maximum 2 lines per cue; break at natural grammatical phrases.\n"
            "- Never overlap timestamps; maintain >= 1.0s minimum display duration where possible.\n"
            "- Highlight 1 key term per cue in UPPERCASE for vertical Shorts readability."
        ),
    },
    {
        "slug": "yt-broll-visual-shotlist",
        "title": "Rights-Cleared B-Roll & Procedural Visual Planner",
        "category": "B-Roll Planning",
        "description": "Plan original diagrams, screen captures, procedural plates, and CC-licensed visuals per scene.",
        "tags": ["b-roll", "visuals", "licensing"],
        "system_instructions": "Never recommend ripping copyrighted YouTube videos. Specify rights-cleared or self-generated visuals only.",
        "template_body": (
            "Create a rights-cleared visual shot list for a {{video_length}} {{platform}} episode in {{niche}} ({{language}}, {{tone}}) for {{target_audience}}.\n\n"
            "For every scene, specify:\n"
            "1. Visual Concept & Framing\n"
            "2. Asset Source Category (`creator_capture`, `procedural_diagram`, `public_domain`, `cc_by_attributed`)\n"
            "3. Required On-Screen Callout / Lower-Third (`<= 6 words`)\n"
            "4. License & Attribution Check"
        ),
    },
    {
        "slug": "yt-ffmpeg-editing-blueprint",
        "title": "Deterministic Timeline & FFmpeg Editing Instructions",
        "category": "Editing Instructions",
        "description": "Generate structured JSON Edit Plan (EDL) instructions compatible with AI Video Studio's renderer.",
        "tags": ["editing", "edl", "ffmpeg", "timeline"],
        "system_instructions": "Output deterministic timeline parameters compatible with `edit-plan.schema.json`.",
        "template_body": (
            "Generate a structured editing plan for a {{video_length}} {{platform}} render in {{niche}} ({{language}}, {{tone}}) for {{target_audience}}.\n\n"
            "Include:\n"
            "- Aspect ratio (`16:9` 1280x720/1920x1080 or `9:16` 1080x1920) & target FPS (`24` or `30`).\n"
            "- Scene durations, lower-third overlays, transition style, and BGM ducking (`0.12-0.16` gain).\n"
            "- Post-render QA gates: `ffprobe` stream check, A/V sync delta `<= 0.35s`, and full-frame decode."
        ),
    },
    {
        "slug": "yt-thumbnail-high-contrast",
        "title": "High-Contrast Thumbnail Concept & Copy Matrix",
        "category": "Thumbnail Design",
        "description": "Design 3 distinct 1280x720 thumbnail compositions optimized for mobile glanceability.",
        "tags": ["thumbnail", "ctr", "design", "1280x720"],
        "system_instructions": "Limit overlay text to 2-5 punchy words that complement (never repeat) the video title.",
        "template_body": (
            "Design 3 original 1280x720 thumbnail concepts for a {{video_length}} {{platform}} video in {{niche}} ({{language}}, {{tone}}) targeting {{target_audience}}.\n\n"
            "For each concept, provide:\n"
            "1. Template Choice (`high_contrast_split`, `bold_headline`, `cinematic_badge`, `minimal_focus`)\n"
            "2. Headline Overlay (`<= 4 words`, uppercase, mobile-legible at 160px width)\n"
            "3. Primary Visual Subject & Background Contrast\n"
            "4. Accent Hex Color & Curiosity Synergy with Title"
        ),
    },
    {
        "slug": "yt-seo-topic-cluster",
        "title": "YouTube Search & Suggested Discovery SEO Strategy",
        "category": "SEO",
        "description": "Align viewer search intent, semantic entities, chapters, and browse curiosity without keyword stuffing.",
        "tags": ["seo", "discoverability", "metadata"],
        "system_instructions": "Prioritize human click intent and watch-time satisfaction over robotic keyword lists.",
        "template_body": (
            "Develop a YouTube SEO & discovery plan for a {{video_length}} {{platform}} video in {{niche}} ({{language}}, {{tone}}) for {{target_audience}}.\n\n"
            "Deliver:\n"
            "1. Primary Search Intent Phrase + 4 Semantic Supporting Entities.\n"
            "2. Suggested-Video Adjacency Angle (what viewers watch right before this video).\n"
            "3. Chapter Timestamp Outline (`00:00` first chapter mandatory).\n"
            "4. Tag Set (`<= 450` total characters, zero misleading tags)."
        ),
    },
    {
        "slug": "yt-titles-curiosity-variants",
        "title": " Honest High-CTR YouTube Title Generator",
        "category": "Titles",
        "description": "Generate 10 accurate titles under 70 characters balancing clarity and curiosity.",
        "tags": ["titles", "packaging", "ctr"],
        "system_instructions": "Keep titles <= 70 characters so mobile UI never truncates the payoff word; zero deceptive clickbait.",
        "template_body": (
            "Write 10 original title candidates for a {{video_length}} {{platform}} video in {{niche}} ({{language}}, {{tone}}) aimed at {{target_audience}}.\n\n"
            "Group into:\n"
            "- 3 Mechanism / 'How It Actually Works' Titles\n"
            "- 3 Why / Anomaly Investigation Titles\n"
            "- 2 Data Comparison / Benchmark Titles\n"
            "- 2 Direct Practical Benefit Titles\n\n"
            "Show exact character count `(XX chars)` next to every title."
        ),
    },
    {
        "slug": "yt-description-chapters-credits",
        "title": "Structured YouTube Description, Chapters & Attribution Builder",
        "category": "Descriptions",
        "description": "Compile above-the-fold summary, chapter timestamps, source citations, and asset license credits.",
        "tags": ["description", "chapters", "citations"],
        "system_instructions": "Keep total length <= 4500 chars; place strongest 2-sentence hook summary in lines 1-2.",
        "template_body": (
            "Draft a complete YouTube description for a {{video_length}} {{platform}} video in {{niche}} ({{language}}, {{tone}}) for {{target_audience}}.\n\n"
            "Sections:\n"
            "1. Above-the-Fold Hook Summary (first 150 characters).\n"
            "2. Timestamped Chapters starting at `00:00`.\n"
            "3. Verified Primary Sources & Further Reading.\n"
            "4. Asset Licensing & Attribution Credits.\n"
            "5. Altered/Synthetic Media Disclosure Note (if AI narration or procedural visuals are used)."
        ),
    },
    {
        "slug": "yt-analytics-postmortem",
        "title": "Channel Analytics & Retention Iteration Post-Mortem",
        "category": "Analytics",
        "description": "Turn recorded views, CTR, watch time, and Long-Form vs Shorts metrics into concrete next-episode changes.",
        "tags": ["analytics", "iteration", "metrics"],
        "system_instructions": "Base conclusions strictly on recorded metrics; flag small sample sizes honestly.",
        "template_body": (
            "Analyze recorded {{platform}} performance in {{niche}} ({{language}}, {{video_length}}, {{tone}}) for {{target_audience}}.\n\n"
            "Evaluate:\n"
            "1. Packaging Signal (CTR vs Topic Demand): Did title/thumbnail earn clicks?\n"
            "2. Hook Signal (First 30s Retention): Did the opening match the packaging promise?\n"
            "3. Body Pacing (Average Percentage Viewed & Watch-Time Hours).\n"
            "4. Long-Form vs Shorts Subscriber Conversion.\n"
            "5. Three Concrete Single-Variable Experiments for the next episode."
        ),
    },
    {
        "slug": "yt-content-repurposing-shorts",
        "title": "Long-Form to Multi-Short Repurposing Planner",
        "category": "Content Repurposing",
        "description": "Extract 3 standalone 9:16 Shorts concepts from a 16:9 script without spoiling the full episode.",
        "tags": ["repurposing", "shorts", "bridge"],
        "system_instructions": "Each Short must stand alone as a complete micro-story with its own fresh opening line.",
        "template_body": (
            "Identify 3 standalone YouTube Shorts spin-offs from our {{video_length}} {{niche}} episode for {{target_audience}} ({{language}}, {{tone}}, {{platform}}).\n\n"
            "For each Short:\n"
            "1. Standalone Hook Line (fresh 0-2s opener).\n"
            "2. Core Micro-Insight (25-45 seconds).\n"
            "3. 9:16 Visual Reframing Mode (`blur_pad`, `center`, or `top_focus`).\n"
            "4. Related-Video Bridge Prompt pointing viewers to the full 16:9 deep dive."
        ),
    },
    {
        "slug": "yt-publishing-human-gate-checklist",
        "title": "Pre-Publish QA, Rights & Human Approval Checklist",
        "category": "Publishing Checklists",
        "description": "Final release checklist enforcing technical decode QA, copyright clearance, and mandatory human sign-off.",
        "tags": ["publishing", "human-gate", "compliance"],
        "system_instructions": "Never authorize automatic publishing. Every item must pass before human sign-off.",
        "template_body": (
            "Run the pre-publish human approval checklist for our {{video_length}} {{platform}} release in {{niche}} ({{language}}, {{tone}}) for {{target_audience}}.\n\n"
            "Mandatory Gates:\n"
            "- [ ] Technical QA: `ffprobe` streams valid, A/V sync delta `<= 0.35s`, full-frame decode `0` errors.\n"
            "- [ ] Fact Provenance: All `supported` claims linked to `verified` primary sources.\n"
            "- [ ] Copyright & Licensing: 100% of visual/audio assets marked `rights_verified=true` & attributions included.\n"
            "- [ ] Synthetic Disclosure: YouTube altered/synthetic content flag accurately set.\n"
            "- [ ] Human Reviewer Sign-Off: Explicit reviewer name & timestamp recorded (`ALLOW_AUTO_PUBLISH=false`)."
        ),
    },
    {
        "slug": "yt-specialist-agent-architect",
        "title": "Autonomous Specialist Agent & Skill Blueprint",
        "category": "Agent Development",
        "description": "Design deterministic-first specialist agent specifications and Antigravity/Claude/Codex skills.",
        "tags": ["agents", "skills", "orchestration", "devops"],
        "system_instructions": "Prefer deterministic Python tools (0 AI units) for routine checks and enforce strict budget/safety boundaries.",
        "template_body": (
            "Design a modular specialist agent specification supporting {{niche}} production for {{target_audience}} on {{platform}} ({{video_length}}, {{tone}}, {{language}}).\n\n"
            "Specification Sections:\n"
            "1. Role Identity & Single Responsibility.\n"
            "2. Deterministic Python Fast-Path vs AI Escalation Criteria (protecting the 200-unit monthly budget).\n"
            "3. Input JSON Contract & SQLite Context Tables Read/Written.\n"
            "4. Hard Safety Guardrails (`€0 extra spend`, `no secret exposure`, `ALLOW_AUTO_PUBLISH=false`).\n"
            "5. Automated Pytest Verification Cases."
        ),
    },
]

BUILTIN_PRODUCTION_CHAINS: list[dict[str, Any]] = [
    {
        "slug": "youtube-end-to-end-production-chain",
        "name": "End-to-End YouTube Production Chain (10 Human-Editable Stages)",
        "description": "Research → Fact Check → Script → Review → Narration → Scene Plan → Editing → Thumbnail → SEO → Human Approval.",
        "require_stage_approval": True,
        "stages": [
            {
                "stage_number": 1,
                "stage_key": "research",
                "title": "Research",
                "template_slug": "yt-topic-research-dossier",
                "instructions": "Collect verifiable primary sources and core mechanisms for {{niche}}.",
                "requires_approval": True,
            },
            {
                "stage_number": 2,
                "stage_key": "fact_check",
                "title": "Fact Check",
                "template_slug": "yt-fact-check-audit",
                "instructions": "Verify every factual claim against recorded primary citations.",
                "requires_approval": True,
            },
            {
                "stage_number": 3,
                "stage_key": "script",
                "title": "Script",
                "template_slug": "yt-long-form-script-architect",
                "instructions": "Draft original scene-by-scene spoken script and B-roll cues.",
                "requires_approval": True,
            },
            {
                "stage_number": 4,
                "stage_key": "review",
                "title": "Review",
                "template_slug": "yt-retention-dropoff-doctor",
                "instructions": "Audit pacing, opening 5s hook, and mid-roll retention resets.",
                "requires_approval": True,
            },
            {
                "stage_number": 5,
                "stage_key": "narration",
                "title": "Narration",
                "template_slug": "yt-narration-vocal-prep",
                "instructions": "Apply spoken cadence pauses and phonetic pronunciation substitutions.",
                "requires_approval": True,
            },
            {
                "stage_number": 6,
                "stage_key": "scene_plan",
                "title": "Scene Plan",
                "template_slug": "yt-broll-visual-shotlist",
                "instructions": "Assign rights-verified visuals, diagrams, and lower-third callouts.",
                "requires_approval": True,
            },
            {
                "stage_number": 7,
                "stage_key": "editing",
                "title": "Editing",
                "template_slug": "yt-ffmpeg-editing-blueprint",
                "instructions": "Prepare deterministic FFmpeg timeline specs and QA checks.",
                "requires_approval": True,
            },
            {
                "stage_number": 8,
                "stage_key": "thumbnail",
                "title": "Thumbnail",
                "template_slug": "yt-thumbnail-high-contrast",
                "instructions": "Design high-contrast 1280x720 thumbnail copy and visual focus.",
                "requires_approval": True,
            },
            {
                "stage_number": 9,
                "stage_key": "seo",
                "title": "SEO",
                "template_slug": "yt-description-chapters-credits",
                "instructions": "Assemble honest title, chapters (`00:00`), citations, and tags.",
                "requires_approval": True,
            },
            {
                "stage_number": 10,
                "stage_key": "human_approval",
                "title": "Human Approval",
                "template_slug": "yt-publishing-human-gate-checklist",
                "instructions": "Final human reviewer sign-off gate (`ALLOW_AUTO_PUBLISH=false`).",
                "requires_approval": True,
            },
        ],
    }
]

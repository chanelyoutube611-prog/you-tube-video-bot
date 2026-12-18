export type PageId =
  | "overview"
  | "radar"
  | "research"
  | "scripts"
  | "references"
  | "production"
  | "narration"
  | "shorts"
  | "thumbnails"
  | "assets"
  | "publishing"
  | "analytics"
  | "agents"
  | "resources"
  | "system"
  | "backtesting"
  | "prompt-studio";

export interface NavPageSpec {
  id: PageId;
  number: number;
  title: string;
  group: string;
  subtitle: string;
}

export const STUDIO_PAGES: NavPageSpec[] = [
  {
    id: "overview",
    number: 1,
    title: "Overview Dashboard",
    group: "Command",
    subtitle: "End-to-end 16-stage production funnel, active projects, and live database telemetry",
  },
  {
    id: "radar",
    number: 2,
    title: "Opportunity Radar",
    group: "Discovery & Backtest",
    subtitle: "9-factor evidence-based YouTube niche & topic discovery (outlier signals, not profit guarantees)",
  },
  {
    id: "backtesting",
    number: 16,
    title: "Historical Backtesting",
    group: "Discovery & Backtest",
    subtitle: "Leakage-proof walk-forward & time-split evaluation against Random and Views/Median baselines",
  },
  {
    id: "research",
    number: 3,
    title: "Research Workspace",
    group: "Pre-Production",
    subtitle: "Source collection, credibility scoring, citations, claim extraction, and fact verification",
  },
  {
    id: "scripts",
    number: 4,
    title: "Script Studio",
    group: "Pre-Production",
    subtitle: "Original concepts, hooks, storytelling structures, scene beats, B-roll cues, and manual editing",
  },
  {
    id: "references",
    number: 5,
    title: "Video Reference Analyzer",
    group: "Pre-Production",
    subtitle: "Scene pacing, contact sheets, editing techniques, reusable recipes, and original blueprints",
  },
  {
    id: "prompt-studio",
    number: 17,
    title: "Prompt Studio",
    group: "Pre-Production",
    subtitle: "21-category YouTube prompt library, live variables, versioning, 10-stage chains, and model exports",
  },
  {
    id: "assets",
    number: 10,
    title: "Asset Library",
    group: "Production & Media",
    subtitle: "Rights-verified video, image, audio, and music inventory with license provenance",
  },
  {
    id: "narration",
    number: 7,
    title: "AI Narration Studio",
    group: "Production & Media",
    subtitle: "Zero-cost offline Windows SAPI TTS, personal recording import, pronunciation lexicon, and sync",
  },
  {
    id: "production",
    number: 6,
    title: "Video Production Studio",
    group: "Production & Media",
    subtitle: "FFmpeg 16:9 & 9:16 timeline assembly, overlays, BGM, subtitles, preview player, and decode QA",
  },
  {
    id: "shorts",
    number: 8,
    title: "Shorts Factory",
    group: "Production & Media",
    subtitle: "Candidate segment detection, hook scoring, 9:16 vertical reframing, captions, and export",
  },
  {
    id: "thumbnails",
    number: 9,
    title: "Thumbnail Studio",
    group: "Production & Media",
    subtitle: "Original 1280x720 high-contrast thumbnail templates, brand accents, cropping, and PNG export",
  },
  {
    id: "publishing",
    number: 11,
    title: "Publishing Center",
    group: "Distribution & Growth",
    subtitle: "SEO metadata, synthetic-media disclosure, OAuth readiness, and mandatory human approval gate",
  },
  {
    id: "analytics",
    number: 12,
    title: "YouTube Analytics",
    group: "Distribution & Growth",
    subtitle: "Recorded views, watch time, retention, Long-Form vs Shorts comparison, and topic performance",
  },
  {
    id: "agents",
    number: 13,
    title: "AI Agents Control Center",
    group: "Operations",
    subtitle: "13 logical specialist agent roles with deterministic fast-paths, dedup cache, and audit logs",
  },
  {
    id: "resources",
    number: 14,
    title: "Resource & Usage Monitor",
    group: "Operations",
    subtitle: "Google AI Pro verified vs reported entitlements, 200-unit monthly budget, Colab handoff, and cloud sync",
  },
  {
    id: "system",
    number: 15,
    title: "System Health & Settings",
    group: "Operations",
    subtitle: "Environment Doctor, FFmpeg QSV/filter diagnostics, job cancellation, and SQLite backup/restore",
  },
];

export const WORKFLOW_STAGES = [
  "Research",
  "Niche Selection",
  "Topic Selection",
  "Script Generation",
  "Fact Checking",
  "Storyboard",
  "Asset Selection",
  "Narration",
  "Editing",
  "Rendering",
  "Quality Assurance",
  "Shorts Generation",
  "Thumbnail",
  "SEO Metadata",
  "Human Approval",
  "Publishing",
];

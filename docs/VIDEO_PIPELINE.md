# Video Production, Narration, Shorts & Thumbnail Pipeline

AI Video Studio executes a complete 16-stage local-first production pipeline engineered for **Intel Core i7-1185G7 / 16 GB RAM / Intel Iris Xe** on Windows 10 using **FFmpeg 9.1**, **FFprobe**, **Pillow**, **PySceneDetect**, and offline **Windows SAPI TTS**.

---

## 1. End-to-End 16-Stage Data Flow

1. **Research (`source_records`)** → Collect and score primary sources (`credibility_score`, `citation_key`).
2. **Niche Selection (`niche_candidates`)** → Score 9-factor Opportunity Radar evidence.
3. **Topic Selection (`topic_ideas`)** → Link high-outlier topic to active `Project`.
4. **Script Generation (`script_documents`)** → Draft original scene-by-scene script (`content/scripts.py`) and grade with deterministic Script Doctor rubric.
5. **Fact Checking (`claim_verifications`)** → Enforce verified `SourceRecord` links on every `supported` claim.
6. **Storyboard (`intelligence/orchestrator.py` — `storyboard`)** → Map script beats to rights-verified assets and validate against `edit-plan.schema.json`.
7. **Asset Selection (`asset_rights_records`)** → Upload licensed media or generate self-owned procedural B-roll/BGM (`media/assets.py`).
8. **Narration (`narration_tracks`)** → Apply `PronunciationEntry` dictionary and synthesize offline WAV via Windows SAPI (`voice/narration.py`) or import personal creator recordings.
9. **Editing (`timeline_projects`)** → Configure 16:9 or 9:16 canvas, scene durations, crop modes (`cover`, `contain_pad`, `blur_pad`), transitions, overlays, and BGM mix level.
10. **Rendering (`editor/renderer.py`)** → Two-stage FFmpeg pipeline: fast `ultrafast` normalized scene segments with Pillow RGBA lower-third & safe-margin caption overlays, concatenated and muxed with narration + BGM (`aresample`, `adelay`, `amix`, AAC `+faststart`), using `h264_qsv` when requested or reliable `libx264` CPU encoding, with automatic temp directory cleanup and tracked subprocess cancellation.
11. **Quality Assurance (`qa_report_json`)** → Automatic `ffprobe` stream validation, audio/video sync delta check (`<= 0.45s`), and full-frame decode check (`ffmpeg -v error -i out.mp4 -f null -`).
12. **Shorts Generation (`shorts/factory.py`)** → Detect high-hook standalone segments, reframe to `9:16` (`center`, `blur_pad`, `top_focus`), burn captions, and emit `.srt`.
13. **Thumbnail (`media/thumbnails.py`)** → Render original `1280x720` PNG thumbnails across 4 studio templates.
14. **SEO Metadata (`publishing/packages.py`)** → Validate YouTube character limits and synthetic-media disclosure.
15. **Human Approval (`publish_approvals`)** → Mandatory explicit human sign-off (`PublishApprovalGate`).
16. **Publishing (`publish_packages`)** → Verified release manifest ready for authorized manual/OAuth upload (never auto-published).

# Provenance, Fact Verification & Asset Licensing Governance

AI Video Studio enforces strict factual provenance and copyright clearance across research, scripting, reference analysis, editing, and publishing.

---

## 1. Factual Claim Provenance (`source_records` & `claim_verifications`)

- Every primary research source is recorded with `source_type` (`official`, `dataset`, `article`, `video`, `asset`, `other`), `credibility_score` (`0–100`), `citation_key`, and verification `status` (`pending | verified | rejected`).
- **Backend Invariant:** A factual claim (`ClaimVerification`) **cannot** be saved with `status="supported"` unless it links to at least one `SourceRecord` whose status is `"verified"` (`HTTP 400` otherwise).
- **Waived Claims:** Opinion or framing claims marked `"waived"` **must** include a non-empty `reviewer_note` (`HTTP 400` otherwise).
- The `fact_checker` specialist agent audits all project claims prior to production handoff.

---

## 2. Asset Licensing & Copyright Enforcement (`asset_rights_records`)

- Every video, image, audio, and music asset records:
  - `source_type` (`self_owned`, `procedural`, `cc0_public_domain`, `cc_by`, `royalty_free_licensed`)
  - `license_terms`, `attribution_text`, `commercial_use_allowed`, `restrictions`, `rights_verified`, and file `sha256`.
- **Renderer Gate:** `POST /api/timelines` and `POST /api/thumbnails/render` reject any asset where `rights_verified == False`.
- **EDL Schema Gate:** `validate_edit_plan()` rejects any JSON Edit Decision List containing an asset with `rights_status: "not_cleared"`.
- **Reference Video Boundary:** Reference videos analyzed by `video-reference-analyzer` extract generalized pacing and storytelling recipes only—reference footage, audio, scripts, and branding are never reused in production renders.

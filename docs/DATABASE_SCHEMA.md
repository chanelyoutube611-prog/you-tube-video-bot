# Database Schema & Persistence Architecture

**Database Engine:** SQLite 3 via SQLAlchemy 2.x  
**Journal Mode:** `WAL` (`PRAGMA journal_mode=WAL;`)  
**Referential Integrity:** Enforced (`PRAGMA foreign_keys=ON;`)  
**Default Private Path:** `D:\ai-video-studio-data\db\ai_video_studio.db` *(strictly outside Git)*

---

## 1. Core Project & Job Tables

### `projects`
Tracks standalone YouTube production initiatives across the 16-stage workflow.
- `id` (`INTEGER PK`), `name`, `niche`, `target_format` (`long_form|shorts|both`), `status`, `workflow_stage`, `selected_niche_id`, `selected_topic_id`, `notes`, `created_at`, `updated_at`.

### `processing_jobs`
Resumable job ledger supporting checkpoints, cancellation, and output tracking.
- `id` (`INTEGER PK`), `project_id` (`FK projects.id`), `job_type`, `status` (`pending|running|paused|completed|failed|cancelled`), `stage`, `progress_pct`, `checkpoint_json`, `output_path`, `cancel_requested`, `error_message`, `created_at`, `updated_at`.

---

## 2. Discovery, Backtesting & Research Tables

### `niche_candidates`
9-factor Opportunity Radar evaluations deduplicated by SHA-1 `fingerprint`.
- `id`, `name`, `category`, `fingerprint` (`UNIQUE`), `demand_score`, `competition_score`, `outlier_score`, `production_fit_score`, `consistency_score`, `originality_score`, `confidence_level`, `missing_info_json`, `total_score`, `status`, `evidence_json`, `notes`, `created_at`, `updated_at`.

### `topic_ideas`
Concrete video ideas tied to evaluated niches.
- `id`, `niche_id` (`FK niche_candidates.id`), `title`, `hook_angle`, `outlier_ratio`, `keyword_overlap_score`, `target_format`, `status`, `evidence_json`, `created_at`.

### `backtest_datasets` & `backtest_runs`
Historical snapshot storage and walk-forward / time-split evaluation outputs.
- `backtest_datasets`: `id`, `name`, `source_type`, `is_synthetic`, `record_count`, `valid_record_count`, `duplicate_count`, `missing_field_count`, `earliest_timestamp`, `latest_timestamp`, `records_json`, `provenance_note`, `created_at`.
- `backtest_runs`: `id`, `dataset_id` (`FK backtest_datasets.id`), `name`, `is_synthetic`, `methodology`, `train_fraction`, `top_k`, `outlier_threshold`, `leakage_checks_passed`, `metrics_json`, `baselines_json`, `sensitivity_json`, `created_at`.

### `source_records` & `claim_verifications`
Research citations and factual claim provenance ledger.
- `source_records`: `id`, `project_id`, `topic_id`, `title`, `url`, `source_type`, `credibility_score`, `summary`, `citation_key`, `status` (`pending|verified|rejected`), `notes`, `created_at`.
- `claim_verifications`: `id`, `project_id`, `claim_text`, `risk_level`, `status` (`pending|supported|unsupported|waived`), `source_ids_json`, `reviewer_note`, `created_at`.

### `reference_analyses`
Cached video reference inspection records (`PySceneDetect`, contact sheet, pacing, recipe, blueprint).
- `id`, `project_id`, `source`, `platform`, `source_hash` (`INDEX`), `mode`, `access_method`, `metadata_json`, `scenes_json`, `pacing_json`, `techniques_json`, `transcript_text`, `contact_sheet_path`, `transcript_path`, `report_markdown`, `blueprint_json`, `evidence_types_json`, `confidence`, `recipe_json`, `limitations_json`, `created_at`.

---

## 3. Production, Media, Publishing & Analytics Tables

- **`script_documents`**: `id`, `project_id`, `topic_id`, `title`, `concept`, `script_format`, `story_structure`, `hook_text`, `body_markdown`, `cta_text`, `scenes_json`, `word_count`, `estimated_duration_sec`, `quality_score`, `status`, `created_at`, `updated_at`.
- **`pronunciation_entries`**: `id`, `term` (`UNIQUE`), `phonetic_replacement`, `language`, `notes`, `created_at`.
- **`narration_tracks`**: `id`, `project_id`, `script_id`, `title`, `engine`, `voice_name`, `raw_text`, `processed_text`, `file_path`, `duration_seconds`, `sample_rate`, `sync_offset_ms`, `word_timestamps_json`, `created_at`.
- **`asset_rights_records`**: `id`, `project_id`, `asset_name`, `asset_type` (`video|image|audio|music`), `file_path`, `duration_seconds`, `width`, `height`, `source_type`, `source_reference`, `license_terms`, `attribution_text`, `commercial_use_allowed`, `restrictions`, `rights_verified`, `sha256`, `created_at`.
- **`timeline_projects`**: `id`, `project_id`, `script_id`, `narration_id`, `name`, `aspect_ratio`, `width`, `height`, `fps`, `bgm_asset_id`, `bgm_volume`, `subtitles_enabled`, `subtitle_srt_path`, `export_preset`, `scenes_json`, `output_video_path`, `qa_report_json`, `status`, `created_at`, `updated_at`.
- **`short_clips`**: `id`, `project_id`, `source_video_path`, `title`, `start_seconds`, `end_seconds`, `duration_seconds`, `hook_score`, `interest_reason`, `transcript_excerpt`, `crop_mode`, `subtitle_srt_path`, `output_video_path`, `status`, `created_at`.
- **`thumbnail_designs`**: `id`, `project_id`, `title`, `template_name`, `headline_text`, `subheadline_text`, `accent_color`, `background_asset_id`, `crop_focus`, `output_image_path`, `width`, `height`, `created_at`.
- **`publish_approvals`**: `id`, `project_id`, `artifact_name`, `contains_synthetic_media`, `approved_by_human`, `approved_at`, `reviewer_name`, `notes`, `created_at`.
- **`publish_packages`**: `id`, `project_id`, `timeline_id`, `thumbnail_id`, `approval_id`, `title`, `description`, `tags_json`, `category_id`, `visibility`, `scheduled_publish_at`, `contains_synthetic_media`, `video_path`, `thumbnail_path`, `subtitle_path`, `package_manifest_path`, `oauth_configured`, `upload_status`, `youtube_video_id`, `created_at`, `updated_at`.
- **`channel_analytics_snapshots`**: `id`, `project_id`, `youtube_video_id`, `video_title`, `video_format`, `topic_label`, `views`, `watch_time_hours`, `avg_view_duration_sec`, `avg_percentage_viewed`, `subscribers_gained`, `likes`, `comments`, `ctr_pct`, `source`, `captured_at`.

---

## 4. Resource Control, Multi-Agent & Cloud Sync Tables

- **`resource_quota_config`**: Singleton monthly AI unit budget (`monthly_unit_budget`, `warning_threshold_pct`, `hard_stop_at_limit`, `cloud_gpu_enabled`, `cloud_storage_enabled`, `allow_private_recording_upload`, `cloud_storage_provider`, `cloud_storage_target`).
- **`ai_usage_records`**: Separate `estimated_units` and `actual_units` tracking with `request_hash` cache deduplication.
- **`agent_execution_runs`**: Audit log of all 13 logical specialist agent runs.
- **`cloud_sync_records`**: Progress, SHA-256 deduplication, retry counters, `remote_file_id`, `conflict_policy` (`skip|keep_both|overwrite_remote|prefer_newer`), `conflict_resolution`, and restore paths for user-approved backups.

---

## 5. v1.1 Whisper Model Manager & Prompt Studio Tables (29 Tables Total)

- **`whisper_model_records`**: `id`, `model_size` (`UNIQUE`), `repo_id`, `local_dir`, `status` (`not_downloaded|downloading|ready|cancelled|failed`), `bytes_total`, `bytes_downloaded`, `progress_pct`, `compute_type`, `cancel_requested`, `retry_count`, `error_message`, `updated_at`.
- **`prompt_templates`**: `id`, `slug` (`UNIQUE`), `title`, `category`, `description`, `system_instructions`, `template_body`, `variables_json`, `default_values_json`, `tags_json`, `target_models_json`, `is_favourite`, `is_builtin`, `current_version`, `quality_score`, `usage_count`, `created_at`, `updated_at`.
- **`prompt_versions`**: `id`, `template_id` (`FK prompt_templates.id`), `version_number`, `system_instructions`, `template_body`, `variables_json`, `change_note`, `created_at`.
- **`prompt_chains`**: `id`, `slug` (`UNIQUE`), `name`, `description`, `stages_json`, `variables_json`, `require_stage_approval`, `is_builtin`, `created_at`, `updated_at`.
- **`prompt_chain_runs`**: `id`, `chain_id` (`FK prompt_chains.id`), `project_id`, `status`, `current_stage_index`, `variables_values_json`, `stage_outputs_json`, `approved_by_human`, `reviewer_name`, `created_at`, `updated_at`.
- **`prompt_usage_logs`**: `id`, `template_id`, `chain_id`, `project_id`, `action`, `target_model`, `variables_values_json`, `rendered_prompt`, `evaluation_score`, `notes`, `created_at`.

---

## 6. Migrations, Backups & Recovery

- **Additive Migrations (`database/session.py`):** `init_db()` runs `CREATE TABLE IF NOT EXISTS` followed by `_ensure_additive_columns()` (`PRAGMA table_info` + `ALTER TABLE ADD COLUMN`) so existing SQLite databases upgrade non-destructively.
- **Online Backups (`database/backup.py`):** `create_sqlite_backup()` uses Python's `sqlite3.Connection.backup()` API and verifies `PRAGMA integrity_check == 'ok'` before returning. `restore_sqlite_backup()` validates integrity prior to atomic restoration.

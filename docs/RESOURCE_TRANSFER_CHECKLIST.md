# Resource Transfer Checklist (Original Laptop → This Machine)

The following six previously generated reference reports and reusable editing presets were **not** present on this Windows laptop during setup and were intentionally **never fabricated**.

Use this checklist to transfer them safely from your original laptop into `D:\ai-video-studio`.

---

## 1. Files to Transfer & Exact Target Paths

| # | Expected Filename | Destination Path in `D:\ai-video-studio` | Type | Tracked in Git? |
| :-: | :--- | :--- | :--- | :---: |
| 1 | `video_reference_analysis_kgycqNmuw30.md` | `D:\ai-video-studio\video-reference-analyzer\reports\video_reference_analysis_kgycqNmuw30.md` | Markdown analysis report | Yes (sanitized) |
| 2 | `video_reference_analysis_w2prXlnrCA8.md` | `D:\ai-video-studio\video-reference-analyzer\reports\video_reference_analysis_w2prXlnrCA8.md` | Markdown analysis report | Yes (sanitized) |
| 3 | `hybrid-editing-recipe.json` | `D:\ai-video-studio\video-reference-analyzer\recipes\hybrid-editing-recipe.json` | Reusable editing recipe JSON | Yes |
| 4 | `editing-style-guide.md` | `D:\ai-video-studio\video-reference-analyzer\recipes\editing-style-guide.md` | Reusable style guide | Yes |
| 5 | `long-form-preset.json` | `D:\ai-video-studio\video-reference-analyzer\presets\long-form-preset.json` | 16:9 format preset JSON | Yes |
| 6 | `shorts-preset.json` | `D:\ai-video-studio\video-reference-analyzer\presets\shorts-preset.json` | 9:16 format preset JSON | Yes |

---

## 2. Public Repository Sanitization Check (Before Committing)

Because `https://github.com/chanelyoutube611-prog/you-tube-video-bot.git` is a **public** repository, inspect all six files before committing:

1. Remove any personal Windows paths (`C:\Users\<name>\...`), emails, cookies, session tokens, or private account links.
2. Confirm no raw video/audio exports (`.mp4`, `.wav`, `.mp3`) or extracted frame images are copied into `video-reference-analyzer/` — any raw media belongs strictly in `D:\ai-video-studio-data\media-sources\`.
3. Confirm JSON files parse cleanly (no trailing commas or truncated exports).

---

## 3. Post-Transfer Verification Commands

Run in PowerShell after copying the files:

```powershell
cd D:\ai-video-studio
.\.venv\Scripts\python.exe -c "import json, pathlib; [json.loads(p.read_text(encoding='utf-8')) for p in pathlib.Path('video-reference-analyzer').rglob('*.json')]; print('All JSON presets/recipes valid.')"
.\.venv\Scripts\pytest.exe -q
git status --short
```

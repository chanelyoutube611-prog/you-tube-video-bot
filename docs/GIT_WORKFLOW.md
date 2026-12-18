# Git Workflow & Repository Governance

**Official Remote:** `https://github.com/chanelyoutube611-prog/you-tube-video-bot.git`  
**Local Working Copy:** `D:\ai-video-studio`  
**Primary Branch:** `main`  
**Repository Visibility:** Public

---

## 1. What Belongs in Git vs. Outside Git

### Tracked in Git (`D:\ai-video-studio`)
- Application source code (`backend/`, `frontend/src/`, `video-reference-analyzer/src/`, domain packages)
- Automated tests (`tests/`)
- Documentation (`README.md`, `docs/`)
- Configuration templates (`.env.example`, `pyproject.toml`, `frontend/package.json`)
- Antigravity workspace skill (`.agents/skills/video-reference-analyzer/`)
- Small reusable JSON presets, editing recipes, and sanitized Markdown reference reports (no private user data)

### Strictly Excluded from Git (Stored in `D:\ai-video-studio-data`)
- `.env` files, API keys, OAuth client secrets, cookies, tokens
- Personal voice recordings (`*.wav`, `*.mp3`, `*.m4a`, etc.)
- Uploaded reference videos & stock footage (`*.mp4`, `*.mov`, `*.mkv`, etc.)
- Rendered long-form videos, Shorts, thumbnails & intermediate frames
- AI model weights & caches (`*.onnx`, `*.bin`, `*.pt`, HuggingFace/Whisper caches)
- SQLite databases (`*.db`, `*.sqlite*`)
- Virtual environments (`.venv/`), `node_modules/`, `frontend/dist/`, and logs

---

## 2. Pre-Commit Safety Checklist

Before every commit or push:

```powershell
git status
git diff --cached --stat
```

Verify:
1. No `.env` or credential/cookie files are staged.
2. No media (`*.mp4`, `*.wav`, etc.), model weights, or `.db` files are staged.
3. All tests pass (`.\.venv\Scripts\pytest.exe` and `npm.cmd run build`).
4. No references or credentials from unrelated projects exist anywhere in the diff.

---

## 3. Branching & Push Rules

- Never force-push (`git push --force`) or rewrite shared remote history.
- Never delete `main` or overwrite remote content.
- Use feature branches for new milestones (`git checkout -b feat/<milestone>`) and merge back into `main` cleanly after tests pass.
- Pushing to GitHub requires explicit user confirmation during automated setup sessions.

---

## 4. Note on Existing GitHub Desktop Clone

An empty clone created earlier by GitHub Desktop exists at `C:\Users\Sadman Isalm\Documents\GitHub\you-tube-video-bot`. It was left untouched. To manage `D:\ai-video-studio` in GitHub Desktop, use **File → Add Local Repository → `D:\ai-video-studio`**.

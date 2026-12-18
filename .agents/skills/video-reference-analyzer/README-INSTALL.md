# video-reference-analyzer

An Antigravity Agent Skill for analyzing user-provided YouTube, Instagram, Facebook, and uploaded video references.

## Install globally (Windows)

Recommended for use across all Antigravity workspaces:

1. Close or reload Antigravity after installation.
2. Create this folder:

   `%USERPROFILE%\.gemini\config\skills\video-reference-analyzer\`

3. Copy `SKILL.md` into that folder.
4. Copy the `references` folder beside it if you want the bundled report template and architecture reference.

PowerShell:

```powershell
$dest = Join-Path $env:USERPROFILE ".gemini\config\skills\video-reference-analyzer"
New-Item -ItemType Directory -Force -Path $dest | Out-Null
Copy-Item ".\SKILL.md" $dest -Force
Copy-Item ".\references" $dest -Recurse -Force
```

## Install for one workspace only

From the root of your project:

```powershell
$dest = ".\.agents\skills\video-reference-analyzer"
New-Item -ItemType Directory -Force -Path $dest | Out-Null
Copy-Item ".\SKILL.md" $dest -Force
Copy-Item ".\references" $dest -Recurse -Force
```

Commit `.agents/skills/video-reference-analyzer/` to Git if you want the skill shared with that project.

## Verify

In Antigravity, open a new conversation and ask:

> What does the `video-reference-analyzer` skill do, and what are its supported input types and modes?

You can invoke it explicitly with:

```text
/video-reference-analyzer
```

Then provide a video URL or upload a file and ask for quick, detailed, or both modes.

If it does not appear:
- Check that the exact path is `.../video-reference-analyzer/SKILL.md`.
- Ensure the skill folder is directly inside `skills`.
- Open Customizations in Antigravity and inspect discovered skills.
- Start a new conversation or reload the app.
- If using Antigravity CLI, run `/skills reload` if supported by your installed CLI version.

## Dependencies

The skill is instruction-first and does not install software automatically. For uploaded-file inspection, install only what your workflow needs:
- FFmpeg (includes `ffprobe`)
- Python
- Optional: PySceneDetect
- Optional: faster-whisper

Gemini API use may incur separate charges; Google AI Pro does not imply unlimited API access. Prefer tools already available in your Antigravity environment and local processing where possible.

## Important limits

A link is not a guarantee of access. Private, login-gated, DRM-protected, region-restricted, or otherwise unavailable content must be supplied through a lawful user-authorized export/upload. Do not bypass access controls or reuse copyrighted reference media without permission.

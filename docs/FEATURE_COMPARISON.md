# Functional Feature Comparison Matrix: Reference (Skydive) vs RYNDAI

## Reference Application Metadata (from provided shortcut)
- **Application**: Skydive
- **Package**: `OpenAI.Codex` (`26.1218.6710.0`, `x64`)
- **Application ID**: `OpenAI.Codex_2p2nqsd0c76g0!Skydive`
- **Reference Resource Directory**: `app\resources\skydive`

> All classifications below reflect publicly documented capabilities and observable behavior only. No undocumented internal implementation details are assumed or invented.

## Feature Matrix

| Feature Area | Reference (Skydive) Status | RYNDAI Implementation Status | Notes |
| --- | --- | --- | --- |
| Startup experience | `OBSERVED` | `VERIFIED` | Electron + local FastAPI backend startup with per-session token |
| Floating interface | `OBSERVED` | `VERIFIED` | Top-center floating pill bar (`app/bar.html`, `app/bar.js`) |
| Voice input | `OBSERVED` | `VERIFIED` | VAD, English/Tamil/mixed Tamil-English detection (`backend/voice/`) |
| Text input | `OBSERVED` | `VERIFIED` | Direct bar input + REST `/api/v1/tasks` |
| Screen observation | `OBSERVED` | `VERIFIED` | Rolling ring-buffer recorder, change detector, structured context (`backend/vision/`) |
| Desktop interaction | `OBSERVED` | `VERIFIED` | Win32 mouse/keyboard + UI Automation (`app/native.js`, `backend/automation/`) |
| Application switching | `OBSERVED` | `VERIFIED` | Allowlisted app launch & foreground focus restoration (`app/main.js`, `backend/automation/windows.py`) |
| Browser interaction | `OBSERVED` | `VERIFIED` | Isolated Electron browser + authorized URL launcher (`app/browser/`, `backend/automation/browser.py`) |
| Screen annotations | `OBSERVED` | `VERIFIED` | Click-through overlay & annotation models (`app/overlay.js`, `backend/overlay/`) |
| Task interruption | `OBSERVED` | `VERIFIED` | Physical mouse/key takeover, voice/text correction, Double-Escape stop |
| Error recovery | `INFERRED` | `VERIFIED` | Bounded retries, fresh re-observation, loop prevention (`backend/agent/recovery.py`) |
| User preferences | `OBSERVED` | `VERIFIED` | SQLite `user_preferences` & `memories` with inspect/edit/delete |
| Action speed | `PROPOSED` | `VERIFIED` | `DELIBERATE`, `BALANCED`, `FAST` cursor/action pacing (`backend/automation/mouse.py`) |
| Model speed / profiles | `INFERRED` | `VERIFIED` | `ECONOMY`, `BALANCED`, `REAL_TIME` observation & provider routing |
| Privacy controls | `OBSERVED` | `VERIFIED` | Blocklisted apps, restricted folders, secret redaction, Windows Credential Manager |
| Session termination | `OBSERVED` | `VERIFIED` | Immediate capture stop + input release + process cleanup on quit |

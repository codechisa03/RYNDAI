# RYNDAI Migration Plan (from Opensky 0.9.19)

## 1. Existing Repository Analysis

### Languages & Dependencies
- **Desktop / Main & Renderer**: Node.js (>=22.13.0, tested on v24.14.1), Electron (`^45.7.0`), CommonJS (`app/*.js`), HTML/CSS (`app/*.html`, `app/*.css`).
- **Native / OS Integration**: `koffi` (`^3.5.0`) for Win32/macOS FFI (`user32.dll`, `advapi32.dll`, `kernel32.dll`), C# UI Automation helper (`app/controls/windows-helper.cs` -> `opensky-controls.exe`), Python helpers on Linux (`app/gnome-portal.py`, `app/pipewire.py`).
- **Local AI / OCR / WebSockets**: `ws` (`^8.23.2`), `tesseract-wasm` (`0.11.0`), `@tesseract.js-data/eng` (`1.0.0`), `electron-updater` (`6.8.11`).
- **Packaging & QA**: `electron-builder` (`^26.18.0`), `prettier` (`^3.10.3`), `node:test`.

### Existing Architecture & Reusable Components
- **Floating Pill Bar & Windows**: `app/main.js`, `app/bar.html`, `app/bar.js`, `app/bar.css`, `app/bar-bounds.js`, `app/overlay.html`, `app/overlay.js`, `app/label.js`, `app/pointer.js`.
- **Windows Input & UI Automation**: `app/native.js`, `app/input-guard.js`, `app/controls/windows.js`, `app/controls/windows-helper.cs`, `app/windows-apps.js`, `app/windows-capture.js`.
- **Safety & Consent**: `app/controls/guard.js`, `app/controls/cost.js`, `app/permissions.js`, `app/providers.js` (`safeStorage` credential handling, `takeProviderEnvironment`).
- **Isolated Browser**: `app/browser/index.js`, `app/browser/control.js`, `app/browser-commands.js`.
- **AI Providers**: `app/openai.js`, `app/gemini.js`, `app/openrouter.js`, `app/vercel.js`, `app/deepseek.js`, `app/trustedrouter.js`, `app/codex.js`, `app/realtime.js`.

### License & Attribution
- Licensed under **MIT License** (`LICENSE`): `Copyright (c) 2026 Saad Kamal and Opensky contributors`.
- All MIT license notices and attribution in `LICENSE`, `NOTICE` / About RYNDAI will be preserved.

### Gaps & Target RYNDAI Additions
1. **Python FastAPI Backend (`backend/`)**: Versioned REST API (`/api/v1/*`) + WebSockets (`/ws/events`, `/ws/agent`, `/ws/voice`, `/ws/annotations`) bound to `127.0.0.1` with per-session token authentication.
2. **Database & Migrations (`backend/database/`)**: SQLAlchemy 2.0 + SQLite (`aiosqlite`) with all 16 tables (`users`, `settings`, `provider_profiles`, `model_capabilities`, `sessions`, `conversations`, `messages`, `tasks`, `task_steps`, `action_logs`, `approval_requests`, `user_preferences`, `memories`, `workflows`, `usage_statistics`, `error_logs`).
3. **Universal AI Provider Interface (`backend/providers/`)**: Unified async adapter for OpenAI, Gemini, OpenRouter, Ollama, and Custom OpenAI-compatible endpoints with capability registry and cost estimation.
4. **Autonomous Agent Engine (`backend/agent/`)**: Finite-state machine (`IDLE` -> `LISTENING` -> `OBSERVING` -> `PLANNING` -> `VALIDATING` -> `EXECUTING` -> `VERIFYING` -> `RECOVERING` -> `WAITING_FOR_USER` -> `PAUSED` -> `COMPLETED`/`FAILED`/`CANCELLED`), Pydantic-validated structured actions, interruption/replanning, and independent local policy engine.
5. **Windows Perception, Automation, Voice, Overlay & Memory (`backend/vision/`, `backend/automation/`, `backend/voice/`, `backend/overlay/`, `backend/memory/`)**: Layered screen perception, Win32/UIA automation, voice activity & transcription/TTS (with English + Tamil + mixed Tamil-English support), click-through annotation coordinates, and FAISS/SQLite memory.
6. **RYNDAI Branding & Electron Bridge**: Rebrand user-facing strings/title/UI to **RYNDAI** while keeping `app/` tests green and adding an Electron-to-Python backend bridge (`app/backend-bridge.js`).

## 2. Incremental Migration Phases
- **Phase 1**: Backend core (`backend/main.py`, config, SQLAlchemy DB, security/policy/emergency-stop, `/api/v1/health`, `/api/v1/settings`, `/ws/events`) + `pytest` suite.
- **Phase 2**: Universal AI providers (`openai`, `gemini`, `openrouter`, `ollama`, `custom`), capability registry, and OS credential storage.
- **Phase 3**: Vision/perception engine (screen capture, change detection, OCR, accessibility) + Windows automation & tool registry.
- **Phase 4**: Autonomous agent FSM, structured action validation, planner, verifier, error recovery, and live interruption.
- **Phase 5**: Voice (VAD, transcription, TTS, Tamil/English), overlay annotations, memory/retrieval.
- **Phase 6**: Electron RYNDAI branding, backend bridge, settings & activity UI integration, and end-to-end verification.

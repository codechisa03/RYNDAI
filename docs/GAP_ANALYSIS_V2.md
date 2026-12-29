# RYNDAI 2.0.0 — Requirement-by-Requirement Gap Analysis

## 1. Existing Implemented & Verified Modules
- **Backend Core & Database**: FastAPI + WebSockets (`/ws/events`, `/ws/agent`, `/ws/voice`, `/ws/annotations`) bound to `127.0.0.1` with per-session bearer-token auth; SQLAlchemy + SQLite (`aiosqlite`) with 16 tables and migrations (`backend/database/`).
- **AI Providers**: Unified `BaseAIProvider` + `OpenAIProvider`, `GeminiProvider`, `OpenRouterProvider`, `OllamaProvider`, `CustomOpenAIProvider`, `CapabilityRegistry`, `ProviderRouter` (`backend/providers/`).
- **Security & Policy**: `PolicyEngine` (`guide`, `assisted`, `autonomous` modes), `EmergencyStopController` (model-free, network-free), `CredentialStore` (Windows Credential Manager), `redact_secrets` (`backend/security/`).
- **Autonomous Agent & Queue**: `AgentOrchestrator`, `AgentStateMachine`, `TaskPlanner`, `build_contextual_prompt` (`en`, `ta`, `ta-en`), `ActionVerifier`, `RecoveryManager`, `InterruptionHandler`, `TaskQueue` (`backend/agent/`).
- **Vision & Recording**: `ScreenCapture` (`PIL.ImageGrab` fallback), `ScreenRecorder` (`ECONOMY`, `BALANCED`, `REAL_TIME` rolling ring buffer), `ScreenAnalyzer` (`ScreenContext`), `ChangeDetector` (`backend/vision/`).
- **Desktop Automation & Overlay**: Win32 mouse/keyboard (`backend/automation/`, `app/native.js`), allowlisted & URI app launching (`windowsdefender:`, `ms-settings:`), `MultiCursorDrawing` (`backend/overlay/multi_cursor.py`), `BackendBridge` (`app/backend-bridge.js`).

## 2. Gaps Addressed in This Upgrade
1. **Branding Monogram (`assets/icon.svg`, `icon.png`, `tray.png`)**: Upgrade to the clean curved geometric `R` monogram from the RYNDAI 2.0 UI reference.
2. **RyndaiCursor (`app/label.js`, `app/label.css`)**: Upgrade from generic pointer to the `18×22px` northwest arrow with `2px` white edge, `Ryndai` pill name tag (`14px, 20px` offset), target highlight ring, white instruction tooltip, and expanding click ripple.
3. **FloatingAssistantBar (`app/bar.html`, `app/bar.css`, `app/bar.js`)**: Align capsule geometry (`300×52px` idle, `520px` expanded typing, `999px` radius), `#101010` monochrome capsule aesthetic, vertical separator, and live state controls.

## 3. Remaining Deferred Items (Future Phases / Optional Dependencies)
- Full React + Vite + Tailwind CSS + Framer Motion + Zustand frontend rewrite (currently Electron HTML/CSS/JS with `app/tokens.css` design system).
- Optional Python packages not yet installed in environment: `dxcam`, `mss`, `paddleocr`, `pywinauto`, `playwright`, `faster-whisper`, `faiss-cpu`.
- PyInstaller + Electron Builder NSIS Windows installer generation.

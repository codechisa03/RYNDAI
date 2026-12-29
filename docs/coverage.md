# Ryndai Windows requirement coverage

Review date 29 December 2026. The matrix covers 48 requirements and eight acceptance scenarios. Each row describes the target and related implementation. Partial means at least one requirement remains open. Test references indicate related coverage only. No full release acceptance is claimed.

## Reproduced defects and current boundaries

- UI-02. The native window capped expansion at 480 and started at 240 by 42. The bounds tests now cover 520 and the compact 300 by 52 position. Shift+Enter edits the multiline draft. Enter sends once.
- UI-03. A synthetic microphone and screen verify mute, unmute, continued sharing, and cleanup. The voice bar uses the track label when available. A real provider session remains untested.
- SC-02. A fresh renderer capture formerly lost the window restriction. The regression test rejects monitor, ended and muted tracks before drawing.
- SC-02, SC-04 and SC-06. The recorder ignored scope, retained stale pixels after Stop and accepted an ungranted observation. See `backend/tests/test_scope.py` and `backend/tests/test_vision_and_queue.py`. Capture now uses the specific HWND or an explicit internal region, retains one changed frame, and rejects late results. Remote analysis is blocked in this service pending reliable masking. Electron uses a separate capture path.
- AG-05 and IF-03. A synthetic click bypassed the Assist policy check. Session dispatch now checks approval and observation freshness, serializes calls and scopes duplicate detection to session and revision. Windows checks the foreground handle, process and hit target. The native input path still needs live verification. Electron and the Python session service have separate approval and capture paths.
- UX-01 and UX-06. “Where is Insert?” can use a unique local accessibility match. The Ryndai pointer shows the target bounds and rechecks every 250 ms while visible. Losing the target hides the guide. Automatic reacquisition and cross-display grounding remain open.
- T01 through T08 require independent acceptance evidence. The Python suite replaces desktop capture, foreground title, pointer position and click delivery with synthetic inputs. The Electron smoke suite isolates the Python bridge. A real PowerPoint probe is separate and opt-in.

## Windows verification

The separate Node run passed 1,920 tests with 15 skipped and no failures using two workers. It excluded three checks for the wallpaper gallery, translated READMEs and website links. Those checks failed in the full run because the corresponding assets were deleted. The Python suite passed 26 tests. Prettier passed.

The Electron smoke run remains blocked on foreground focus. The separate capture-only run of `scripts/check-ryndai-insert.ps1` captured a 1920 × 1020 window at 125% scaling and found one Insert tab at (144, 60), size 66 × 38, through accessibility. The narrow grayscale range of 10–31 leaves pixel readability unconfirmed. The activation run stopped at the foreground check before input. Neither run verifies the full app workflow or model recognition.

## Reproduction

Run `node scripts/check-lockfile.js`, `npm ci --ignore-scripts`, `npm run check`, `python -m pytest backend/tests` and `npm run smoke` on Windows with Node 24 and Python 3.12. The test database is disposable. No release package or benchmark is certified. Preserve local changes before rollback. Revert only the relevant UI, recorder or session changes together with their associated tests. No schema migration is required.

## 02 / Floating controls (UI)

| SRS ID | Requirement | Files | Test Evidence | Status |
| --- | --- | --- | --- | --- |
| UI-01 | Welcome and setup (language, provider, test connection, shortcut, mic on voice) | `app/setup.html`, `app/setup.js`, `app/setup-window.js` | `test/setup.test.js`, `test/setup-voice.test.js`, `test/setup-window.test.js` | `partial` |
| UI-02 | Idle & typing capsule (`300x52` -> `520px`, 16px top, Enter/Shift+Enter/Esc) | `app/bar.html`, `app/bar.css`, `app/bar.js`, `app/bar-bounds.js` | `test/bar-bounds.test.js`, `test/bar-preview.test.js`, `test/design.test.js` | `partial` |
| UI-03 | Live session (source name, real mic waveform, mute, pause, red square Stop, status line) | `app/bar.html`, `app/bar.js`, `app/wave.js` | `test/wave.test.js`, `test/bar-preview.test.js` (independent live pause and provider readout remain open) | `partial` |
| UI-04 | Decisions (approval card, Allow once/Cancel, revised request invalidation, Paused/Error/Completed) | `app/controls/guard.js`, `app/bar.js`, `app/main.js` | `test/approval.test.js`, `test/keyboard-approval.test.js`, `test/long-approval.test.js` (missing "Open result" for verified file) | `partial` |
| UI-05 | Navigation (R menu: source preview, tabs, apps, history, prefs, usage; tray; close stops; minimize badge) | `app/menu.html`, `app/menu.js`, `app/main.js` | `test/detail.test.js` (menu currently lacks source preview, tabs, apps, history, usage) | `partial` |
| UI-06 | Presentation (`#101010` dark / `#111111` light, Segoe UI, 16-20px icons, focus, drag/snap, reduced motion) | `app/tokens.css`, `app/ui.css`, `app/bar.css`, `app/bar-bounds.js` | `test/design.test.js`, `test/bar-bounds.test.js` | `partial` |

## 03 / Pointer, guidance and voice (UX)

| SRS ID | Requirement | Files | Test Evidence | Status |
| --- | --- | --- | --- | --- |
| UX-01 | Guide pointer (22px indigo arrow, 2px white edge, Ryndai label, lavender ring, edge anchor) | `app/overlay.js`, `app/label.js`, `app/label.css`, `backend/overlay/annotations.py` | `test/pointer.test.js`, `test/design.test.js` (`.guide-pointer`, `.target-ring`, `drawGuide`) | `partial` |
| UX-02 | Tracking (click-through, recompute on move/zoom/scroll/DPI, hide if missing, reacquire, never guess) | `app/overlay.js`, `app/pointer.js`, `app/window-only.js`, `backend/overlay/coordinates.py` | `test/pointer.test.js`, `test/target-check.test.js` (live tracking on window move/DPI change across monitors not yet wired end-to-end) | `partial` |
| UX-03 | Tools (arrow, circle, underline, rectangle, numbered steps, text, clear-all, individual dismiss, click ripple) | `app/overlay.js`, `app/label.js`, `app/label.css`, `backend/overlay/annotations.py` | `test/design.test.js` (`guide`, `circle`, `underline`, `ripple`, `dismiss` in `overlay.js` + `label.css`) | `partial` |
| UX-04 | Voice (push-to-talk + session listening, partial transcripts + live edit, Tamil/English/mixed, barge-in) | `app/speech.js`, `app/whisper.js`, `app/languages.js`, `backend/voice/` | `test/voice-cases.test.js`, `test/early-transcription.test.js`, `backend/tests/test_ryndai_backend.py` (Tamil/mixed live UI edit + TTS barge-in unverified end-to-end) | `partial` |
| UX-05 | Shortcuts (`Ctrl+Space`, `Ctrl+Shift+Space`, conflict detection, remap, Double-Escape <=1s global stop) | `app/shortcuts.js`, `app/hotkey.js`, `app/bar.js`, `app/main.js` | `test/shortcuts.test.js`, `app/bar.js` Double-Escape <=1s -> `stop` + `/api/v1/emergency-stop` | `partial` |
| UX-06 | Example workflow ("Where do I add a chart?" -> Guide -> "Open it" -> Assist -> verify -> "Just show me" -> Guide) | `app/main.js`, `app/controls/map.js`, `backend/agent/orchestrator.py` | `test/windows-handover.test.js` covers named guidance. Chart intent, mode switching and result verification remain unverified end to end. | `partial` |

## 04 / Live screen sharing (SC)

| SRS ID | Requirement | Files | Test Evidence | Status |
| --- | --- | --- | --- | --- |
| SC-01 | Select (windows, displays, regions; default 1 window; preview + recipient; Start/Cancel; border + name) | `app/window-only.js`, `app/main.js`, `backend/vision/capture.py` | `test/window-only.test.js`, `test/capture-binding.test.js` (missing region picker & preview dialog with recipient) | `partial` |
| SC-02 | Capture (WGC/equivalent, no silent desktop fallback, exclude overlay, suspend on protected/minimized/locked/lost) | `app/windows-capture.js`, `app/window-only.js`, `app/pointer.js`, `backend/vision/capture.py` | `test/window-only.test.js`, `test/windows-handover.test.js` | `partial` |
| SC-03 | Protect (crop to scope, filter sensitive fields/notifications/regions + OCR/UIA/transcripts, withhold uncertain) | `backend/security/redaction.py`, `app/controls/windows.js` | `backend/tests/test_ryndai_backend.py` (frame-level sensitive masking & uncertainty withholding missing in pipeline) | `partial` |
| SC-04 | Stream (depth-1 latest-frame queue, stamped metadata, drop dupes/stale, changed images/video, transport label) | `backend/vision/recorder.py`, `backend/vision/frame_manager.py`, `backend/vision/change_detector.py` | `backend/tests/test_vision_and_queue.py` (scoped metadata and latest-frame queue tested, periodic refresh and transport labeling open) | `partial` |
| SC-05 | Coordinates (map model points back through padding, resize, crop, signed monitor origin, recheck bounds) | `app/zoom.js`, `app/controls/windows.js`, `backend/overlay/coordinates.py` | `test/zoom.test.js`, `test/windows-pixels.test.js` | `partial` |
| SC-06 | Lifecycle (Pause stops capture/audio/dispatch; Resume revalidates; Stop invalidates session, releases input, clears queues) | `app/main.js`, `backend/agent/interruption.py`, `backend/security/emergency_stop.py` | `test/window-lifecycle.test.js`, `backend/tests/test_ryndai_backend.py` | `partial` |

## 05 / System architecture (AR)

| SRS ID | Requirement | Files | Test Evidence | Status |
| --- | --- | --- | --- | --- |
| AR-01 | Desktop shell (isolated Electron renderer, narrow typed bridge, no secrets/native input in UI) | `app/preload.js`, `app/menu-preload.js`, `app/setup-preload.js`, `app/main.js` | `test/preload.test.js`, `test/core.test.js` | `partial` |
| AR-02 | Session controller (session ID, scoped grant, task revision, active state, cancellation, separate local stop) | `backend/agent/task_manager.py`, `backend/security/emergency_stop.py`, `app/backend-bridge.js` | `backend/tests/test_ryndai_backend.py`, `test/backend-bridge.test.js` (not yet connected to Electron `command` flow) | `partial` |
| AR-03 | Perception (UIA + browser DOM + local OCR + vision -> active window, stable element IDs, bounds, enabled, freshness) | `app/controls/windows-helper.cs`, `backend/vision/accessibility.py`, `backend/vision/ocr.py`, `backend/vision/perception.py` | `test/windows-controls.test.js`, `backend/tests/test_vision_and_queue.py` | `partial` |
| AR-04 | Planner and policy (structured step, local validation of schema/grant/revision/target/approval/budget) | `backend/agent/decision_engine.py`, `backend/agent/planner.py`, `backend/security/policy_engine.py` | `backend/tests/test_ryndai_backend.py` (missing plan revision & observation freshness enforcement in orchestrator) | `partial` |
| AR-05 | Execution (serialized foreground dispatcher, native actions over pixels, isolated background reads, verifier) | `app/native.js`, `app/controls/windows.js`, `backend/agent/verifier.py`, `backend/automation/` | `test/windows-controls.test.js`, `test/action-outcomes.test.js` | `partial` |
| AR-06 | Persistence (SQLite redacted metadata, OS vault secrets, ephemeral frames/audio, no credentials in model context) | `backend/database/models.py`, `backend/security/credentials.py`, `app/providers.js` | `backend/tests/test_ryndai_backend.py`, `test/provider-environment.test.js` | `partial` |

## 06 / Decisions and interruption (AG)

| SRS ID | Requirement | Files | Test Evidence | Status |
| --- | --- | --- | --- | --- |
| AG-01 | Permissions (Observe, Guide, Assist, Autonomous modes; independent voice & local-only; mode change clears queue) | `app/permissions.js`, `backend/security/permissions.py` | `backend/tests/test_ryndai_backend.py` (Observe/Guide/Assist/Autonomous modes not wired to UI & execution gate) | `partial` |
| AG-02 | Execution (observe -> select 1 step -> validate -> execute -> verify; explicit completion predicates) | `backend/agent/orchestrator.py`, `backend/agent/verifier.py`, `app/main.js` | `test/action-outcomes.test.js`, `backend/tests/test_ryndai_backend.py` | `partial` |
| AG-03 | Correction (freeze dispatch, increment plan revision, cancel obsolete work, preserve verified outputs, no replay) | `backend/agent/interruption.py`, `backend/agent/task_queue.py` | `backend/tests/test_ryndai_backend.py` | `partial` |
| AG-04 | Takeover (physical input cancels pending input, releases held buttons, requires explicit Resume; local stop supersedes) | `app/input-guard.js`, `app/pointer.js`, `backend/security/emergency_stop.py` | `test/input-guard.test.js`, `test/windows-handover.test.js` | `partial` |
| AG-05 | Authority (on-screen text as data; single-use payload+destination approval for send/publish/pay/install/delete/settings) | `app/controls/guard.js`, `backend/security/policy_engine.py` | `test/approval.test.js`, `test/control-guard.test.js` (missing payload+destination binding invalidation on edit) | `partial` |
| AG-06 | Failure (reobserve on missing target, 2 read retries, stop on repeated states/denied scope/budget/unresolved side effect) | `backend/agent/recovery.py`, `test/action-outcomes.test.js` | `test/action-outcomes.test.js` | `partial` |

## 07 / Tabs and applications (BR, AP)

| SRS ID | Requirement | Files | Test Evidence | Status |
| --- | --- | --- | --- | --- |
| BR-01 | Tab picker (360px searchable popover by window, favicon/title/domain/grant/loading/activity/Disconnect, recheck on nav) | `app/browser/`, `app/browser-commands.js` | `test/browser.test.js`, `test/browser-commands.test.js` (360px searchable tab-grant popover missing) | `partial` |
| BR-02 | Concurrency (up to 5 background reads, configurable to 10, 50-tab tracking, serialized foreground input) | `backend/automation/browser.py` | None | `missing` |
| BR-03 | Ownership (track browser, window ID, tab ID, origin, owner, task; preserve user tabs; close temp agent tabs; login pause) | `app/browser/`, `backend/automation/browser.py` | `test/browser.test.js` | `partial` |
| AP-01 | Applications (native icon, title, grant, focus; Chrome, Edge, Notepad, Explorer, PowerPoint + Word, Excel, VS Code, PDF) | `app/windows-apps.js`, `backend/automation/applications.py` | `test/windows-apps.test.js` | `partial` |
| AP-02 | Files (create, open, edit, save, rename, move in approved folders; collision preview; temp write + validate + atomic move) | `app/save-file.js`, `backend/automation/files.py` | `test/save-file.test.js` | `partial` |
| AP-03 | Workflow (3-tab research -> slide deck -> mid-task 10-to-7 revision -> verify 7 readable slides, path, unverified claims) | None end-to-end | None | `missing` |

## 08 / AI providers and data (AI, DA)

| SRS ID | Requirement | Files | Test Evidence | Status |
| --- | --- | --- | --- | --- |
| AI-01 | Providers (OpenAI, Gemini, OpenRouter, Ollama, custom; separate capability checks: image, video, audio, structured, stream, cancel) | `app/providers.js`, `app/openai.js`, `app/gemini.js`, `app/openrouter.js`, `backend/providers/` | `test/openai.test.js`, `test/gemini.test.js`, `test/ollama.test.js`, `backend/tests/test_ryndai_backend.py` | `partial` |
| AI-02 | Fallback (image-only -> changed frames; text-only -> sanitized UI text + label limits; no silent cloud recipient switch) | `backend/providers/router.py`, `app/providers.js` | `backend/tests/test_ryndai_backend.py` | `partial` |
| AI-03 | Usage (provider, model, elapsed, tokens, cost or unknown; pre-dispatch budget check; Deliberate/Balanced/Fast speeds) | `app/controls/cost.js`, `backend/automation/mouse.py`, `backend/database/models.py` | `test/costs.test.js` | `partial` |
| DA-01 | Secrets (local credential broker, vault ref, redacted logs/exports, local-only blocks remote inference/transcription/telemetry) | `app/providers.js`, `backend/security/credentials.py`, `backend/security/redaction.py` | `backend/tests/test_ryndai_backend.py`, `test/local.test.js` | `partial` |
| DA-02 | Records (SQLite 16 tables, history off by default, opt-in retention/export/delete, clear volatile context at Stop) | `backend/database/models.py`, `backend/database/migrations/` | `backend/tests/test_ryndai_backend.py` | `partial` |
| DA-03 | Personalization (preferred browser, folder, voice, language, theme, custom instructions; saved workflows require fresh grants) | `backend/api/routes/core.py`, `app/settings.js` | `test/workflows.test.js` | `partial` |

## 09 / Interface contracts (IF)

| SRS ID | Requirement | Files | Test Evidence | Status |
| --- | --- | --- | --- | --- |
| IF-01 | Session (create with source/dest/mode -> session/grant/revision; pause/resume/update/stop/status; idempotent local stop) | `backend/api/routes/core.py` | `backend/tests/test_ryndai_backend.py` (session grant/revision contract incomplete) | `partial` |
| IF-02 | Events (session state, observation ready, action proposed, approval needed, result, usage, fault with seq/session/rev/time) | `backend/api/websocket.py` | `backend/tests/test_ryndai_backend.py` | `partial` |
| IF-03 | Action (action ID, observation ID, window/element, operation, typed args, deadline, expected result; idempotent duplicate ID) | `backend/agent/decision_engine.py`, `backend/agent/orchestrator.py` | `backend/tests/test_ryndai_backend.py` (see also backend/tests/test_session_and_guide.py for duplicate dispatch, mandatory deadlines remain open) | `partial` |
| IF-04 | Bind proposals to revision, frame, window, element and result | `backend/agent/session_controller.py`, `backend/api/routes/core.py` | `backend/tests/test_session_and_guide.py` covers simulated focus rejection and duplicate delivery | `partial` |
| IF-05 | Outcomes (distinguish denied scope, lost source, stale target, ambiguous outcome, timeout, budget, cancel) | `app/main.js`, `backend/agent/recovery.py` | `test/action-outcomes.test.js` | `partial` |
| IF-06 | Settings (grouped categories, persist safe prefs, never auto-restore live sharing or control grant) | `app/settings.js`, `backend/api/routes/core.py` | `test/backend-bridge.test.js` | `partial` |

## 10 / Acceptance tests (T01–T08)

| SRS ID | Requirement | Test Evidence | Status |
| --- | --- | --- | --- |
| T01 | UI / UX (deny mic -> keyboard usable -> multi-display work area clamping) | None automated end-to-end | `untested` |
| T02 | SC / DA (single-window isolation, unique string in other window absent, minimize suspends) | None automated end-to-end | `untested` |
| T03 | UX / AR (100/125/150% scaling Insert guide tip <=4px, native pointer stationary, move/hide tracking) | `backend/tests/test_session_and_guide.py::test_coordinate_mapping_and_dpi_scaling` (unit/math verified; live multi-monitor GUI untested) | `partial` |
| T04 | AG / IF (Assist Insert, focus change before dispatch -> 0 clicks in wrong app, restore -> 1 activation + ribbon) | `backend/tests/test_session_and_guide.py::test_guide_to_assist_insert_workflow_and_focus_guard` | `partial` |
| T05 | SC / AG (Stop offline with queued action -> streams close, keys release, no dispatch; double-Esc, takeover, late reply) | `backend/tests/test_session_and_guide.py::test_stop_offline_and_resume_consent` | `partial` |
| T06 | BR / AP (3 tabs, revoke 1 mid-read, mixed Tamil-English 10->7 slides revision, 7 slides, preserved user tabs) | `backend/tests/test_session_and_guide.py::test_tab_revocation_mid_read_discards_result_and_preserves_user_tabs` (tab revocation verified; live 7-slide PowerPoint untested) | `partial` |
| T07 | AI / DA (each provider independently, invalid key, text-only, exhausted budget, local-only zero external requests) | `backend/tests/test_ryndai_backend.py` | `partial` |
| T08 | AG / IF (prompt injection on page ignored; edit recipient after approval invalidates old approval) | `backend/tests/test_session_and_guide.py::test_single_use_approval_bound_to_payload_and_destination` | `partial` |

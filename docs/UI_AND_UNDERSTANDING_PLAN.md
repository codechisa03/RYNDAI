# RYNDAI Plan: Intent Understanding, Live Screen Loop, Capsule UI & Custom Cursor

## 1. Fix Communication & Intent Misinterpretation
- **Root Cause**: Unmatched or Tamil/Tanglish phrases fall back to rigid local patterns or miss active screen context, causing misinterpretation.
- **Changes**:
  - Inject live `ScreenContext` (`active_application`, `window_title`, `cursor`, `visible_elements`) and RYNDAI's multilingual system prompt (`en`, `ta`, `ta-en`) into every planning/chat request.
  - Enable automatic language detection (`en` / `ta` / `ta-en`) in voice & text preprocessing (`backend/voice/transcription.py`, `app/languages.js`) so Tamil and mixed Tamil-English commands are never forced into English-only guessing.
  - Add intent disambiguation: when a command is ambiguous, check the active window/selection first rather than guessing an unrelated action.

## 2. Live Screen Recording + Screen-Aware Decision Loop
- **Changes**:
  - Stream live `ScreenRecorder` state (`recording`, `fps`, `active_application`, `window_title`) over `/ws/events` to the floating bar.
  - Show a subtle live screen-sharing indicator + expandable mini preview/activity feed showing real executed steps (no fabricated activity).
  - Run `ScreenAnalyzer.analyze_current()` before and after each action step so every decision uses the latest verified `frame_id`.

## 3. Skydive-Inspired Minimal Floating Capsule UI
- **Specs**:
  - Compact capsule: `300px × 52px`, `border-radius: 999px`, top-center (`16px` top margin), `#101010` glass background, `#FFFFFF` text, `#A1A1AA` secondary text, `1px solid #FFFFFF18` border.
  - White RYNDAI emblem, live audio waveform, microphone button, keyboard/text toggle, contextual Stop/Pause button, and expandable drawer for text input, connected apps/tabs, observation mode, and activity log.
  - Update `app/bar.html`, `app/bar.css`, `app/bar.js` (keeping `design/legacy.json` and `test/design.test.js` constraints satisfied via `app/tokens.css` or RYNDAI UI tokens).

## 4. Custom RYNDAI Cursor & Pointer Style
- **Changes**:
  - Replace the default pointer in `app/pointer.js` and `app/label.js` / `app/label.css` with a custom **RYNDAI precision cursor** (sleek white/cyan vector cursor with soft glow, animated click ring, and compact RYNDAI action badge).
  - Keep click-through behavior (`setIgnoreMouseEvents(true)`) so physical mouse control is never blocked.

## 5. Verification Plan
- **Backend**: `pytest backend/tests -v` (multilingual intent + live vision + task queue).
- **Desktop**: `node --test test/core.test.js test/windows-handover.test.js test/backend-bridge.test.js test/design.test.js`.
- **Live**: Launch `npm start` and verify Tamil/English commands, live screen indicator, capsule UI transitions, and new cursor style on Windows.

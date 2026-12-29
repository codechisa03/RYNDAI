# RYNDAI bug analysis

Use a disposable Windows desktop after stop testing. Observations marked reported lack live reproduction. Paths are relative to backend unless specified.

|Issue and reproduction|Expected|Actual and cause|Responsible code|Fix and verification|
|---|---|---|---|---|
|1 Ask Paint to draw|Paint pixels change|Reported launch only. Overlay route produces a plan without Paint input|api/routes/core.py and overlay/multi_cursor.py plan_multi_cursor_drawing|Open, NOT RUN|
|2 Aim beside a padded image|Reject padding|Mapped to edge or outside crop due to clamping and missing bounds|overlay/coordinates.py map_model_point|Reject padding, four regressions PASS|
|3 Shift pointer one pixel before dispatch|Yield|Corrective move and unchecked click possible|app/pointer.js Pointer.borrow|Windows drift guard PASS synthetic|
|4 Request an elephant|Verified paths|Overlay stroke list lacks tool and canvas validation|overlay/multi_cursor.py plan_multi_cursor_drawing|Open, NOT RUN|
|5 Interrupt a drag|Release and yield|Reported unreliable. Intermediate moves check authorization but do not compare actual position each step|automation/mouse.py move_to and drag_and_drop|Open, NOT RUN|
|6 Resize 1920 to 960 and target 400,250|800,500|Basic resize works. Existing symmetric padding cannot describe unequal sides|overlay/coordinates.py map_model_point|CoordinateMapper.image accepts four edges, PASS synthetic|
|7 Speak Tamil command|Correct intent|Reported misunderstanding, cause unknown|voice/transcription.py and agent/intent.py, function unresolved|Open, NOT RUN|
|8 Repeat with mixed speech|Accurate final transcript|Reported errors, device and endpointing unmeasured|voice/microphone.py and voice/vad.py, function unresolved|Open, NOT RUN|
|9 Move shared window|Fresh aligned evidence|Reported weak understanding, cause unknown|vision and agent/session_controller.py, function unresolved|Open, NOT RUN|
|10 Fail after a write|No duplicate|Retry policy allowed uncertain writes|agent/recovery.py record_failure|Read allowlist PASS|
|11 Request five Paint strokes|Serialized physical input|Planner returns overlay data without physical ownership|overlay/multi_cursor.py plan_multi_cursor_drawing|Open, NOT RUN|
|12 Supply successful click receipt alone|Unconfirmed|Orchestrator omits observation and verifier defaulted to success|agent/orchestrator.py _execute_and_verify and agent/verifier.py verify|Receipt rejected PASS. Positive outcome checks still needed|

## Windows follow-up on repair/ryndai-coordinates

|Reported issue and reproduction|Expected|Observed and cause|Repair and verification|
|---|---|---|---|
|2, 3, 6 Import backend.main in a fresh Windows interpreter and compare the thread context against -4|Per-monitor V2 before capture|Win32 equality returned 0. Entry point did not set awareness.|backend/main.py initializes before capture imports. test_dpi_startup.py PASS on Windows. Physical offset remains unmeasured.|
|3, 5 Change driver position during move_to delay and during drag_and_drop hold|Yield, release exactly once|Both movements continued because the next step only checked permission. GetCursorPos failure also yielded a false origin.|backend/automation/mouse.py checks reads and rechecks position and guard after delays. Three test_mouse_takeover.py cases PASS with synthetic input.|
|5, 11 Hold a click in one ToolRegistry.execute and request typing from a second registry|One foreground owner|Both ran because the registries shared no lock.|backend/automation/tool_registry.py rejects overlapping writers. test_writer.py PASS including cancellation. Other processes remain separate.|
|Run npm run check in the supplied checkout|Gallery and links resolve|Tracked docs/demo, docs/screenshots and docs/wallpapers files are deleted locally.|Preserved prior deletions. Restoring tracked assets only in an isolated copy made all 15 related tests pass. Main checkout remains affected.|
|Run npm run smoke and let the foreground fixture hand focus to the bar|Electron and Win32 agree on active bar|SetForegroundWindow refused. Electron focus also timed out. A separate attempt timed out during practice. Underlying focus policy or timing unresolved.|scripts/smoke.js experiment reverted. FAIL. No system settings changed.|

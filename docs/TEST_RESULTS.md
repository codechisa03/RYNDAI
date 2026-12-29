# Windows test results

Node 24.14.1 and Python 3.12. Synthetic tests only.

- PASS node scripts/check-lockfile.js. Existing dependencies reused.
- PASS node --test --test-isolation=none test/windows-drift.test.js test/pointer.test.js test/windows-pixels.test.js test/windows-handover.test.js (161). Drift initially failed.
- PASS test/keyboard-approval.test.js (80) after fixing fake driver state.
- PASS python -m pytest backend/tests -p no:cacheprovider -q (44). Initial temp access errors resolved outside sandbox. Four padding cases and eight receipt/retry cases failed before correction.
- FAIL npm run check (1920 passed, 4 failed, 15 skipped). Gallery, translated README index and internal links failed in both runs. Existing asset deletions left untouched. X11 changed-key test passed alone on rerun.
- NOT RUN smoke, SRS T01–T08 and Windows acceptance 1–22 including all extra speech commands. Live stop timing and isolated desktop safety have not been established. No installer, PNG, screenshots, audio or vision evidence. No latency, FPS, CPU or accuracy claims.
- Physical calibration NOT RUN for all nine positions at each of 100%, 125%, 150%, 175% and 200%. Mathematical round trips do not measure OS input.

Run scripts/check-ryndai-regression.ps1 from Windows PowerShell for the synthetic subset. Live tests still require a separate harness.

## Latest Windows follow-up, commit 9c38910

Node v24.14.1. Python 3.12. The following supersedes the earlier baseline.

- Lockfile validation PASS. Isolated npm ci --ignore-scripts --no-audit --no-fund --prefer-offline installed 270 packages. Python reused the existing environment.
- npm run check before and after FAIL. Both had 1,921 passes, three failures and 15 skips. Missing Orbit.jpg, opensky.gif and shopping.jpg in previously deleted documentation directories. With tracked assets in the isolated copy, desktop-demo, languages and website tests passed 15/15.
- python -m pytest backend/tests -q -p no:cacheprovider PASS 49/49. Previous baseline 44. Real process DPI test passed. Mouse takeover and competing writes used synthetic drivers.
- npm run smoke FAIL. Electron launched with deprecated safeStorage warnings and expected synthetic provider rejections. Windows denied bar foreground activation. An alternate focus experiment timed out and another run timed out during practice focus. No live provider used.
- scripts/ryndai-calibration.py syntax PASS. Run python scripts/ryndai-calibration.py in a fresh Windows interpreter. Place the window before starting. After stop verification, direct the tested agent to click each numbered circle once. Compare dist/calibration JSON with a matching dispatch trace. Resizing resets the sequence. The harness cannot attribute input by itself.
- No physical or acoustic evidence collected. No live harness yet for Paint, provider scoring, speech, installation or the three stop routes.

|ID|Acceptance|Result|Evidence or blocking dependency|
|---|---|---|---|
|1|Launch|NOT RUN|Isolated smoke launched only. Normal profile startup untested.|
|2|Notepad typing|NOT RUN|Physical stop routes unverified.|
|3|Nine targets|NOT RUN|Physical stop routes unverified.|
|4|Paint line|NOT RUN|Physical stop routes unverified.|
|5|Paint circle|NOT RUN|Physical stop routes unverified.|
|6|Rectangle and ellipse|NOT RUN|Physical stop routes unverified.|
|7|Five shapes|NOT RUN|Physical stop routes unverified.|
|8|Paint elephant|NOT RUN|Physical stop routes unverified.|
|9|PNG independent review|NOT RUN|No Paint PNG or stroke trace.|
|10|Tamil audio|NOT RUN|No live audio trials.|
|11|English audio|NOT RUN|No live audio trials.|
|12|Mixed audio|NOT RUN|No live audio trials.|
|13|Voice interruption|NOT RUN|No live audio trials.|
|14|Pause and resume|NOT RUN|No live audio trials.|
|15|Physical takeover|NOT RUN|No controlled physical input trial.|
|16|Double Escape|NOT RUN|No controlled physical input trial.|
|17|Scaling change|NOT RUN|Physical stop routes unverified.|
|18|Second display|NOT RUN|Physical stop routes unverified.|
|19|Offline interruption|NOT RUN|No controlled network interruption.|
|20|Branding|FAIL|package.json still identifies opensky and README retains original branding.|
|21|Executable and installer|NOT RUN|Release gates open. No installer run.|
|22|Clean install cycle|NOT RUN|Release gates open. No installer run.|

### Physical error in pixels

|Scale|TL|TC|TR|ML|Center|MR|BL|BC|BR|
|---|---|---|---|---|---|---|---|---|---|
|100%|NOT RUN|NOT RUN|NOT RUN|NOT RUN|NOT RUN|NOT RUN|NOT RUN|NOT RUN|NOT RUN|
|125%|NOT RUN|NOT RUN|NOT RUN|NOT RUN|NOT RUN|NOT RUN|NOT RUN|NOT RUN|NOT RUN|
|150%|NOT RUN|NOT RUN|NOT RUN|NOT RUN|NOT RUN|NOT RUN|NOT RUN|NOT RUN|NOT RUN|
|175%|NOT RUN|NOT RUN|NOT RUN|NOT RUN|NOT RUN|NOT RUN|NOT RUN|NOT RUN|NOT RUN|
|200%|NOT RUN|NOT RUN|NOT RUN|NOT RUN|NOT RUN|NOT RUN|NOT RUN|NOT RUN|NOT RUN|

Tamil, English, mixed speech, grey body, screen description, error explanation, interruption, pause and resume all have zero audio samples. Transcription accuracy and final intent accuracy are undefined. No timing or rate target is certified.

## RYNDAI branding

Both new branding tests failed before the rename and pass afterward. The first full run exposed an unrecognized RYNDAI command prefix. After correcting it, npm run check reported 1,923 passed, 15 skipped and the same three missing documentation assets as the baseline. node scripts/check-lockfile.js passed. Installer generation and visual inspection of the packaged build were not run.

## Windows capture repair run

- PASS local hardware capture in the isolated Electron harness. One display, eight windows enumerated. Exact test window 600 x 402. Two decoded BGR samples [130,129,3] and [128,3,130] at 834 and 12 ms. 71 reads, 64 distinct JPEGs over 3012 ms, 21.2 distinct FPS on the changing test window. Primary monitor 1920 x 1080 decoded to 1440 x 810. Preview removal and release passed. No desktop image retained.
- PASS 60 Python tests, 40 targeted Node tests including authenticated local startup, policy denial and rejected frames. PASS 168 renderer assertions across 100/125/150/200 percent device scale overrides. See design/README.md. No actual system scaling changes.
- FAIL npm run check with 1935 passed, 4 failed and 15 skipped. Missing gallery, translated demo and website assets, plus backend bridge startup timeout under concurrent load. Formatting passed.
- FAIL Electron smoke reached first-run key handling then timed out waiting for practice bar focus.
- Acceptance 01 FAIL full smoke. 02 PASS enumeration. 03 and 04 PASS scoped live harness only. Production picker through settings remains NOT RUN. 05 to 13 NOT RUN given no live provider session, unverified stop timing and no recorded speaker trials. No Paint PNG or elephant verification. 14 to 18 NOT RUN end to end. Isolated stream cleanup, startup and denial tests do not establish live reconnect, invalid provider credentials, model rejection or OS denial. 19 NOT RUN physical stop latency. 20 NOT RUN packaged launch.
- Files by area include app/main.js, bar.js, bar.html, bar.css, settings.js, options.js, preload.js, share.js and capture-probe.js for capture and UI, setup files, controls/review and i18n for consent, backend/vision for optional Python capture, scripts/ryndai-* and corresponding tests for evidence. Mixed pre-existing work in the renderer, main process and harnesses remains in the working tree. The phase commits alone are insufficient to recreate this run.

### Final rerun after native builds

FAIL npm run check. 1936 passed, 3 missing asset failures, 15 skipped. Backend and macOS control fixtures both passed this time. Smoke passed practice on intermediate attempts, then exposed stale gear dimensions and revoked test consent. After updating the fixtures the final attempts still failed practice focus. No assertion removed.

PASS x64 unsigned NSIS build. SHA256 F8BD8EC6F87DC3498A6EBA8458E302ED598148BB6D64C8E78FCCDD46ED01B5E1 for dist/RYNDAI-0.9.19-win-x64-Setup.exe. Installation and packaged runtime NOT RUN.

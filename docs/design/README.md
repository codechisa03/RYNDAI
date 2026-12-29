# Windows renderer evidence

These PNGs come from Electron BrowserWindow.capturePage using the application's setup, capsule and review HTML, JavaScript, CSS and isolated preload files. Only the rendered windows are captured. The harness never captures the desktop, connects to a provider, grants a permission or sends OS input. A disposable profile, denied network requests and synthetic preferences isolate it from real settings.

Folder names give the requested language and Chromium device scale percentage. Setup filenames include the modeled display width. The setup window uses the production 720 by 596 DIP dimensions with the fit calculation for 1280 by 720 and 1920 by 1080, reserving 48 DIP for a taskbar. Capsule and review images crop to the rendered main surface. They use a fixed work area and are not separate resolution tests. The JSON files record actual viewport and PNG sizes, effective device pixel ratios, control bounds, focus, disabled-state copy and assertion results.

Electronic scaling here uses Electron's device scale override. Neither the Windows display settings nor physical monitors change. These checks cannot establish real monitor handoff, system-wide keyboard delivery, screen reader speech or permission enforcement. The language shown is the translation provided by the app, including English fallback where strings are missing.

The fixtures represent a configured OpenRouter profile going through setup, a browser sign-in that never resolves, masked synthetic key formats, local model availability, task status events, an error and a Paint save shortcut proposal. Voice input and task execution remain inactive. The review fixture goes through the app's question formatter. A setup test follows the existing-provider route, skips both permission prompts and verifies that the renderer requests completion. The harness never approves the review.

## Reproduce from the repository root

Use the installed Windows Electron binary after dependency setup.

~~~powershell
$env:ELECTRON_RUN_AS_NODE = $null
foreach ($scale in 1, 1.25, 1.5, 2) {
    $job = Start-Process -FilePath ./node_modules/electron/dist/electron.exe -WindowStyle Hidden -ArgumentList "scripts/ryndai-ui-evidence.js", "--force-device-scale-factor=$scale" -Wait -PassThru
    if ($job.ExitCode -ne 0) { throw "Renderer check failed at scale $scale" }
}
~~~

An overflow flag may identify an intentionally scrollable masked key or an input kept at zero width for input methods. It does not automatically prove text was cut off. Check the matching image, effective size and visibility. Focus records the active DOM element at capture time. This is not a full keyboard or assistive technology audit.

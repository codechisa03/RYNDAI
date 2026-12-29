param([string]$Python = "python")
$ErrorActionPreference = "Stop"
Push-Location (Split-Path $PSScriptRoot -Parent)
try {
    & node scripts/check-lockfile.js
    if ($LASTEXITCODE) { throw "Lockfile check failed" }
    & node --test --test-isolation=none test/windows-drift.test.js test/pointer.test.js test/windows-pixels.test.js test/windows-handover.test.js
    if ($LASTEXITCODE) { throw "Pointer regression failed" }
    & node --test --test-isolation=none test/keyboard-approval.test.js
    if ($LASTEXITCODE) { throw "Approval regression failed" }
    & $Python -m pytest backend/tests -p no:cacheprovider -q
    if ($LASTEXITCODE) { throw "Backend regression failed" }
} finally {
    Pop-Location
}

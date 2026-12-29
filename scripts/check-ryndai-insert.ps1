# Opt-in Windows test. Only operate on a new unsaved PowerPoint window.
param([switch]$ActivateInsert)
$ErrorActionPreference = 'Stop'
if (Get-Process POWERPNT -ErrorAction SilentlyContinue) { throw 'PowerPoint is already running' }
Add-Type -AssemblyName UIAutomationClient,UIAutomationTypes,WindowsBase
Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public class RyndaiFocus {
  [DllImport("user32.dll")] public static extern IntPtr GetForegroundWindow();
}
"@
$python = Join-Path $env:LOCALAPPDATA 'Programs\Python\Python312\python.exe'
$root = Split-Path $PSScriptRoot
function Get-TestFrame {
  $probe = @'
import ctypes, sys
ctypes.windll.user32.SetProcessDPIAware()
from backend.vision.recorder import ScreenRecorder
from backend.automation.windows import WindowManager

source = 'win:' + sys.argv[1]
recorder = ScreenRecorder()
recorder.bind_source(session_id='test', source_id=source, revision=1)
frame = recorder.capture_once()
point = (int(sys.argv[2]), int(sys.argv[3]))
_, pid, box, _ = recorder.observation()
if not (box[0] <= point[0] < box[2] and box[1] <= point[1] < box[3]):
    raise RuntimeError('Insert lies outside the captured frame')
print(frame.width, frame.height, frame.dpi_scale, frame.image.convert('L').getextrema())
if sys.argv[4] == 'True' and not WindowManager().matches_source(source, pid, point):
    raise RuntimeError('Foreground or hit target changed')
'@
  $x = [Math]::Floor($bounds.X + $bounds.Width / 2)
  $y = [Math]::Floor($bounds.Y + $bounds.Height / 2)
  $result = & $python -c $probe "$handle" "$x" "$y" "$ActivateInsert"
  if ($LASTEXITCODE -ne 0) { throw 'Window capture failed' }
  Write-Output "Capture $result"
}
function Get-InsertTab {
  if ($ActivateInsert -and [RyndaiFocus]::GetForegroundWindow() -ne $handle) { throw 'Test window lost focus' }
  $window = [Windows.Automation.AutomationElement]::FromHandle($handle)
  $filter = [Windows.Automation.PropertyCondition]::new([Windows.Automation.AutomationElement]::NameProperty,'Insert')
  $tabs = @($window.FindAll([Windows.Automation.TreeScope]::Descendants,$filter) | Where-Object {
    $_.Current.ControlType -eq [Windows.Automation.ControlType]::TabItem -and $_.Current.IsEnabled -and !$_.Current.IsOffscreen
  })
  if ($tabs.Count -ne 1) { throw "Expected one visible Insert tab, found $($tabs.Count)" }
  return $tabs[0]
}
Push-Location $root
try {
  $ppt = New-Object -ComObject PowerPoint.Application
  if ($ppt.Presentations.Count -ne 0) { throw 'Unexpected existing presentation' }
  $deck = $ppt.Presentations.Add(-1)
  $null = $deck.Slides.Add(1,12)
  $view = $deck.Windows.Item(1)
  $ppt.Activate()
  $view.Activate()
  Start-Sleep -Milliseconds 1600
  $instances = @(Get-Process POWERPNT)
  if ($instances.Count -ne 1 -or !$instances[0].MainWindowHandle.ToInt64()) { throw 'Ambiguous PowerPoint window' }
  $handle = $instances[0].MainWindowHandle
  if ($handle.ToInt64() -ne $ppt.HWND) { throw 'Unverified document handle' }
  if ($ActivateInsert) {
    # Allow the new window to finish startup without forcing focus.
    $deadline = [DateTime]::UtcNow.AddSeconds(6)
    while ([RyndaiFocus]::GetForegroundWindow() -ne $handle -and [DateTime]::UtcNow -lt $deadline) {
      Start-Sleep -Milliseconds 100
    }
  }
  $tab = Get-InsertTab
  $bounds = $tab.Current.BoundingRectangle
  Get-TestFrame
  Write-Output "Insert bounds $bounds"
  if ($ActivateInsert) {
    $fresh = Get-InsertTab
    if ($fresh.Current.BoundingRectangle -ne $bounds -or $ppt.Presentations.Count -ne 1) { throw 'Target changed' }
    $pattern = $fresh.GetCurrentPattern([Windows.Automation.SelectionItemPattern]::Pattern)
    if ($pattern.Current.IsSelected -or [RyndaiFocus]::GetForegroundWindow() -ne $handle) { throw 'Unexpected state' }
    $pattern.Select()
    Start-Sleep -Milliseconds 500
    $after = Get-InsertTab
    if (!$after.GetCurrentPattern([Windows.Automation.SelectionItemPattern]::Pattern).Current.IsSelected) { throw 'Selection unverified' }
    Write-Output 'Insert selected once'
    $chartFilter = [Windows.Automation.PropertyCondition]::new([Windows.Automation.AutomationElement]::NameProperty,'Chart')
    $chart = @([Windows.Automation.AutomationElement]::FromHandle($handle).FindAll([Windows.Automation.TreeScope]::Descendants,$chartFilter) | Where-Object { !$_.Current.IsOffscreen -and $_.Current.IsEnabled })
    if ($chart.Count -ne 1) { throw 'Chart visibility unverified' }
    Write-Output 'Chart visible in Insert ribbon'
    Get-TestFrame
  }
} finally {
  if ($deck -and $deck.Slides.Count -eq 1 -and $deck.Slides.Item(1).Shapes.Count -eq 0) {
    $deck.Saved = -1
    $deck.Close()
  }
  if ($ppt -and $ppt.Presentations.Count -eq 0) { $ppt.Quit() }
  Pop-Location
}

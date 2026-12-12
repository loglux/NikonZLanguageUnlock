# Lint the whole project: PSScriptAnalyzer on the PowerShell, ruff on the Python.
# Usage:  pwsh -NoProfile -File lint.ps1 [-Quiet]
# Exit 1 if any finding remains.
param([switch]$Quiet)
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$total = 0

# ---- PowerShell ----
Import-Module PSScriptAnalyzer -ErrorAction SilentlyContinue
if (-not (Get-Command Invoke-ScriptAnalyzer -ErrorAction SilentlyContinue)) {
  Write-Error 'PSScriptAnalyzer not found. Install-Module PSScriptAnalyzer -Scope CurrentUser'; exit 2
}
$settings = Join-Path $root 'PSScriptAnalyzerSettings.psd1'
$ps = @()
foreach ($d in 'app', 'tests') {
  $p = Join-Path $root $d
  if (Test-Path $p) { $ps += Get-ChildItem $p -Filter *.ps1 -Recurse }
}
$ps += Get-Item (Join-Path $root 'lint.ps1')
foreach ($s in $ps) {
  $r = Invoke-ScriptAnalyzer -Path $s.FullName -Settings $settings
  if ($r) {
    Write-Host "`n$($s.Name):" -ForegroundColor Yellow
    $r | Select-Object Line, Severity, RuleName, Message | Format-Table -AutoSize -Wrap
    $total += $r.Count
  } elseif (-not $Quiet) { Write-Host "ok  $($s.Name)" -ForegroundColor DarkGray }
}

# ---- Python (ruff) ----
if (Get-Command ruff -ErrorAction SilentlyContinue) {
  $appPy = @(Get-ChildItem (Join-Path $root 'app') -Filter *.py -Recurse -ErrorAction SilentlyContinue)
  if ($appPy) {
    Write-Host "`nruff (app):" -ForegroundColor Cyan
    & ruff check @($appPy.FullName); if ($LASTEXITCODE -ne 0) { $total++ }
  }
} else { Write-Host "`nruff not found - skipping Python lint" -ForegroundColor DarkYellow }

Write-Host "`nTotal findings: $total"
if ($total) { exit 1 }
exit 0

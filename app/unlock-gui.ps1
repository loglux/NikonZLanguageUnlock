#Requires -Version 5
<# Nikon Z50 Language Unlock - WinForms GUI.
   Shows the camera, the config block, the language flag at offset 16, and which menu languages
   that flag exposes. Backend is the proven Python unlock.py (PTP over USB) from the NikonZ project
   - nothing is hardcoded about the camera; the flag and firmware are read live. Commit and Revert
   write to the camera and ask for confirmation first.
   -Screenshot <png> : render the window to a PNG and exit (for previews).
   -Demo [-DemoState locked|staged|unlocked|notfound] : sample data, no camera. #>
param(
  [string]$Screenshot,
  [switch]$Demo,
  [ValidateSet('locked', 'staged', 'unlocked', 'notfound')][string]$DemoState = 'locked',
  [switch]$AllowCommit
)
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
[Windows.Forms.Application]::EnableVisualStyles()

# ----------------------------------------------------------------------------
#  THEME  (single source of style for the whole app - never style controls ad-hoc)
# ----------------------------------------------------------------------------
$script:T = @{
  Bg        = [Drawing.Color]::FromArgb(244, 245, 247)
  Surface   = [Drawing.Color]::FromArgb(255, 255, 255)
  SurfAlt   = [Drawing.Color]::FromArgb(237, 239, 242)
  SurfAltHi = [Drawing.Color]::FromArgb(227, 230, 234)
  Border    = [Drawing.Color]::FromArgb(226, 229, 233)
  Text      = [Drawing.Color]::FromArgb(28, 32, 38)
  Sub       = [Drawing.Color]::FromArgb(120, 126, 134)
  Accent    = [Drawing.Color]::FromArgb(37, 99, 235)
  Success   = [Drawing.Color]::FromArgb(22, 160, 83)
  SuccessHi = [Drawing.Color]::FromArgb(18, 140, 72)
  Neutral   = [Drawing.Color]::FromArgb(134, 140, 148)
  Warn      = [Drawing.Color]::FromArgb(224, 138, 30)
  Danger    = [Drawing.Color]::FromArgb(214, 69, 69)
  DangerHi  = [Drawing.Color]::FromArgb(190, 55, 55)
  White     = [Drawing.Color]::White
}
$script:F = @{
  Head    = New-Object Drawing.Font('Segoe UI', 15.5, [Drawing.FontStyle]::Bold)
  Sub     = New-Object Drawing.Font('Segoe UI', 9)
  Section = New-Object Drawing.Font('Segoe UI', 8, [Drawing.FontStyle]::Bold)
  Caption = New-Object Drawing.Font('Segoe UI', 9)
  Value   = New-Object Drawing.Font('Segoe UI', 9.5, [Drawing.FontStyle]::Bold)
  Glyph   = New-Object Drawing.Font('Segoe UI', 11, [Drawing.FontStyle]::Bold)
  Mono    = New-Object Drawing.Font('Consolas', 10)
  Banner  = New-Object Drawing.Font('Segoe UI', 12, [Drawing.FontStyle]::Bold)
  Button  = New-Object Drawing.Font('Segoe UI', 9.5, [Drawing.FontStyle]::Bold)
  Lang    = New-Object Drawing.Font('Segoe UI', 10)
}

# ----------------------------------------------------------------------------
#  PURE HELPERS  (parsing + language mapping live in z50lib.ps1 so tests can cover them)
# ----------------------------------------------------------------------------
. (Join-Path $PSScriptRoot 'z50lib.ps1')

# ----------------------------------------------------------------------------
#  BACKEND  (self-contained: this project's own venv and unlock.py)
# ----------------------------------------------------------------------------
$script:ROOT = Split-Path -Parent $PSScriptRoot                       # this project's root
$script:PY = Join-Path $script:ROOT '.venv\Scripts\python.exe'
$script:UNLOCK = Join-Path $PSScriptRoot 'unlock.py'
$script:BACKUP = Join-Path $script:ROOT 'backup\backup.bin'

function Test-Backend { (Test-Path $script:PY) -and (Test-Path $script:UNLOCK) }

function Invoke-Unlock {
  # Run the venv python on unlock.py, return @{ Code; Text }. Never throws.
  param([string[]]$UnlockArgs)
  try {
    $out = & $script:PY -I $script:UNLOCK @UnlockArgs 2>&1 | ForEach-Object { "$_" }
    return @{ Code = $LASTEXITCODE; Text = ($out -join "`n") }
  } catch {
    return @{ Code = -1; Text = "$_" }
  }
}

function Get-Z50Status {
  # Returns a flat status hashtable. Real mode parses unlock.py output; Demo mode synthesizes it.
  if ($Demo) {
    $s = @{ Connected = $true; Model = 'Z 50'; Firmware = 'V2.60'; Usb = '04B0:0444'
      BlockSize = $Z50_BLOCK_SIZE; Flag = 0; Staged = $false; Counter = 1
      BackupExists = $true; Note = 'demo'
    }
    switch ($DemoState) {
      'staged' { $s.Flag = 0; $s.Staged = $true }
      'unlocked' { $s.Flag = 1; $s.Counter = 2 }
      'notfound' { $s = @{ Connected = $false } }
    }
    return $s
  }
  if (-not (Test-Backend)) { return @{ Connected = $false; Error = 'backend not found' } }
  $info = Invoke-Unlock @('info')
  if ($info.Code -ne 0) { return @{ Connected = $false; Error = $info.Text } }
  $s = @{ Connected = $true; Staged = $false; BackupExists = (Test-Path $script:BACKUP) }
  foreach ($kv in (ConvertFrom-Z50Info $info.Text).GetEnumerator()) { $s[$kv.Key] = $kv.Value }
  $read = Invoke-Unlock @('read', '--out', $script:BACKUP)
  if ($read.Code -eq 0) {
    foreach ($kv in (ConvertFrom-Z50Read $read.Text).GetEnumerator()) { $s[$kv.Key] = $kv.Value }
    $s.BackupExists = (Test-Path $script:BACKUP)
  }
  return $s
}

# ----------------------------------------------------------------------------
#  STYLED CONTROL FACTORIES  (the only place visual style is applied)
# ----------------------------------------------------------------------------
function New-Card([int]$x, [int]$y, [int]$w, [int]$h, [string]$title) {
  $card = New-Object Windows.Forms.Panel
  $card.Location = New-Object Drawing.Point($x, $y); $card.Size = New-Object Drawing.Size($w, $h); $card.BackColor = $script:T.Surface
  $card.Add_Paint({ param($s, $e)
      $e.Graphics.SmoothingMode = 'AntiAlias'
      $pen = New-Object Drawing.Pen($script:T.Border, 1); $e.Graphics.DrawRectangle($pen, 0, 0, $s.Width - 1, $s.Height - 1); $pen.Dispose()
    })
  if ($title) {
    $lab = New-Object Windows.Forms.Label; $lab.Text = $title.ToUpper(); $lab.Font = $script:F.Section; $lab.ForeColor = $script:T.Sub
    $lab.AutoSize = $true; $lab.Location = New-Object Drawing.Point(14, 10); $card.Controls.Add($lab)
  }
  $script:form.Controls.Add($card); return $card
}
function Add-Row($parent, [string]$cap, [int]$y, [string]$keyName, [switch]$mono) {
  $c = New-Object Windows.Forms.Label; $c.Text = $cap; $c.Font = $script:F.Caption; $c.ForeColor = $script:T.Sub; $c.AutoSize = $true; $c.Location = New-Object Drawing.Point(14, $y); $parent.Controls.Add($c)
  $v = New-Object Windows.Forms.Label; if ($mono) { $v.Font = $script:F.Mono } else { $v.Font = $script:F.Value }; $v.ForeColor = $script:T.Text; $v.AutoSize = $true; $v.Location = New-Object Drawing.Point(160, ($y - 1)); $parent.Controls.Add($v); $script:UI[$keyName] = $v
}
function Add-Step($parent, [string]$cap, [int]$y, [string]$key) {
  $g = New-Object Windows.Forms.Label; $g.Font = $script:F.Glyph; $g.ForeColor = $script:T.Neutral; $g.AutoSize = $true; $g.Text = [char]0x2022; $g.Location = New-Object Drawing.Point(16, ($y - 3)); $parent.Controls.Add($g); $script:UI["${key}G"] = $g
  $c = New-Object Windows.Forms.Label; $c.Text = $cap; $c.Font = $script:F.Caption; $c.ForeColor = $script:T.Sub; $c.AutoSize = $true; $c.Location = New-Object Drawing.Point(40, $y); $parent.Controls.Add($c)
  $v = New-Object Windows.Forms.Label; $v.Font = $script:F.Caption; $v.ForeColor = $script:T.Text; $v.AutoSize = $true; $v.Location = New-Object Drawing.Point(170, $y); $parent.Controls.Add($v); $script:UI["${key}V"] = $v
}
function Set-Step([string]$key, [string]$kind, [string]$text) {
  $g = $script:UI["${key}G"]; $v = $script:UI["${key}V"]; if (-not $g) { return }; $v.Text = $text
  switch ($kind) {
    'ok' { $g.Text = [char]0x2713; $g.ForeColor = $script:T.Success }
    'no' { $g.Text = [char]0x2717; $g.ForeColor = $script:T.Danger }
    default { $g.Text = [char]0x007E; $g.ForeColor = $script:T.Warn }
  }
}
function New-Button([string]$text, [int]$x, [int]$y, [string]$kind) {
  $b = New-Object Windows.Forms.Button; $b.Text = $text; $b.Size = New-Object Drawing.Size(148, 40); $b.Location = New-Object Drawing.Point($x, $y)
  $b.FlatStyle = 'Flat'; $b.FlatAppearance.BorderSize = 0; $b.Font = $script:F.Button; $b.Cursor = 'Hand'
  switch ($kind) {
    'primary' { $b.BackColor = $script:T.Success; $b.ForeColor = $script:T.White; $b.FlatAppearance.MouseOverBackColor = $script:T.SuccessHi }
    'danger' { $b.BackColor = $script:T.Danger; $b.ForeColor = $script:T.White; $b.FlatAppearance.MouseOverBackColor = $script:T.DangerHi }
    default { $b.BackColor = $script:T.SurfAlt; $b.ForeColor = $script:T.Text; $b.FlatAppearance.BorderSize = 1; $b.FlatAppearance.BorderColor = $script:T.Border; $b.FlatAppearance.MouseOverBackColor = $script:T.SurfAltHi }
  }
  $script:form.Controls.Add($b); return $b
}
function New-AppIcon {
  $bmp = New-Object Drawing.Bitmap(32, 32); $g = [Drawing.Graphics]::FromImage($bmp); $g.SmoothingMode = 'AntiAlias'; $g.Clear([Drawing.Color]::Transparent)
  $path = New-Object Drawing.Drawing2D.GraphicsPath; $r = 8
  $path.AddArc(0, 0, $r, $r, 180, 90); $path.AddArc(31 - $r, 0, $r, $r, 270, 90); $path.AddArc(31 - $r, 31 - $r, $r, $r, 0, 90); $path.AddArc(0, 31 - $r, $r, $r, 90, 90); $path.CloseAllFigures()
  $bg = New-Object Drawing.SolidBrush($script:T.Accent); $g.FillPath($bg, $path); $bg.Dispose()
  # a small white globe (language / region), no glyphs
  $pen = New-Object Drawing.Pen($script:T.White, 2)
  $g.DrawEllipse($pen, 8, 8, 16, 16)    # outline
  $g.DrawEllipse($pen, 13, 8, 6, 16)    # meridian
  $g.DrawLine($pen, 8, 16, 24, 16)      # equator
  $pen.Dispose(); $g.Dispose()
  return [Drawing.Icon]::FromHandle($bmp.GetHicon())
}

# ----------------------------------------------------------------------------
#  WINDOW
# ----------------------------------------------------------------------------
$script:form = New-Object Windows.Forms.Form
$script:form.Text = 'Nikon Z50 Language Unlock'; $script:form.ClientSize = New-Object Drawing.Size(520, 928)
$script:form.StartPosition = 'CenterScreen'; $script:form.BackColor = $script:T.Bg; $script:form.Font = $script:F.Sub
$script:form.FormBorderStyle = 'FixedSingle'; $script:form.MaximizeBox = $false
try { $script:form.Icon = New-AppIcon } catch { Write-Verbose "app icon unavailable: $_" }
$script:UI = @{}

$hdr = New-Object Windows.Forms.Label; $hdr.Text = 'Nikon Z50 Language Unlock'; $hdr.Font = $script:F.Head; $hdr.ForeColor = $script:T.Text; $hdr.AutoSize = $true; $hdr.Location = New-Object Drawing.Point(24, 18); $script:form.Controls.Add($hdr)
$sub = New-Object Windows.Forms.Label; $sub.Text = 'China-region  ->  full menu languages   -   USB (PTP)'; $sub.Font = $script:F.Sub; $sub.ForeColor = $script:T.Sub; $sub.AutoSize = $true; $sub.Location = New-Object Drawing.Point(26, 50); $script:form.Controls.Add($sub)

# status pill
$script:pill = New-Object Windows.Forms.Panel; $script:pill.Location = New-Object Drawing.Point(24, 80); $script:pill.Size = New-Object Drawing.Size(472, 46); $script:pill.BackColor = $script:T.Neutral
$script:pill.Add_Paint({ param($s, $e)
    $e.Graphics.SmoothingMode = 'AntiAlias'
    $br = New-Object Drawing.SolidBrush([Drawing.Color]::FromArgb(210, 255, 255, 255)); $e.Graphics.FillEllipse($br, 18, ($s.Height / 2 - 5), 10, 10); $br.Dispose()
  })
$script:form.Controls.Add($script:pill)
$script:pillLbl = New-Object Windows.Forms.Label; $script:pillLbl.Font = $script:F.Banner; $script:pillLbl.ForeColor = $script:T.White; $script:pillLbl.TextAlign = 'MiddleLeft'
$script:pillLbl.Location = New-Object Drawing.Point(40, 0); $script:pillLbl.Size = New-Object Drawing.Size(428, 46); $script:pill.Controls.Add($script:pillLbl)

# Analysis: the step-by-step chain that produces the verdict
$cardA = New-Card 24 140 472 180 'Analysis  (why this verdict)'
Add-Step $cardA 'Camera connected' 36 'sCam'
Add-Step $cardA 'Model / firmware' 66 'sModel'
Add-Step $cardA 'Config block read' 96 'sBlock'
Add-Step $cardA 'Language flag [16]' 126 'sFlag'
Add-Step $cardA 'Backup saved' 156 'sBackup'

# raw facts
$card1 = New-Card 24 332 472 100 'Camera  (device)'
Add-Row $card1 'Model' 34 'model'
Add-Row $card1 'Firmware' 56 'fw'
Add-Row $card1 'USB id' 78 'usb' -mono
$card2 = New-Card 24 444 472 100 'Config block'
Add-Row $card2 'Block size' 34 'size' -mono
Add-Row $card2 'Flag [offset 16]' 56 'flag' -mono
Add-Row $card2 'Write counter' 78 'counter' -mono

# languages exposed by the current flag
$cardL = New-Card 24 556 472 150 'Menu languages  (exposed by the flag)'
$script:langLbl = New-Object Windows.Forms.Label; $script:langLbl.Font = $script:F.Lang; $script:langLbl.ForeColor = $script:T.Text
$script:langLbl.Location = New-Object Drawing.Point(16, 34); $script:langLbl.Size = New-Object Drawing.Size(442, 86); $cardL.Controls.Add($script:langLbl)
$script:langCount = New-Object Windows.Forms.Label; $script:langCount.Font = $script:F.Sub; $script:langCount.ForeColor = $script:T.Sub
$script:langCount.Location = New-Object Drawing.Point(16, 124); $script:langCount.Size = New-Object Drawing.Size(442, 20); $cardL.Controls.Add($script:langCount)

$note = New-Object Windows.Forms.Label; $note.Text = 'Enable stages the flag without saving (preview in the menu). Commit writes it permanently; Revert restores the locked set. Firmware is never touched.'; $note.Font = $script:F.Sub; $note.ForeColor = $script:T.Sub; $note.Location = New-Object Drawing.Point(24, 714); $note.Size = New-Object Drawing.Size(472, 30); $script:form.Controls.Add($note)

$btnInfo = New-Button 'Info' 24 748 'secondary'
$btnRead = New-Button 'Read backup' 186 748 'secondary'
$btnRefresh = New-Button 'Refresh' 348 748 'secondary'
$btnEnable = New-Button 'Enable (stage)' 24 796 'primary'
$btnCommit = New-Button 'Commit' 186 796 'danger'
$btnRevert = New-Button 'Revert' 348 796 'secondary'

$log = New-Object Windows.Forms.TextBox; $log.Multiline = $true; $log.ReadOnly = $true; $log.ScrollBars = 'Vertical'; $log.BorderStyle = 'FixedSingle'; $log.BackColor = $script:T.Surface; $log.ForeColor = $script:T.Sub; $log.Font = $script:F.Mono
$log.Location = New-Object Drawing.Point(24, 844); $log.Size = New-Object Drawing.Size(472, 68); $script:form.Controls.Add($log)
function Write-GuiLog([string]$m) { $log.AppendText(('{0}  {1}{2}' -f (Get-Date -Format HH:mm:ss), $m, "`r`n")) }

# ----------------------------------------------------------------------------
#  STATE / ACTIONS
# ----------------------------------------------------------------------------
$script:state = @{ flag = $null; staged = $false }
function Set-Pill([string]$text, [Drawing.Color]$color) { $script:pill.BackColor = $color; $script:pillLbl.Text = $text; $script:pill.Invalidate() }
function Set-Languages([int]$flag, [bool]$staged) {
  $list = Get-Z50LanguageSet -Flag $flag -Staged:$staged
  $script:langLbl.Text = ($list -join '   ')
  $extra = if ($flag -eq 1 -or $staged) { '  (+ others)' } else { '' }
  $script:langCount.Text = ('{0} languages{1}{2}' -f $list.Count, $extra, $(if ($staged -and $flag -ne 1) { '   - staged, not saved' } else { '' }))
}
function Set-ActionsEnabled([bool]$on) {
  foreach ($b in @($btnRead, $btnEnable, $btnCommit, $btnRevert)) {
    $b.Enabled = $on
    if (-not $on) { $b.BackColor = $script:T.SurfAlt; $b.ForeColor = $script:T.Sub }
  }
  if ($on) {
    $btnEnable.BackColor = $script:T.Success; $btnEnable.ForeColor = $script:T.White
    $btnCommit.BackColor = $script:T.Danger; $btnCommit.ForeColor = $script:T.White
    $btnRead.ForeColor = $script:T.Text; $btnRevert.ForeColor = $script:T.Text
  }
}
function Update-Ui {
  $s = Get-Z50Status
  if (-not $s.Connected) {
    foreach ($k in 'model', 'fw', 'usb', 'size', 'flag', 'counter') { $script:UI[$k].Text = '-' }
    Set-Step 'sCam' 'no' 'no Nikon camera on USB'
    foreach ($k in 'sModel', 'sBlock', 'sFlag', 'sBackup') { Set-Step $k 'wait' '-' }
    Set-Languages 0 $false; $script:langLbl.Text = '-'; $script:langCount.Text = '-'
    Set-Pill 'CAMERA NOT FOUND  -  connect the Z50 over USB' $script:T.Neutral
    Set-ActionsEnabled $false
    if ($s.Error) { Write-GuiLog ("backend: {0}" -f ($s.Error -split "`n")[0]) }
    return
  }
  Set-ActionsEnabled $true
  # facts
  $script:UI.model.Text = $s.Model; $script:UI.fw.Text = $s.Firmware; $script:UI.usb.Text = $(if ($s.Usb) { $s.Usb } else { '-' })
  $script:UI.size.Text = $(if ($s.BlockSize) { "$($s.BlockSize) bytes" } else { '-' })
  $script:UI.flag.Text = $(if ($null -ne $s.Flag) { ('0x{0:X2}  ({1})' -f $s.Flag, $(if ($s.Flag -eq 1) { 'unlocked' } else { 'locked' })) } else { '-' })
  $script:UI.counter.Text = $(if ($null -ne $s.Counter) { "$($s.Counter)" } else { '-' })
  $script:state.flag = $s.Flag; $script:state.staged = [bool]$s.Staged
  # checklist
  Set-Step 'sCam' 'ok' 'Nikon USB device present'
  if ($s.Model) { Set-Step 'sModel' 'ok' ("{0}  {1}" -f $s.Model, $s.Firmware) } else { Set-Step 'sModel' 'wait' 'unknown' }
  if ($s.BlockSize -eq $Z50_BLOCK_SIZE) { Set-Step 'sBlock' 'ok' "$($s.BlockSize) bytes" }
  elseif ($s.BlockSize) { Set-Step 'sBlock' 'wait' "$($s.BlockSize) bytes (unexpected)" }
  else { Set-Step 'sBlock' 'wait' 'not read yet' }
  if ($s.Flag -eq 1) { Set-Step 'sFlag' 'ok' 'unlocked (0x01)' }
  elseif ($s.Staged) { Set-Step 'sFlag' 'wait' 'staged 0x01 - not saved' }
  else { Set-Step 'sFlag' 'no' 'locked (0x00)' }
  if ($s.BackupExists) { Set-Step 'sBackup' 'ok' 'backup.bin present' } else { Set-Step 'sBackup' 'no' 'no backup yet - Read first' }
  # languages
  Set-Languages ([int]$s.Flag) ([bool]$s.Staged)
  # verdict
  if ($s.Flag -eq 1) { Set-Pill 'UNLOCKED  -  full language set is active' $script:T.Success }
  elseif ($s.Staged) { Set-Pill 'STAGED  -  languages previewable; Commit to keep' $script:T.Accent }
  else { Set-Pill 'LOCKED  -  only Chinese + English; press Enable' $script:T.Warn }
}

function Confirm-Write([string]$title, [string]$body) {
  $r = [Windows.Forms.MessageBox]::Show($body, $title, 'YesNo', 'Warning')
  return ($r -eq 'Yes')
}

$btnRefresh.Add_Click({ $script:form.Cursor = 'WaitCursor'; try { Update-Ui; Write-GuiLog 'refreshed' } finally { $script:form.Cursor = 'Default' } })
$btnInfo.Add_Click({
    if ($Demo) { Write-GuiLog 'demo: Z 50  firmware V2.60'; return }
    $r = Invoke-Unlock @('info'); Write-GuiLog (($r.Text -split "`n")[0]); Update-Ui
  })
$btnRead.Add_Click({
    if ($Demo) { Write-GuiLog 'demo: config block 131068 bytes, flag[16]=0x00, backup saved'; Update-Ui; return }
    New-Item -ItemType Directory -Force (Split-Path $script:BACKUP) | Out-Null
    $r = Invoke-Unlock @('read', '--out', $script:BACKUP); Write-GuiLog (($r.Text -split "`n")[0]); Update-Ui
  })
$btnEnable.Add_Click({
    if ($Demo) { Write-GuiLog 'demo: staged flag[16]=0x01 (NOT committed)'; $script:DemoState = 'staged'; Update-Ui; return }
    $r = Invoke-Unlock @('enable'); Write-GuiLog (($r.Text -split "`n")[0]); Update-Ui
  })
$btnCommit.Add_Click({
    if (-not (Confirm-Write 'Commit to camera', "This permanently writes flag[16]=0x01 to the camera and increments the write counter.`n`nMake sure a backup exists. Continue?")) { return }
    if ($Demo) { Write-GuiLog 'demo: COMMITTED flag[16]=0x01'; $script:DemoState = 'unlocked'; Update-Ui; return }
    if (-not $AllowCommit) { Write-GuiLog 'refused: start with -AllowCommit to permit a real commit'; return }
    $r = Invoke-Unlock @('enable', '--commit'); Write-GuiLog (($r.Text -split "`n")[0]); Update-Ui
  })
$btnRevert.Add_Click({
    if (-not (Confirm-Write 'Revert on camera', "This writes flag[16]=0x00 back (locked: Chinese + English) and increments the write counter.`n`nContinue?")) { return }
    if ($Demo) { Write-GuiLog 'demo: reverted flag[16]=0x00'; $script:DemoState = 'locked'; Update-Ui; return }
    if (-not $AllowCommit) { Write-GuiLog 'refused: start with -AllowCommit to permit a real write'; return }
    $r = Invoke-Unlock @('disable', '--commit'); Write-GuiLog (($r.Text -split "`n")[0]); Update-Ui
  })

Update-Ui
if ($Demo) { Write-GuiLog "demo mode ($DemoState) - no camera accessed" }
elseif (-not (Test-Backend)) { Write-GuiLog 'backend not found - create the venv (see README) or check app\unlock.py' }
else { Write-GuiLog ('ready - commits ' + $(if ($AllowCommit) { 'allowed' } else { 'locked (pass -AllowCommit to permit)' })) }

if ($Screenshot) {
  $script:form.Opacity = 0; $script:form.ShowInTaskbar = $false; $script:form.Show(); [Windows.Forms.Application]::DoEvents(); Start-Sleep -Milliseconds 450; [Windows.Forms.Application]::DoEvents()
  $bmp = New-Object Drawing.Bitmap($script:form.Width, $script:form.Height); $script:form.DrawToBitmap($bmp, (New-Object Drawing.Rectangle(0, 0, $script:form.Width, $script:form.Height)))
  $bmp.Save($Screenshot, [Drawing.Imaging.ImageFormat]::Png); $script:form.Close(); Write-Output "saved $Screenshot"
} else { [void]$script:form.ShowDialog() }

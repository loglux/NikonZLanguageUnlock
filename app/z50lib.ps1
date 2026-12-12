<# z50lib.ps1 - pure helpers for the Nikon Z50 Language Unlock GUI.
   No WinForms, no I/O, no side effects: just parsing unlock.py text and mapping the flag to a
   language set. Dot-sourced by unlock-gui.ps1 and exercised directly by tests/z50lib.Tests.ps1. #>

# Config block size the camera returns: 0x1FFFC bytes. The language flag lives at offset 16.
$Z50_BLOCK_SIZE = 131068
$Z50_FLAG_OFFSET = 16

function Get-Z50Constants {
  # The two config-block constants, so callers (and tests) can read them without touching globals.
  return @{ BlockSize = $Z50_BLOCK_SIZE; FlagOffset = $Z50_FLAG_OFFSET }
}

function Get-Z50LanguageSet {
  # The menu languages the flag exposes. flag 0 (or nothing staged) = the locked China-region pair;
  # flag 1, or a staged-but-uncommitted 1, = the full set. Representative list, confirmed on V2.60.
  param([int]$Flag, [switch]$Staged)
  $locked = @('English', 'Chinese (Simplified)')
  $full = @(
    'English', 'Russian', 'Ukrainian', 'Czech', 'Polish', 'Hungarian', 'German',
    'French', 'Italian', 'Spanish', 'Portuguese', 'Dutch', 'Danish', 'Norwegian',
    'Finnish', 'Swedish', 'Turkish', 'Greek', 'Arabic', 'Hebrew',
    'Chinese (Simplified)', 'Chinese (Traditional)', 'Japanese', 'Korean', 'Thai'
  )
  if ($Flag -eq 1 -or $Staged) { return $full } else { return $locked }
}

function ConvertFrom-Z50Info {
  # Parse `unlock.py info` text into @{ Model; Firmware; Usb }. Missing fields are simply absent.
  param([string]$Text)
  $r = @{}
  if (-not $Text) { return $r }
  $m = [regex]::Match($Text, 'Z\s*\d+'); if ($m.Success) { $r.Model = $m.Value }
  $m = [regex]::Match($Text, '[VC]\s*\d+\.\d+'); if ($m.Success) { $r.Firmware = ($m.Value -replace '\s', '') }
  $m = [regex]::Match($Text, '04[Bb]0:[0-9A-Fa-f]{4}'); if ($m.Success) { $r.Usb = $m.Value.ToUpper() }
  return $r
}

function ConvertFrom-Z50Read {
  # Parse `unlock.py read` text into @{ BlockSize; Flag; Counter }. Missing fields are simply absent.
  param([string]$Text)
  $r = @{}
  if (-not $Text) { return $r }
  $m = [regex]::Match($Text, '(\d{4,})\s*bytes'); if ($m.Success) { $r.BlockSize = [int]$m.Groups[1].Value }
  $m = [regex]::Match($Text, 'flag\[16\]\s*=\s*0x([0-9A-Fa-f]{2})'); if ($m.Success) { $r.Flag = [Convert]::ToInt32($m.Groups[1].Value, 16) }
  $m = [regex]::Match($Text, '0x1FFF8\s*[=:]\s*(\d+)'); if ($m.Success) { $r.Counter = [int]$m.Groups[1].Value }
  return $r
}

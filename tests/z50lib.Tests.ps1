# Pester tests for app/z50lib.ps1 (pure helpers). Run:  Invoke-Pester tests
BeforeAll { . (Join-Path $PSScriptRoot '..' 'app' 'z50lib.ps1') }

Describe 'Get-Z50LanguageSet' {
  It 'returns the locked China pair for flag 0' {
    $r = Get-Z50LanguageSet -Flag 0
    $r.Count | Should -Be 2
    $r | Should -Contain 'English'
    $r | Should -Not -Contain 'Russian'
  }
  It 'returns the full set for flag 1' {
    $r = Get-Z50LanguageSet -Flag 1
    $r.Count | Should -BeGreaterThan 20
    $r | Should -Contain 'Russian'
    $r | Should -Contain 'Hebrew'
  }
  It 'treats a staged (uncommitted) flag as unlocked' {
    (Get-Z50LanguageSet -Flag 0 -Staged).Count | Should -BeGreaterThan 20
  }
}

Describe 'ConvertFrom-Z50Info' {
  It 'parses model, firmware and USB id' {
    $r = ConvertFrom-Z50Info 'Z 50  firmware V2.60  (04B0:0444)'
    $r.Model | Should -Be 'Z 50'
    $r.Firmware | Should -Be 'V2.60'
    $r.Usb | Should -Be '04B0:0444'
  }
  It 'returns an empty table on unrelated text' {
    (ConvertFrom-Z50Info 'nothing to see').Keys.Count | Should -Be 0
  }
}

Describe 'ConvertFrom-Z50Read' {
  It 'parses block size, flag and counter' {
    $r = ConvertFrom-Z50Read 'config block: 131068 bytes, flag[16]=0x00; counter at 0x1FFF8 = 1'
    $r.BlockSize | Should -Be 131068
    $r.Flag | Should -Be 0
    $r.Counter | Should -Be 1
  }
  It 'reads an unlocked flag value' {
    (ConvertFrom-Z50Read 'flag[16]=0x01').Flag | Should -Be 1
  }
}

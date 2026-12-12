@{
    # PSScriptAnalyzer settings for the single-file WinForms PS tool here (app/unlock-gui.ps1) and its
    # pure helper (app/z50lib.ps1). Same convention as the sibling Loglux PS projects: excluded rules
    # were judged noise for a single interactive GUI script (never dot-sourced as a module, never
    # exporting cmdlets); everything else stays on.
    ExcludeRules = @(
        'PSUseShouldProcessForStateChangingFunctions', # private helpers, not public advanced functions
        'PSUseSingularNouns',                          # Get-Languages etc - plural reads right
        'PSUseApprovedVerbs',                          # Set-Step / Update-Ui - never exported, reads fine
        'PSAvoidUsingPositionalParameters',            # New-Object / local factories called positionally - the idiom here
        'PSAvoidUsingWriteHost'                        # lint.ps1 is a console tool - coloured Write-Host is right
    )
}

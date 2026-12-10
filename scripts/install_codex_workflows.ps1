param(
    [string]$CodexHome = $(if ($env:CODEX_HOME) { $env:CODEX_HOME } else { Join-Path $env:USERPROFILE '.codex' })
)

$ErrorActionPreference = 'Stop'
$repoRoot = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '..')).Path
$skillRoot = Join-Path $CodexHome 'skills'
New-Item -ItemType Directory -Path $skillRoot -Force | Out-Null

$sources = @(
    (Join-Path $repoRoot '.agents\skills\caveman')
)
$superpowersRoot = Join-Path $repoRoot '.codex-plugin\skills'
$sources += @(Get-ChildItem -LiteralPath $superpowersRoot -Directory | ForEach-Object { $_.FullName })

$installed = @()
$preserved = @()
foreach ($source in $sources) {
    $name = Split-Path -Leaf $source
    $target = Join-Path $skillRoot $name
    if (-not (Test-Path -LiteralPath (Join-Path $source 'SKILL.md'))) {
        throw "Missing vendored skill: $source"
    }
    if (Test-Path -LiteralPath $target) {
        if (-not (Test-Path -LiteralPath (Join-Path $target 'SKILL.md'))) {
            throw "Existing skill directory has no SKILL.md: $target"
        }
        $preserved += $name
        continue
    }
    Copy-Item -LiteralPath $source -Destination $target -Recurse
    $installed += $name
}

$globalAgents = Join-Path $CodexHome 'AGENTS.md'
$startMarker = '<!-- VEBAY_CODEX_WORKFLOWS_BEGIN -->'
$endMarker = '<!-- VEBAY_CODEX_WORKFLOWS_END -->'
$block = @'
<!-- VEBAY_CODEX_WORKFLOWS_BEGIN -->
At the start of every Codex chat, read `skills/using-superpowers/SKILL.md` and `skills/caveman/SKILL.md` from this Codex home. Apply the relevant Superpowers skills before acting and use Caveman's concise style in the user's language. Keep technical facts, evidence, and explicit requirements intact. If the user says "stop caveman" or asks for another style, follow that request. Repository AGENTS.md instructions and the current user's request take precedence.
<!-- VEBAY_CODEX_WORKFLOWS_END -->
'@
if (Test-Path -LiteralPath $globalAgents) {
    $existing = Get-Content -LiteralPath $globalAgents -Raw
    if ($existing.Contains($startMarker) -and -not $existing.Contains($endMarker)) {
        throw "Incomplete VEBAY workflow block in $globalAgents"
    }
    if (-not $existing.Contains($startMarker)) {
        Add-Content -LiteralPath $globalAgents -Value "`r`n$block" -Encoding UTF8
    }
} else {
    Set-Content -LiteralPath $globalAgents -Value $block -Encoding UTF8
}

Write-Output "Codex home: $CodexHome"
Write-Output "Installed skills: $($installed -join ', ')"
Write-Output "Preserved skills: $($preserved -join ', ')"
Write-Output "Global instructions: $globalAgents"

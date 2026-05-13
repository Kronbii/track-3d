# Install this repo as a Claude Code skill on native Windows (PowerShell).
# Creates a symlink (or junction fallback): %USERPROFILE%\.claude\skills\track-3d
#
# Symlinks on Windows require either:
#   - Running as Administrator, OR
#   - Developer Mode enabled (Settings -> System -> For developers)
# If neither is available, this script falls back to a directory junction,
# which doesn't need elevation and works identically for our purposes.

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$SkillsDir = Join-Path $HOME ".claude\skills"
$Target    = Join-Path $SkillsDir "track-3d"

if (-not (Test-Path $SkillsDir)) {
    New-Item -ItemType Directory -Path $SkillsDir -Force | Out-Null
}

if (Test-Path $Target) {
    $item = Get-Item $Target -Force
    if ($item.LinkType -in @("SymbolicLink", "Junction")) {
        $existing = @($item.Target)[0]
        if ($existing -eq $ScriptDir) {
            Write-Host "Already installed: $Target -> $ScriptDir"
            exit 0
        }
        Write-Host "Replacing existing link (was -> $existing)"
        Remove-Item $Target -Force
    } else {
        Write-Error "$Target exists and is not a link. Remove it manually if you're sure."
        exit 1
    }
}

try {
    New-Item -ItemType SymbolicLink -Path $Target -Target $ScriptDir -ErrorAction Stop | Out-Null
    Write-Host "Installed (symlink): $Target -> $ScriptDir"
} catch {
    Write-Host "Symlink failed (needs Admin or Developer Mode). Falling back to junction..."
    cmd /c mklink /J "`"$Target`"" "`"$ScriptDir`"" | Out-Null
    if (Test-Path $Target) {
        Write-Host "Installed (junction): $Target -> $ScriptDir"
    } else {
        Write-Error "Failed to create link."
        exit 1
    }
}

Write-Host "Restart Claude Code (or start a fresh session) to pick up the skill."

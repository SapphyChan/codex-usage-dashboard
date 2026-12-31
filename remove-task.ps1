$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$sha = [System.Security.Cryptography.SHA256]::Create()
try {
    $hash = [BitConverter]::ToString($sha.ComputeHash([Text.Encoding]::UTF8.GetBytes($root))).Replace('-','').Substring(0,12)
} finally { $sha.Dispose() }
$taskName = "CodexLocalUsage-$hash"
Unregister-ScheduledTask -TaskName $taskName -Confirm:$false
Write-Output "Removed scheduled task: $taskName"

# One pilot session for the owner: unlock with the share in the clipboard, grant an issue task, put the request
# for the agent in the clipboard, and on Enter stop the pilot and resume the runners. Owner only.
param(
    [Parameter(Mandatory)][long]$RepositoryId,
    [string]$Dir,  # where the share file lives for a moment; default: above the checkout
    [string]$Name = "pilot",
    [string]$RunnerPattern = "^github-.*runner",
    [string]$Cap
)
if (-not $Cap) { $Cap = Join-Path $PSScriptRoot "cap.py" }
if (-not $Dir) { $Dir = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent }
$share = Join-Path ([IO.Path]::GetFullPath($Dir)) "share-session"

$secret = "$(Get-Clipboard -Raw)".Trim()
if ($secret -notmatch "^[A-Za-z0-9+/]{43}=$") { Write-Warning "Copy the pilot's unseal share first."; exit 2 }
if (Test-Path -LiteralPath $share) { Write-Warning "$share already exists. Delete it first."; exit 2 }
$running = @(docker ps --format "{{.Names}}")
if ($LASTEXITCODE -ne 0) { Write-Warning "Docker did not answer. Nothing was changed."; exit 1 }
$runners = @($running -match $RunnerPattern)
if ($runners.Count) {
    docker pause $runners
    if ($LASTEXITCODE -ne 0) { Write-Warning "Could not pause the runners. Nothing else was done."; exit 1 }
}

$code = 1
try {
    Set-Content -LiteralPath $share $secret -NoNewline -Encoding ascii
    Set-Clipboard " "
    py -B $Cap --name $Name start --share-file $share
    $started = $LASTEXITCODE -eq 0
    Remove-Item -LiteralPath $share
    if (-not $started) { throw "The pilot did not unlock. Is it the current share?" }
    $printed = @(py -B $Cap --name $Name grant --repository-id $RepositoryId --issues --hours 0.5)  # all of it: cutting the pipe fails the command
    $task = "$($printed[0])".Trim()
    if ($LASTEXITCODE -ne 0 -or $task -notmatch "^task-") { throw "grant failed" }
    Set-Clipboard "Use the cap tools to list the open issues and read them. task: $task, repository_id: $RepositoryId"
    Write-Host "`nReady. Paste into Claude (the request is in the clipboard)."
    Read-Host "Press Enter here when it is done" | Out-Null
    $code = 0
} catch {
    Write-Warning "$_"
} finally {
    if (Test-Path -LiteralPath $share) { Remove-Item -LiteralPath $share -ErrorAction SilentlyContinue }
    if (Test-Path -LiteralPath $share) { Write-Warning "Delete $share yourself."; $code = 1 }
    py -B $Cap --name $Name stop
    if ($LASTEXITCODE -ne 0) {
        Write-Warning "The pilot did not stop. The runners stay paused: stop it, then docker unpause $runners"
        $code = 1
    } elseif ($runners.Count) {
        docker unpause $runners
        if ($LASTEXITCODE -ne 0) { Write-Warning "Resume them yourself: docker unpause $runners"; $code = 1 }
    }
}
if ($code -ne 0) { Read-Host "Press Enter to close" | Out-Null }
exit $code

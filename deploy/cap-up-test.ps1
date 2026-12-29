<#
Windows test of cap-up.ps1 against a disposable instance with a synthetic value. CI is Linux and does not run it.
It needs Docker and `py`, overwrites the clipboard, and removes what it creates.
#>
$root = Join-Path $env:TEMP ("cap-up-test-" + [guid]::NewGuid().ToString("N").Substring(0, 8))
$repository = Split-Path -Parent $PSScriptRoot
$name = "uptest"
$failures = 0
function Check($label, $ok) {
    if ($ok) { Write-Host "PASS $label" } else { Write-Host "FAIL $label"; $script:failures++ }
}
if (docker volume ls -q --filter "name=cap-live-$name") { Write-Host "an instance named $name already exists"; exit 2 }
New-Item -ItemType Directory -Force "$root\project\compose" | Out-Null
# cap-up.ps1 is run through a link beside cap.json, so that its default folders are what is tested.
cmd /c mklink /J "$root\code" "$repository" | Out-Null
$cap = "$root\code\deploy\cap.py"
$compose = @(
    "name: capuptest", "services:", "  probe:", "    image: alpine:3.20", "    profiles: [all]", "    command: sleep 300",
    "    network_mode: none", '    environment: {T: "${A_TOKEN}"}')
Set-Content "$root\project\compose\docker-compose.yml" $compose -Encoding ascii
Set-Content "$root\project\.env" "A_TOKEN=synthetic-from-cap" -Encoding ascii
Set-Content "$root\cap.json" '{"project":"uptest","secrets":["A_TOKEN"]}' -Encoding ascii

function Up($service, $share) {
    Set-Clipboard $share
    powershell -NoProfile -ExecutionPolicy Bypass -File "$root\code\deploy\cap-up.ps1" $service -Name $name -RunnerPattern "^uptest-runner" | Out-Host
    return $LASTEXITCODE
}
function Clean($label) {
    Check "$label`: share file removed" (-not (Test-Path "$root\share"))
    Check "$label`: clipboard cleared" (-not "$(Get-Clipboard -Raw)".Trim())
    Check "$label`: runner resumed" ((docker inspect -f '{{.State.Status}}' uptest-runner) -eq "running")
    Check "$label`: instance stopped" (-not (docker ps -q --filter "name=cap-live-$name"))
}

Push-Location "$root\project"
try {
    docker run -d --name uptest-runner alpine:3.20 sleep 900 | Out-Null
    # Recorded live: Docker keeps only the latest events, and a busy host drops these before the end.
    $watch = Start-Job { docker events --filter container=uptest-runner --format "{{.Action}}" }
    py -B $cap --name $name init --share-file "$root\share0"
    py -B $cap --name $name secret import --manifest "$root\cap.json" --from ".env"
    py -B $cap --name $name stop
    Set-Content ".env" "A_TOKEN=synthetic-from-file" -Encoding ascii
    $good = Get-Content "$root\share0" -Raw

    Check "success: exit code" ((Up "probe" $good) -eq 0)
    $environment = docker inspect -f '{{json .Config.Env}}' capuptest-probe-1
    Check "success: the value is CAP's, not the file's" ([bool]($environment -match "synthetic-from-cap"))
    Clean "success"
    Check "unknown service: exit code" ((Up "no-such-service" $good) -eq 1)
    Clean "unknown service"
    Check "wrong share: exit code" ((Up "probe" "wrong-share") -eq 1)
    Clean "wrong share"
    # An instance that will not stop: cap-up.ps1 beside a stand-in cap.py, so nothing real is left running.
    New-Item -ItemType Directory -Force "$root\stuck\deploy" | Out-Null
    Copy-Item "$PSScriptRoot\cap-up.ps1" "$root\stuck\deploy"
    Set-Content "$root\stuck\deploy\cap.py" @(
        "import sys", "print('task-stand-in') if 'grant' in sys.argv else None",
        "sys.exit(1 if sys.argv[-1] == 'stop' else 0)") -Encoding ascii
    Set-Clipboard $good
    powershell -NoProfile -ExecutionPolicy Bypass -File "$root\stuck\deploy\cap-up.ps1" probe -Dir $root -Name $name -RunnerPattern "^uptest-runner" | Out-Host
    Check "stop fails: exit code" ($LASTEXITCODE -eq 1)
    Check "stop fails: runner stays paused" ((docker inspect -f '{{.State.Status}}' uptest-runner) -eq "paused")
    Check "stop fails: share file removed" (-not (Test-Path "$root\share"))
    Check "stop fails: clipboard cleared" (-not "$(Get-Clipboard -Raw)".Trim())
    docker unpause uptest-runner | Out-Null

    Start-Sleep 3
    $pauses = @(Receive-Job $watch | Where-Object { $_ -eq "pause" }).Count
    Check "the runner was paused in each of the four runs" ($pauses -eq 4)
}
finally {
    Pop-Location
    if ($watch) { Stop-Job $watch; Remove-Job $watch }
    docker rm -f uptest-runner capuptest-probe-1 2>$null | Out-Null
    py -B $cap --name $name destroy --yes | Out-Null
    cmd /c rmdir "$root\code"
    if (-not (Test-Path "$root\code")) { Remove-Item -Recurse -Force $root }
}
Write-Host "DONE failed=$failures"
exit $failures

# Owner only: CAP on the VPS (docs/security/vps-real-secrets.md). No agent runs this.
#   vps-owner.ps1            first setup: asks for the two values, then gives you the unseal share
#   vps-owner.ps1 -Set NAME  asks you to copy the value, then stores it in CAP
#   vps-owner.ps1 -Rotate NAMESPACE/SECRET -Entry NAME
#                            new value of a migrated Secret: stored, copied, its services restarted
#   vps-owner.ps1 -Renew     new grants for the declared actions (they last at most 90 days)
#   vps-owner.ps1 -Unlock    after a VPS reboot: asks you to copy the share
#   vps-owner.ps1 -Backup    asks you to copy the share: brings a backup of CAP to this PC
#   vps-owner.ps1 -Upgrade   runs the code of main on the existing instance: nothing is destroyed
#   vps-owner.ps1 -Recover   after a lost share and -Reset: new instance, values from the cap-* Secrets
#   vps-owner.ps1 -Reset     destroy the instance and its files
param(
    [string]$Set,
    [string]$Rotate,
    [string]$Entry,
    [switch]$Renew,
    [switch]$Unlock,
    [switch]$Backup,
    [string]$BackupDir = "$env:USERPROFILE\cap-backups",
    [switch]$Reset,
    [switch]$Upgrade,
    [switch]$Recover,
    [string]$Server = "deploy@100.70.103.115",
    [string]$Key = "$env:USERPROFILE\.ssh\hostinger_platform_deploy",
    [string]$Ssh = "ssh"
)
$o = @("-i", $Key, "-o", "IdentitiesOnly=yes", "-o", "ConnectTimeout=10")
function Stop-Here($why) { Write-Warning $why; Read-Host "Press Enter to close" | Out-Null; exit 1 }
$sshLine = "$Ssh -i `"$Key`" -o IdentitiesOnly=yes -o ConnectTimeout=10 $Server"

# Send this checkout's committed code. The VPS needs no GitHub credential.
function Send-Code($check) {
    $repo = Split-Path $PSScriptRoot -Parent
    # Only what is already merged runs with your values: a local commit is refused.
    git -C $repo fetch -q https://github.com/vinicius-ssantos/credential-authority-platform.git main
    if ($LASTEXITCODE -ne 0) { Stop-Here "Could not check the code against main. Nothing was sent." }
    git -C $repo merge-base --is-ancestor HEAD FETCH_HEAD
    if ($LASTEXITCODE -ne 0) { Stop-Here "This checkout has commits that are not in main. Run: git switch main; git pull" }
    $tar = Join-Path ([IO.Path]::GetTempPath()) "cap-app-$PID.tar"
    git -C $repo -c core.autocrlf=false archive --format=tar -o $tar HEAD
    if ($LASTEXITCODE -ne 0) { Stop-Here "Could not pack the code." }
    cmd /c "$sshLine `"$check && rm -rf ~/cap-app && mkdir -m 700 ~/cap-app && tar -x -C ~/cap-app`" < `"$tar`"" | Out-Host
    $code = $LASTEXITCODE
    Remove-Item -LiteralPath $tar
    return $code
}
# Running a pasted command overwrites the clipboard, so read it only after this pause.
function Read-Copied($what) {
    $history = (Get-ItemProperty HKCU:\Software\Microsoft\Clipboard -ErrorAction SilentlyContinue).EnableClipboardHistory
    if ($history -eq 1) {
        Write-Warning "Clipboard history is on: Windows keeps what you copy. Turn it off and clear it (Win+V)."
    }
    Read-Host "Copy the $what now (do not paste it here), then press Enter" | Out-Null
    return "$(Get-Clipboard -Raw)".Trim()
}
function Send-Share {
    $share = Read-Copied "VPS unseal share"
    if ($share -notmatch "^[A-Za-z0-9+/]{43}=$") { Stop-Here "The clipboard does not hold the VPS unseal share." }
    Set-Clipboard " "
    return $share
}

if ($Set) {
    if ($Set -notmatch "^[A-Z][A-Z0-9_]*$") { Stop-Here "That is not a variable name." }
    $value = Read-Copied "value"
    if (-not $value -or $value -match "\s") { Stop-Here "The clipboard must hold the value (one line, no spaces). Nothing was stored." }
    if ($value -match "^[A-Za-z0-9+/]{43}=$") { Stop-Here "That looks like the unseal share, not a value. Nothing was stored." }
    Set-Clipboard " "
    $OutputEncoding = New-Object System.Text.UTF8Encoding $false
    $value | & $Ssh @o $Server "tr -d '\r\n' | bash ~/cap-app/deploy/vps-owner.sh set $Set"
    if ($LASTEXITCODE -ne 0) { Stop-Here "Not stored." }
    Write-Host "Now back up: run -Backup."
} elseif ($Rotate) {
    if ($Rotate -cnotmatch "^[a-z0-9-]+/[a-z0-9.-]+$" -or $Entry -notmatch "^[A-Za-z0-9._-]+$") {
        Stop-Here "Use -Rotate NAMESPACE/SECRET -Entry NAME."
    }
    if ((Send-Code "test -e ~/cap-vps/instance") -ne 0) { Stop-Here "Could not send the code." }
    $value = Read-Copied "new value"
    if (-not $value -or $value -match "[\r\n]") { Stop-Here "The clipboard must hold the value, on one line. Nothing was changed." }
    if ($value -match "^[A-Za-z0-9+/]{43}=$") { Stop-Here "That looks like the unseal share, not a value. Nothing was changed." }
    Set-Clipboard " "
    $OutputEncoding = New-Object System.Text.UTF8Encoding $false
    $value | & $Ssh @o $Server "tr -d '\r\n' | ~/cap-vps/venv/bin/python -B ~/cap-app/deploy/migrate.py rotate $Rotate $Entry"
    if ($LASTEXITCODE -ne 0) { Stop-Here "Not rotated. Read the message above." }
    Write-Host "Now back up: run -Backup."
} elseif ($Renew) {
    if ((Send-Code "test -e ~/cap-vps/instance") -ne 0) { Stop-Here "Could not send the code." }
    & $Ssh @o $Server "~/cap-vps/venv/bin/python -B ~/cap-app/deploy/migrate.py renew"
    if ($LASTEXITCODE -ne 0) { Stop-Here "Not renewed. Read the message above. Is CAP unlocked?" }
    Write-Host "Now back up: run -Backup."
} elseif ($Unlock) {
    Send-Share | & $Ssh @o $Server "umask 077; tr -d '\r\n' > ~/cap-vps/share && bash ~/cap-app/deploy/vps-owner.sh unlock"
    if ($LASTEXITCODE -ne 0) { Stop-Here "Unlock failed." }
} elseif ($Backup) {
    $share = Send-Share
    if ((Send-Code "test -e ~/cap-vps/instance") -ne 0) { Stop-Here "Could not send the code. CAP was not stopped." }
    Write-Host "Backing up: CAP stops for a moment and unlocks again..."
    $share | & $Ssh @o $Server "umask 077; tr -d '\r\n' > ~/cap-vps/share && bash ~/cap-app/deploy/vps-owner.sh backup"
    if ($LASTEXITCODE -ne 0) { Stop-Here "Backup failed. Read the message above." }
    New-Item -ItemType Directory -Force $BackupDir | Out-Null
    $file = Join-Path $BackupDir "cap-vps-$(Get-Date -Format yyyyMMdd-HHmmss).tar"
    cmd /c "$sshLine `"cat ~/cap-vps/backup.tar`" > `"$file`""
    $expected = "$(& $Ssh @o $Server 'sha256sum ~/cap-vps/backup.tar')".Split(" ")[0]
    if ($LASTEXITCODE -ne 0 -or (Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -ne $expected) {
        Stop-Here "The copy does not match. The backup is still in ~/cap-vps/backup.tar on the VPS."
    }
    & $Ssh @o $Server "rm -f ~/cap-vps/backup.tar"
    Write-Host "`nBackup saved: $file`nKeep it away from the unseal share: with both, anyone has the instance."
} elseif ($Upgrade) {
    if ((Send-Code "test -e ~/cap-vps/instance") -ne 0) { Stop-Here "Could not send the code." }
    & $Ssh @o $Server "bash ~/cap-app/deploy/vps-owner.sh upgrade"
    if ($LASTEXITCODE -ne 0) { Stop-Here "Upgrade failed. Read the message above." }
} elseif ($Reset) {
    if ((Read-Host "This destroys the VPS instance and its stored values. Type 'destroy'") -ne "destroy") { exit 2 }
    & $Ssh @o -t $Server "bash ~/cap-app/deploy/vps-owner.sh reset"
    if ($LASTEXITCODE -ne 0) { Stop-Here "Reset failed." }
} else {
    $mode = if ($Recover) { "recover" } else { "setup" }
    $check = if ($Recover) { "true" } else { "test ! -e ~/cap-vps/instance" }
    if ((Send-Code $check) -ne 0) { Stop-Here "Could not send the code. Already set up? Use -Unlock, or -Reset to start over." }
    & $Ssh @o -t $Server "bash ~/cap-app/deploy/vps-owner.sh $mode"
    if ($LASTEXITCODE -ne 0) { Stop-Here "Setup failed. Run with -Reset before trying again." }
    & $Ssh @o $Server "test -e ~/cap-vps/share"
    if ($Recover -and $LASTEXITCODE -ne 0) {  # The instance already existed: its share was handed out before.
        Write-Host "Done."; Read-Host "Press Enter to close" | Out-Null; exit 0
    }
    $share = "$(& $Ssh @o $Server 'cat ~/cap-vps/share')".Trim()
    if ($share -notmatch "^[A-Za-z0-9+/]{43}=$") { Stop-Here "Could not read the share. It is still in ~/cap-vps/share on the VPS." }
    Set-Clipboard $share
    Write-Host "`nThe UNSEAL SHARE is in your clipboard. Save it in Bitwarden now, as 'CAP VPS share'."
    # Proven before the only other copy is deleted: what Bitwarden gives back must be this share.
    while ($true) {
        while ((Read-Host "Type 'saved' once it is saved") -ne "saved") { Set-Clipboard $share }
        Set-Clipboard " "
        if ((Read-Copied "'CAP VPS share' back from Bitwarden") -ceq $share) { break }
        Write-Warning "That is not the same share. It is in your clipboard again: fix the Bitwarden item."
        Set-Clipboard $share
    }
    Set-Clipboard " "
    & $Ssh @o $Server "rm -f ~/cap-vps/share"
    if ($LASTEXITCODE -ne 0) { Stop-Here "Delete ~/cap-vps/share on the VPS yourself." }
}
Write-Host "Done."
Read-Host "Press Enter to close" | Out-Null

# Owner only: CAP on the VPS (docs/security/vps-real-secrets.md). No agent runs this.
#   vps-owner.ps1            first setup: asks for the two values, then gives you the unseal share
#   vps-owner.ps1 -Unlock    after a VPS reboot: copy the share first
#   vps-owner.ps1 -Reset     destroy the instance and its files
param(
    [switch]$Unlock,
    [switch]$Reset,
    [string]$Server = "deploy@100.70.103.115",
    [string]$Key = "$env:USERPROFILE\.ssh\hostinger_platform_deploy",
    [string]$Ssh = "ssh"
)
$o = @("-i", $Key, "-o", "IdentitiesOnly=yes", "-o", "ConnectTimeout=10")
function Stop-Here($why) { Write-Warning $why; Read-Host "Press Enter to close" | Out-Null; exit 1 }

if ($Unlock) {
    $share = "$(Get-Clipboard -Raw)".Trim()
    if ($share -notmatch "^[A-Za-z0-9+/]{43}=$") { Stop-Here "Copy the VPS unseal share first." }
    Set-Clipboard " "
    $share | & $Ssh @o $Server "umask 077; tr -d '\r\n' > ~/cap-vps/share && bash ~/cap-app/deploy/vps-owner.sh unlock"
    if ($LASTEXITCODE -ne 0) { Stop-Here "Unlock failed." }
} elseif ($Reset) {
    if ((Read-Host "This destroys the VPS instance and its stored values. Type 'destroy'") -ne "destroy") { exit 2 }
    & $Ssh @o -t $Server "bash ~/cap-app/deploy/vps-owner.sh reset"
    if ($LASTEXITCODE -ne 0) { Stop-Here "Reset failed." }
} else {
    # Send this checkout's committed code. The VPS needs no GitHub credential.
    $repo = Split-Path $PSScriptRoot -Parent
    $tar = Join-Path ([IO.Path]::GetTempPath()) "cap-app-$PID.tar"
    git -C $repo -c core.autocrlf=false archive --format=tar -o $tar HEAD
    if ($LASTEXITCODE -ne 0) { Stop-Here "Could not pack the code." }
    $sshLine = "$Ssh -i `"$Key`" -o IdentitiesOnly=yes -o ConnectTimeout=10 $Server"
    cmd /c "$sshLine `"test ! -e ~/cap-vps/instance && rm -rf ~/cap-app && mkdir -m 700 ~/cap-app && tar -x -C ~/cap-app`" < `"$tar`""
    $sent = $LASTEXITCODE
    Remove-Item -LiteralPath $tar
    if ($sent -ne 0) { Stop-Here "Could not send the code. Already set up? Use -Unlock, or -Reset to start over." }
    & $Ssh @o -t $Server "bash ~/cap-app/deploy/vps-owner.sh setup"
    if ($LASTEXITCODE -ne 0) { Stop-Here "Setup failed. Run with -Reset before trying again." }
    $share = "$(& $Ssh @o $Server 'cat ~/cap-vps/share')".Trim()
    if ($share -notmatch "^[A-Za-z0-9+/]{43}=$") { Stop-Here "Could not read the share. It is still in ~/cap-vps/share on the VPS." }
    Set-Clipboard $share
    Write-Host "`nThe UNSEAL SHARE is in your clipboard. Save it in Bitwarden now, as 'CAP VPS share'."
    while ((Read-Host "Type 'saved' once it is saved") -ne "saved") { Set-Clipboard $share }
    Set-Clipboard " "
    & $Ssh @o $Server "rm -f ~/cap-vps/share"
    if ($LASTEXITCODE -ne 0) { Stop-Here "Delete ~/cap-vps/share on the VPS yourself." }
}
Write-Host "Done."
Read-Host "Press Enter to close" | Out-Null

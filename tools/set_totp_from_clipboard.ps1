# Copy your authenticator setup key first (Ctrl+C), then run this script.
# It reads the key from the clipboard, saves it to .env as ADMIN_TOTP_SECRET, and never prints it.
# Accepts: the plain key (spaces/dashes OK) or an otpauth://totp/...?secret=... link from the QR code.
Add-Type -AssemblyName System.Windows.Forms
$envFile = Join-Path $PSScriptRoot "..\.env"
$raw = [System.Windows.Forms.Clipboard]::GetText()
$text = $raw.Trim()

if ($text -match 'secret=([A-Za-z2-7=]+)') { $text = $Matches[1] }   # otpauth:// link
$key = ($text -replace '[\s-]', '').ToUpper()

if ($key -notmatch '^[A-Z2-7]{16,}=*$') {
    # Describe what is on the clipboard without showing it.
    if (-not $raw) { $what = "the clipboard is empty" }
    elseif ($text -match '^\d{6}$') { $what = "it looks like a 6-digit code from the phone app, not the setup key" }
    elseif ($raw -match 'ADMIN_TOTP_SECRET|Set-Content|powershell') { $what = "it holds a command, not the key" }
    elseif ($raw -match '^https?://') { $what = "it holds a web link, not the key" }
    else {
        $bad = ($key.ToCharArray() | Where-Object { $_ -notmatch '[A-Z2-7=]' } | Select-Object -Unique) -join ' '
        $what = "it holds $($key.Length) characters" + $(if ($bad) { "; characters a setup key never has: $bad" } else { "; a setup key has at least 16" })
    }
    Write-Host "Nothing saved: $what." -ForegroundColor Red
    Write-Host "Copy the setup key (16-32 letters A-Z and digits 2-7, e.g. JBSW Y3DP EHPK 3PXP) and run again." -ForegroundColor Yellow
    exit 1
}
$lines = Get-Content $envFile | Where-Object { $_ -notmatch '^ADMIN_TOTP_SECRET=' }
$lines += "ADMIN_TOTP_SECRET=$key"
Set-Content -Path $envFile -Value $lines -Encoding ascii
[System.Windows.Forms.Clipboard]::Clear()
Write-Host "Saved ADMIN_TOTP_SECRET ($($key.Length) characters) to .env and cleared the clipboard" -ForegroundColor Green

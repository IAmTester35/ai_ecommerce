# Opens inbound LAN ports for AI Ecommerce (needs Administrator).
# Exit codes: 0 = ok, 2 = not administrator.
$ErrorActionPreference = 'Continue'
$ports = 5173, 8081, 8000
$ruleName = 'AI_Ecommerce_LAN'

$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $isAdmin) { Write-Host '  [!] Khong co quyen Administrator.'; exit 2 }

# Recreate rule so stale/partial rules (e.g. missing port 8000, wrong profile) never linger.
Get-NetFirewallRule -DisplayName $ruleName -ErrorAction SilentlyContinue | Remove-NetFirewallRule
New-NetFirewallRule -DisplayName $ruleName -Direction Inbound -Protocol TCP -LocalPort $ports `
    -Action Allow -Profile Any | Out-Null
Write-Host "  [+] Da mo Firewall (Domain/Private/Public) cho port $($ports -join ', ')."

# Docker Desktop creates inbound BLOCK rules when its firewall prompt is dismissed on a
# Public network. Block rules beat Allow rules, so disable them (reversible).
Get-NetFirewallRule -Direction Inbound -Action Block -Enabled True -ErrorAction SilentlyContinue |
    Where-Object { $_.DisplayName -match 'docker|com\.docker' } |
    ForEach-Object {
        Disable-NetFirewallRule -Name $_.Name
        Write-Host "  [+] Da tat rule CHAN cua Docker: $($_.DisplayName)"
    }
exit 0

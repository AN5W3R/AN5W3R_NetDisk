#Requires -RunAsAdministrator
$ErrorActionPreference='Stop'
$base='C:\Program Files\AN5Relay'
if (Test-Path $base) {throw 'Already installed. Check AN5Relay.'}
if (Get-NetTCPConnection -State Listen -LocalPort 7000,8080 -ErrorAction SilentlyContinue) {throw 'Port in use'}
Push-Location $PSScriptRoot
try {
 & .\frps.exe verify -c .\frps.toml
 if($LASTEXITCODE){throw 'Config error'}
 New-Item -ItemType Directory -Path $base | Out-Null
 icacls.exe $base /inheritance:r /grant:r '*S-1-5-18:(OI)(CI)F' '*S-1-5-32-544:(OI)(CI)F' '*S-1-5-19:(OI)(CI)RX'
 if($LASTEXITCODE){throw 'ACL error'}
 Copy-Item .\frps.exe,.\frps.toml $base
 $action=New-ScheduledTaskAction -Execute "$base\frps.exe" -Argument '-c frps.toml' -WorkingDirectory $base
 $principal=New-ScheduledTaskPrincipal -UserId 'S-1-5-19' -LogonType ServiceAccount
 $settings=New-ScheduledTaskSettingsSet -RestartCount 10 -RestartInterval (New-TimeSpan -Minutes 1) -ExecutionTimeLimit ([TimeSpan]::Zero)
 Register-ScheduledTask -TaskName AN5Relay -Principal $principal -Action $action -Trigger (New-ScheduledTaskTrigger -AtStartup) -Settings $settings | Out-Null
 Start-ScheduledTask AN5Relay
 Start-Sleep 3
 Get-NetTCPConnection -LocalPort 7000 -State Listen -ErrorAction Stop
 foreach($port in 7000,8080){
  New-NetFirewallRule -DisplayName "AN5Relay-$port" -Program "$base\frps.exe" -Direction Inbound -Action Allow -Protocol TCP -LocalPort $port | Out-Null
 }
 Write-Output 'AN5Relay ready'
} finally { Pop-Location }

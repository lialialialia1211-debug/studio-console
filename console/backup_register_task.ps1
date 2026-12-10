# Registers the daily snapshot task (work order 02 A; the owner approved one Windows scheduled task on 2026-12-04 12:42).
# Default: only prints what would be registered. Pass -Register to actually register (the director does that after review).
#   powershell -NoProfile -ExecutionPolicy Bypass -File backup_register_task.ps1            -> print only
#   powershell -NoProfile -ExecutionPolicy Bypass -File backup_register_task.ps1 -Register  -> register / overwrite
# Saved as UTF-8 with BOM because the task name is Chinese (PowerShell 5.1 misreads UTF-8 without BOM).
# 12-04 C4: python and the console folder are no longer hard-coded. python = console_config.json paths.python_exe,
# else pythonw.exe on PATH; console folder = this script's folder; task folder = \<owner.name>\ (default \Console\).
param([switch]$Register)
$name = "Studio_每日快照"
$dir = $PSScriptRoot
$cc = $null
$cfgPath = Join-Path $dir "console_config.json"
if (Test-Path $cfgPath) { $cc = Get-Content $cfgPath -Raw -Encoding UTF8 | ConvertFrom-Json }
$folder = "Console"
if ($cc -and $cc.owner -and $cc.owner.name) { $folder = $cc.owner.name }
$py = $null
if ($cc -and $cc.paths -and $cc.paths.python_exe) { $py = $cc.paths.python_exe }
if (-not $py) { $c = Get-Command pythonw.exe -ErrorAction SilentlyContinue; if ($c) { $py = $c.Source } }
if (-not $py) { Write-Output "missing: pythonw.exe (install Python or set paths.python_exe in console_config.json)"; exit 1 }
$script = Join-Path $dir "backup_snapshot.py"
foreach ($p in @($py, $script)) { if (-not (Test-Path $p)) { Write-Output ("missing: " + $p); exit 1 } }
$action = New-ScheduledTaskAction -Execute $py -Argument ('"' + $script + '"') -WorkingDirectory $dir
$trigger = New-ScheduledTaskTrigger -Daily -At "04:30"
# StartWhenAvailable: if the PC was off at 04:30, run as soon as possible after it starts. Hidden + pythonw: no window.
$settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -Hidden -ExecutionTimeLimit (New-TimeSpan -Hours 4) -MultipleInstances IgnoreNew -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
$desc = "Daily snapshot of studio files (console\backup_snapshot.py; destination in backup_config.json). Result: console\backup_state.json"
Write-Output ("task     : \" + $folder + "\" + $name)
Write-Output ("run      : " + $action.Execute + " " + $action.Arguments)
Write-Output ("in       : " + $action.WorkingDirectory)
Write-Output ("when     : daily " + ([datetime]$trigger.StartBoundary).ToString("HH:mm") + "; StartWhenAvailable=" + $settings.StartWhenAvailable + "; Hidden=" + $settings.Hidden + "; TimeLimit=" + $settings.ExecutionTimeLimit + "; MultipleInstances=" + $settings.MultipleInstances)
if (-not $Register) { Write-Output "print only, nothing registered (add -Register to register)"; exit 0 }
Register-ScheduledTask -TaskPath ("\" + $folder + "\") -TaskName $name -Action $action -Trigger $trigger -Settings $settings -Description $desc -Force | Out-Null
Write-Output ("registered \" + $folder + "\" + $name)

# Registers the fixed-duty scheduled tasks (approved by the owner on the console, 2026-12-03 18:52). Re-running overwrites them.
# Each task fires at every slot of its duty and again 45 minutes later, calling: duty_fire.py auto <id>
# ASCII only on purpose: Windows PowerShell 5.1 misreads UTF-8 files without a BOM.
# 12-04 C4: nothing hard-coded. python = console_config.json paths.python_exe, else pythonw.exe on PATH;
# console folder = this script's folder; task folder = \<owner.name>\ (default \Console\).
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
$script = Join-Path $dir "duty_fire.py"
$cfg = Get-Content (Join-Path $dir "duties.json") -Raw -Encoding UTF8 | ConvertFrom-Json
foreach ($d in $cfg.duties) {
    $triggers = @()
    foreach ($s in $d.slots) {
        $t = [datetime]::ParseExact($s, "HH:mm", $null)
        foreach ($at in @($t, $t.AddMinutes(45))) {
            if ($d.PSObject.Properties.Name -contains "dow") {
                $triggers += New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday -At $at
            } else {
                $triggers += New-ScheduledTaskTrigger -Daily -At $at
            }
        }
    }
    $action = New-ScheduledTaskAction -Execute $py -Argument ('"' + $script + '" auto ' + $d.id) -WorkingDirectory $dir
    $settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Minutes 5) -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
    Register-ScheduledTask -TaskPath ("\" + $folder + "\") -TaskName ("Duty_" + $d.id) -Action $action -Trigger $triggers -Settings $settings -Description ("Fixed duty " + $d.id + ": sends the task line to the social pane (see console\duties.json)") -Force | Out-Null
    Write-Output ("registered " + $folder + "\Duty_" + $d.id + " triggers=" + $triggers.Count)
}

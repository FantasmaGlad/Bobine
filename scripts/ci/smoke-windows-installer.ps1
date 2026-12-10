[CmdletBinding()]
param(
    [Parameter(Mandatory)][ValidateSet('Install', 'Verify', 'Uninstall', 'Logs')][string]$Action,
    [Parameter(Mandatory)][string]$InstallDir,
    [Parameter(Mandatory)][string]$LogDir,
    [string]$Installer,
    [string]$DistDir,
    [string]$ExpectedVersion
)
$ErrorActionPreference = 'Stop'

$appId = '{B0B1AE00-C1AE-4A00-9A11-B0B1AE000001}_is1'
$uninstallKeys = @(
    "HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\$appId",
    "HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\$appId"
)
$startupShortcut = Join-Path ([Environment]::GetFolderPath('Startup')) 'Bobine.lnk'
$installLog = Join-Path $LogDir 'install.log'
$uninstallLog = Join-Path $LogDir 'uninstall.log'

function Get-UninstallEntry {
    foreach ($key in $uninstallKeys) {
        if (Test-Path $key) { return Get-ItemProperty $key }
    }
}

function Test-FirewallRule {
    & netsh.exe advfirewall firewall show rule name=Bobine *> $null
    return ($LASTEXITCODE -eq 0)
}

function Test-MachinePath([string]$Dir) {
    $paths = [Environment]::GetEnvironmentVariable('Path', 'Machine') -split ';'
    return [bool]($paths | Where-Object { $_.TrimEnd('\') -ieq $Dir.TrimEnd('\') })
}

function Invoke-Silent([string]$File, [string[]]$Arguments, [string]$What) {
    $process = Start-Process -FilePath $File -ArgumentList $Arguments -Wait -PassThru
    Write-Host "${What}: exit code $($process.ExitCode)"
    if ($process.ExitCode -ne 0) { throw "$What failed (code $($process.ExitCode))" }
}

switch ($Action) {
    'Install' {
        if (-not (Test-Path -LiteralPath $Installer)) { throw "Installer not found: $Installer" }
        if (Test-Path -LiteralPath $InstallDir) { throw "The test folder already exists: $InstallDir" }
        New-Item -ItemType Directory -Force -Path $LogDir | Out-Null
        Write-Host ("Installer: {0} ({1:N1} MiB)" -f $Installer, ((Get-Item -LiteralPath $Installer).Length / 1MB))
        Invoke-Silent (Resolve-Path -LiteralPath $Installer).Path @(
            '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', "/DIR=`"$InstallDir`"", "/LOG=`"$installLog`""
        ) "Installation silencieuse"
    }

    'Verify' {
        $problems = New-Object System.Collections.Generic.List[string]
        if (-not (Test-Path -LiteralPath $InstallDir)) { throw "Installation folder missing: $InstallDir" }
        $installRoot = (Resolve-Path -LiteralPath $InstallDir).Path.TrimEnd('\')

        $expected = @()
        if ($DistDir) {
            $distRoot = (Resolve-Path -LiteralPath $DistDir).Path.TrimEnd('\')
            $expected = @(Get-ChildItem -Recurse -File -Force -LiteralPath $distRoot)
            foreach ($file in $expected) {
                $relative = $file.FullName.Substring($distRoot.Length + 1)
                $target = Join-Path $installRoot $relative
                if (-not (Test-Path -LiteralPath $target -PathType Leaf)) {
                    $problems.Add("missing: $relative")
                } elseif ((Get-Item -LiteralPath $target).Length -ne $file.Length) {
                    $problems.Add("different size: $relative")
                }
            }
        }
        foreach ($required in 'BobineBackend.exe', 'BobineTray.exe', 'bobine.exe', 'bobine-devices.exe', 'unins000.exe', 'unins000.dat') {
            if (-not (Test-Path -LiteralPath (Join-Path $installRoot $required) -PathType Leaf)) {
                $problems.Add("required file missing: $required")
            }
        }
        Write-Host ("Tree: {0} files expected (PyInstaller), {1} files installed" -f $expected.Count,
            (Get-ChildItem -Recurse -File -Force -LiteralPath $installRoot).Count)

        $entry = Get-UninstallEntry
        if (-not $entry) {
            $problems.Add("uninstall key $appId missing")
        } else {
            Write-Host "Uninstall key: $($entry.DisplayName) $($entry.DisplayVersion)"
            if ($ExpectedVersion -and $entry.DisplayVersion -ne $ExpectedVersion) {
                $problems.Add("installed version $($entry.DisplayVersion) instead of $ExpectedVersion")
            }
        }
        if (-not (Test-FirewallRule)) { $problems.Add('firewall rule "Bobine" missing') }
        $rules = @(Get-NetFirewallRule -DisplayName 'Bobine' -ErrorAction SilentlyContinue)
        if ($rules.Count -ne 1) { $problems.Add("$($rules.Count) firewall rules named Bobine, 1 expected") }
        foreach ($rule in $rules) {
            $remote = @(($rule | Get-NetFirewallAddressFilter).RemoteAddress)
            if ($remote -contains 'Any' -or -not @($remote | Where-Object { $_ -like '10.0.0.0/*' -or $_ -like '10.0.0.0-*' })) {
                $problems.Add("firewall rule open beyond the local network: $($remote -join ', ')")
            }
        }
        if (-not (Test-Path -LiteralPath $startupShortcut)) { $problems.Add("startup shortcut missing: $startupShortcut") }
        if (-not (Test-MachinePath $installRoot)) { $problems.Add("$installRoot missing from the system PATH (bobine command)") }
        $cli = Join-Path $installRoot 'bobine.exe'
        if (Test-Path -LiteralPath $cli) {
            $version = (& $cli --version 2>&1 | Out-String).Trim()
            Write-Host "bobine command: $version (code $LASTEXITCODE)"
            if ($LASTEXITCODE -ne 0 -or $version -notmatch '^bobine ') { $problems.Add("bobine.exe --version failed: $version") }
        }

        if ($problems.Count -gt 0) {
            $problems | ForEach-Object { Write-Host "ERROR: $_" }
            throw "$($problems.Count) difference(s) between the installation and the PyInstaller tree"
        }
        Write-Host "Installed tree as expected."
    }

    'Uninstall' {
        $uninstaller = Join-Path $InstallDir 'unins000.exe'
        if (-not (Test-Path -LiteralPath $uninstaller)) { throw "Uninstaller missing: $uninstaller" }
        Invoke-Silent $uninstaller @('/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', "/LOG=`"$uninstallLog`"") "Silent uninstallation"

        for ($i = 0; $i -lt 60 -and ((Test-Path -LiteralPath $InstallDir) -or (Get-UninstallEntry)); $i++) {
            Start-Sleep -Seconds 1
        }
        $problems = New-Object System.Collections.Generic.List[string]
        if (Test-Path -LiteralPath $InstallDir) {
            $left = Get-ChildItem -Recurse -Force -LiteralPath $InstallDir | Select-Object -First 20 -ExpandProperty FullName
            $problems.Add("the folder $InstallDir still exists: " + ($left -join ', '))
        }
        if (Get-UninstallEntry) { $problems.Add('the uninstall key still exists') }
        if (Test-FirewallRule) { $problems.Add('the firewall rule "Bobine" still exists') }
        if (Test-Path -LiteralPath $startupShortcut) { $problems.Add("the startup shortcut still exists: $startupShortcut") }
        if (Test-MachinePath $InstallDir) { $problems.Add("$InstallDir is still in the system PATH") }
        if ($problems.Count -gt 0) {
            $problems | ForEach-Object { Write-Host "ERROR: $_" }
            throw "Incomplete uninstallation ($($problems.Count) leftover(s))"
        }
        Write-Host "Uninstallation complete: folder, key, firewall rule and shortcut removed."
    }

    'Logs' {
        foreach ($log in $installLog, $uninstallLog, (Join-Path $LogDir 'backend_err.log'), (Join-Path $LogDir 'backend_out.log')) {
            if (Test-Path -LiteralPath $log) {
                Write-Host "=== $log (last 200 lines) ==="
                Get-Content -LiteralPath $log -Tail 200
            }
        }
    }
}

exit 0

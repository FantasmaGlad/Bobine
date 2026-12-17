[CmdletBinding()]
param([Parameter(Mandatory)][string]$Destination)
$ErrorActionPreference = 'Stop'

$Version = '6.7.4'
$Url = 'https://github.com/jrsoftware/issrc/releases/download/is-6_7_4/innosetup-6.7.4.exe'
$Sha256 = 'A549929319F9120716677C685535CA4671E4B937B5FDC87E2585F32D8EB30E8C'
$Size = 10604576

$installer = Join-Path $env:RUNNER_TEMP "innosetup-$Version.exe"
Invoke-WebRequest -Uri $Url -OutFile $installer -TimeoutSec 300
if ((Get-Item $installer).Length -ne $Size) { throw "Inno Setup $Version installer size differs from $Size bytes." }
$actual = (Get-FileHash -Algorithm SHA256 -Path $installer).Hash
if ($actual -ne $Sha256) { throw "Inno Setup $Version installer SHA-256 $actual differs from $Sha256." }

$arguments = @('/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', '/SP-', "/DIR=`"$Destination`"", "/LOG=`"$Destination-install.log`"")
$process = Start-Process -FilePath $installer -ArgumentList $arguments -Wait -PassThru
if ($process.ExitCode -ne 0) { throw "Inno Setup $Version installer exited with $($process.ExitCode)." }
Remove-Item $installer

$iscc = Join-Path $Destination 'ISCC.exe'
if (-not (Test-Path $iscc -PathType Leaf)) { throw "$iscc is missing after the installation." }
$log = "$Destination-install.log"
if (-not (Select-String -Path $log -SimpleMatch "Setup version: Inno Setup version $Version" -Quiet)) { throw "$log does not record Inno Setup $Version." }
"iscc=$iscc" | Out-File -FilePath $env:GITHUB_OUTPUT -Append -Encoding utf8
Write-Output "Inno Setup $Version installed in $Destination (SHA-256 verified)."

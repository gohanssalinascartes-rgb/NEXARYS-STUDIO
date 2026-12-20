param([switch]$InstallCpuEngine)
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
function Run-Checked {
    param([string]$Exe, [string[]]$Arguments)
    & $Exe @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Exe failed: $LASTEXITCODE" }
}
function Refresh-Path {
    $env:Path = [Environment]::GetEnvironmentVariable('Path','Machine') + ';' + [Environment]::GetEnvironmentVariable('Path','User') + ';' + $env:Path
}
function Install-Package([string]$Id) {
    Run-Checked -Exe 'winget' -Arguments @('install','--exact','--id',$Id,'--accept-package-agreements','--accept-source-agreements')
    Refresh-Path
}
Refresh-Path
$python = Join-Path $env:LOCALAPPDATA 'Programs\Python\Python311\python.exe'
if (-not (Test-Path $python)) {
    $launcher = Get-Command py -ErrorAction SilentlyContinue
    if ($launcher) {
        $candidate = & py -3.11 -c 'import sys; print(sys.executable)' 2>$null
        if ($LASTEXITCODE -eq 0 -and $candidate -and (Test-Path $candidate)) { $python = $candidate }
    }
}
if (-not (Test-Path $python)) { Install-Package 'Python.Python.3.11' }
if (-not (Test-Path $python)) { throw 'Python 3.11 not found. Reopen PowerShell and retry.' }
if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue) -or -not (Get-Command ffprobe -ErrorAction SilentlyContinue)) { Install-Package 'Gyan.FFmpeg' }
if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue) -or -not (Get-Command ffprobe -ErrorAction SilentlyContinue)) { throw 'FFmpeg not on PATH. Reopen PowerShell and retry.' }
$venv = Join-Path $PSScriptRoot '.venv'
$vp = Join-Path $venv 'Scripts\python.exe'
if (-not (Test-Path $vp)) { Run-Checked -Exe $python -Arguments @('-m','venv',$venv) }
Run-Checked -Exe $vp -Arguments @('-B','cinema/test_preflight.py')
Run-Checked -Exe $vp -Arguments @('-B','cinema/test_continuity.py')
if ($InstallCpuEngine) {
    Run-Checked -Exe $vp -Arguments @('-m','pip','install','-r','cinema/requirements-cpu.txt')
}
& $vp -B runtime/preflight.py --profile cpu --manifest cinema/licenses.json
if ($LASTEXITCODE -ne 0) { Write-Warning 'Preflight reports missing requirements or another error. Review the report; inference is not verified.' }
Write-Host 'Offline unit tests passed. GPU engines and model files are not installed by this script.'

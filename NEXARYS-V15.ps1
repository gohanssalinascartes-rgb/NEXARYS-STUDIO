Set-Location $PSScriptRoot

$engine = "anime_studio\production_v15\engines\production.py"

python -B $engine @args

if ($LASTEXITCODE -ne 0) {
    throw "NEXARYS V15 ERROR"
}

param(
    [ValidateSet(
        "init","sheets","library","plan",
        "missing","render","lipsync",
        "mix","subtitles"
    )]
    [string]$Action = "init",

    [string]$Scene = "EP01_SC01",
    [string]$Description = "",
    [string]$InputFile = "",
    [string]$OutputFile = ""
)

Set-Location $PSScriptRoot

$engine = "anime_studio\production_v7\engines\production.py"

$arguments = @($engine,$Action)

if ($Action -eq "plan") {
    $arguments += @(
        "--id",$Scene,
        "--description",$Description
    )
}

if ($InputFile) {
    $arguments += @("--input",$InputFile)
}

if ($OutputFile) {
    $arguments += @("--output",$OutputFile)
}

python @arguments

if ($LASTEXITCODE -ne 0) {
    throw "Error en NEXARYS V7"
}

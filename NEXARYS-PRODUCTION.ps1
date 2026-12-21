param(
    [ValidateSet(
        "init",
        "inventory",
        "process",
        "plan",
        "compose"
    )]
    [string]$Action = "init",

    [string]$Scene = "EP01_SC001",
    [string]$Description = "",
    [string]$Shot = "",
    [string]$Output = ""
)

Set-Location $PSScriptRoot

$engine = "anime_studio\production_v3\engines\production.py"

switch ($Action) {

    "plan" {
        python $engine plan --id $Scene --description $Description
    }

    "compose" {
        python $engine compose --shot $Shot --output $Output
    }

    default {
        python $engine $Action
    }
}

if ($LASTEXITCODE -ne 0) {
    throw "Error en NEXARYS Production"
}

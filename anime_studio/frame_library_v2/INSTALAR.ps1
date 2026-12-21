$ErrorActionPreference = "Stop"
$dest = Join-Path $env:USERPROFILE "NEXARYS-STUDIO\anime_studio\frame_library"
New-Item -ItemType Directory -Force $dest | Out-Null
Copy-Item (Join-Path $PSScriptRoot "*") $dest -Recurse -Force
Start-Process (Join-Path $dest "preview.html")
Write-Host "Biblioteca instalada: $dest"

$ErrorActionPreference = "Stop"
$repo = "muahwii/ChitScript-ChitLang"
$installDir = Join-Path $env:LOCALAPPDATA "Programs\ChitScript"
Write-Host "Fetching latest ChitScript release from GitHub..." -ForegroundColor Cyan
$rel = Invoke-RestMethod -Uri "https://api.github.com/repos/muahwii/ChitScript-ChitLang/releases/latest" -Headers @{ "User-Agent" = "ChitScript-Installer" }
$asset = $rel.assets | Where-Object { $_.name -like "ChitScript-*-win64.zip" } | Select-Object -First 1
if (-not $asset) { throw "No win64 release archive found on $repo" }
$tmpZip = Join-Path $env:TEMP $asset.name
Invoke-WebRequest -Uri $asset.browser_download_url -OutFile $tmpZip -UseBasicParsing
New-Item -ItemType Directory -Force -Path $installDir | Out-Null
Expand-Archive -Path $tmpZip -DestinationPath $installDir -Force
Remove-Item $tmpZip -Force -ErrorAction SilentlyContinue
Copy-Item (Join-Path $installDir "chitlang.exe") (Join-Path $installDir "chit.exe") -Force
$userPath = [Environment]::GetEnvironmentVariable("Path", "User")
if ($userPath -notlike "*$installDir*") {
    [Environment]::SetEnvironmentVariable("Path", "$userPath;$installDir", "User")
    $env:Path += ";$installDir"
}
$wsh = New-Object -ComObject WScript.Shell
foreach ($lnkDir in @([Environment]::GetFolderPath("Desktop"), (Join-Path ([Environment]::GetFolderPath("StartMenu")) "Programs"))) {
    $lnk = $wsh.CreateShortcut((Join-Path $lnkDir "Chit Studio.lnk"))
    $lnk.TargetPath = Join-Path $installDir "ChitScript.exe"
    $lnk.WorkingDirectory = $installDir
    $lnk.Description = "Chit Studio — Pure C++20 OpenMW Health Check & ChitScript Compiler"
    $lnk.Save()
}
Write-Host "[OK] Installed $($rel.tag_name) to $installDir (added 'chit' to PATH + Desktop/Start Menu shortcuts)" -ForegroundColor Green
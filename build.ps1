param([switch]$Deploy, [switch]$Clean, [switch]$Package, [switch]$Test, [string]$BumpVersion)
if ($BumpVersion -match '^\d+\.\d+\.\d+$') {
    $c = $BumpVersion.Replace('.', ',')
    (Get-Content version_info.txt -Raw) -replace '\(\d+, \d+, \d+, 0\)', "($($BumpVersion.Replace('.', ', ')), 0)" -replace '\d+\.\d+\.\d+\.0', "$BumpVersion.0" | Set-Content version_info.txt -NoNewline
    (Get-Content core.py -Raw) -replace '(APP_NAME,\s*APP_VERSION\s*=\s*"ChitScript",\s*")\d+\.\d+\.\d+(")', "`${1}$BumpVersion`${2}" | Set-Content core.py -NoNewline
    (Get-Content README.md -Raw) -replace 'v\d+\.\d+\.\d+', "v$BumpVersion" | Set-Content README.md -NoNewline
    Write-Host "Bumped version to v$BumpVersion"
}
if ($Clean) { Remove-Item build, dist -Recurse -Force -ErrorAction SilentlyContinue }
New-Item -ItemType Directory -Path dist -Force | Out-Null
& python -m py_compile core.py ChitScript.py; if ($LASTEXITCODE -ne 0) { exit 1 }
& python -m PyInstaller --noconfirm ChitScript.spec; if ($LASTEXITCODE -ne 0) { exit 1 }
Copy-Item dist\ChitScript.exe .\ChitScript.exe -Force
$h = (Get-FileHash dist\ChitScript.exe -Algorithm SHA256).Hash.ToLower()
"$h  ChitScript.exe ($((Get-Item dist\ChitScript.exe).Length) B)" | Tee-Object -FilePath dist\SHA256SUMS.txt
if ($Test) {
    $tpy = @"
import tempfile, core
from pathlib import Path
assert len(core.get_rule_explanation("CS001")) == 2
with tempfile.TemporaryDirectory() as td:
    p = Path(td)
    (p / "test.omwscripts").write_text("PLAYER: p.lua\nPLAYER: unguarded.lua\n", encoding="utf-8")
    (p / "p.lua").write_text("-- [[ comment\nif I.OpenMWNative and (I.OpenMWNative.version or 0) >= 16 then local t = I.OpenMWNative.submitAsyncTask('t1', 'GetUptimeSec', '') end\n", encoding="utf-8")
    (p / "unguarded.lua").write_text("I.OpenMWNative.rumble(0.5, 0.5, 100)\n", encoding="utf-8")
    heal = core.auto_check_and_patch(p)
    assert heal["patched"] >= 1 and not heal["rolled_back"]
    res = [f for f in core.scan_all(p, None, False) if f.severity == "ERROR"]
    assert not res, f"Unexpected errors: {res}"
    assert core.run_cli_audit(["--cli", str(p)]) == 0
    csvp = p / "overlay_telemetry.csv"
    csvp.write_text("elapsed_s,fps,frame_ms,ram_mb\n0.25,60.0,16.6,1024\n", encoding="utf-8")
    assert core.run_cli_audit(["--cli", "--telemetry", str(csvp)]) == 0
    assert len([f for f in core.verify_native_deployment([p]) if f.rule_id == "NAT05"]) == 6
det_m, det_c = core.auto_detect_openmw_paths()
assert isinstance(det_m, str) and isinstance(det_c, str)
print("Passed ChitScript v2.8.0 self-healing regression suite!")
"@
    $tpy | python -; if ($LASTEXITCODE -ne 0) { exit 1 }
}
if ($Package) {
    $ver = if ((Get-Content core.py -Raw) -match 'APP_VERSION\s*=\s*"ChitScript",\s*"(\d+\.\d+\.\d+)"') { $Matches[1] } else { "" }
    $readme = Get-Content README.md -Raw
    $chg = Get-Content CHANGELOG.md -Raw
    if ($ver -and ($chg -notmatch "(?m)^## v$([regex]::Escape($ver))\b")) { Write-Error "CHANGELOG.md missing v$ver"; exit 1 }
    $rules = [regex]::Matches((Get-Content core.py -Raw), '"(CS\d{3})"') | ForEach-Object { $_.Groups[1].Value } | Select-Object -Unique
    $missing = @($rules | Where-Object { $readme -notmatch "\b$_\b" })
    if ($missing.Count -gt 0) { Write-Error "README.md missing rules: $($missing -join ', ')"; exit 1 }
    Write-Host "Verified docs & changelog for v$ver ($($rules.Count) audit rules)"
    if (Test-Path dist\pkg) { Remove-Item dist\pkg -Recurse -Force }
    New-Item -ItemType Directory -Path dist\pkg -Force | Out-Null
    Copy-Item dist\ChitScript.exe, dist\SHA256SUMS.txt, README.md, CHANGELOG.md, LICENSE dist\pkg\
    Compress-Archive -Path dist\pkg\* -DestinationPath dist\ChitScript-win64.zip -Force
    Write-Host "Packaged dist\ChitScript-win64.zip"
}
if ($Deploy -and (Test-Path "..\_Latest_Releases")) {
    $ver = if ((Get-Content core.py -Raw) -match 'APP_VERSION\s*=\s*"ChitScript",\s*"(\d+\.\d+\.\d+)"') { $Matches[1] } else { "latest" }
    Copy-Item dist\ChitScript-win64.zip "..\_Latest_Releases\ChitScript-v$ver-Win64.zip" -Force
    Write-Host "Deployed to ..\_Latest_Releases\ChitScript-v$ver-Win64.zip"
}
Write-Host "Built ChitScript cleanly into dist\!"
# Этап 6: Windows Shipping для «Волчьего брода» (RunUAT BuildCookRun + данные).
#
# Запуск:
#   powershell -ExecutionPolicy Bypass -File unreal\tools\package_windows.ps1
#   powershell -ExecutionPolicy Bypass -File unreal\tools\package_windows.ps1 -Compressed
#
# Результат — в unreal\build\windows (в git не хранится). Рядом с папкой проекта
# кладётся unreal\Data\*.json: FVolchiyBalance ищет ../Data/balance.json от
# FPaths::ProjectDir(), то есть <архив>\Data\balance.json.
param(
    [string]$EngineRoot = 'D:\Epic Games\UE_5.9',
    [string]$ClientConfig = 'Shipping',
    [switch]$Compressed
)

$ErrorActionPreference = 'Stop'

$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$uproj = Join-Path $root 'unreal\VolchiyBrodUe\VolchiyBrodUe.uproject'
$archive = Join-Path $root 'unreal\build\windows'
$logPath = Join-Path $env:TEMP 'opencode\ue_cook.log'

if (-not (Test-Path $uproj)) { throw "нет проекта: $uproj" }
New-Item -ItemType Directory -Force -Path $archive | Out-Null

$uatArgs = @(
    'BuildCookRun',
    "-project=$uproj",
    '-noP4',
    '-platform=Win64',
    "-clientconfig=$ClientConfig",
    "-serverconfig=$ClientConfig",
    '-cook',
    '-map=/Game/Maps/Main',
    '-build',
    '-stage',
    '-pak',
    '-archive',
    "-archivedirectory=$archive"
)
if ($Compressed) { $uatArgs += '-compressed' }

Write-Host "RunUAT: $($uatArgs -join ' ')"
$watch = [Diagnostics.Stopwatch]::StartNew()
& "$EngineRoot\Engine\Build\BatchFiles\RunUAT.bat" @uatArgs *>&1 |
    Tee-Object -FilePath $logPath
$code = $LASTEXITCODE
$watch.Stop()
if ($code -ne 0) { throw "RunUAT вернул код $code (см. $logPath)" }

# Данные баланса рядом с проектом (../Data/balance.json от FPaths::ProjectDir()).
$paksDir = Get-ChildItem $archive -Recurse -Directory -Filter 'Paks' -ErrorAction SilentlyContinue |
    Where-Object { $_.Parent.Name -eq 'Content' } | Select-Object -First 1
if ($paksDir) {
    # .FullName обязателен: DirectoryInfo.Parent.ToString() отдаёт только имя папки,
    # из-за чего Join-Path раньше давал относительный путь и копировал данные не туда.
    $projectDir = $paksDir.Parent.Parent.FullName    # ...\<archive>\<Project>\
    $dataDst = Join-Path (Split-Path -Parent $projectDir) 'Data'
    New-Item -ItemType Directory -Force -Path $dataDst | Out-Null
    Copy-Item (Join-Path $root 'unreal\Data\*.json') $dataDst -Force
    Write-Host "данные мира скопированы в $dataDst"
} else {
    Write-Warning 'не нашёл Content\Paks — данные мира не скопированы'
}

$exe = Get-ChildItem $archive -Recurse -Filter 'VolchiyBrodUe.exe' -ErrorAction SilentlyContinue |
    Select-Object -First 1
if ($exe) {
    $hash = (Get-FileHash $exe.FullName -Algorithm SHA256).Hash
    Write-Host ("готово: {0}" -f $exe.FullName)
    Write-Host ("размер .exe: {0:N0} байт; SHA-256: {1}" -f $exe.Length, $hash)
} else {
    Write-Warning "не нашёл VolchiyBrodUe.exe в $archive"
}
$folder = (Get-ChildItem $archive -Recurse -File | Measure-Object -Property Length -Sum).Sum
Write-Host ("размер сборки целиком: {0:N1} МБ; время cook+package: {1:N1} с" -f ($folder / 1MB), $watch.Elapsed.TotalSeconds)

# Этап 6: прогон автономного замера упакованного exe на нескольких разрешениях.
#
# Запуск:
#   powershell -ExecutionPolicy Bypass -File unreal\tools\run_benchmark.ps1
#   powershell -ExecutionPolicy Bypass -File unreal\tools\run_benchmark.ps1 `
#       -Quality high -Seconds 30 -Resolutions 1920x1080,2560x1440 -Repeat 3
#
# Скрипт сам находит VolchiyBrodUe.exe в unreal\build\windows, запускает его с
# флагами -vbbench*, во время прогона снимает занятую видеопамять через nvidia-smi
# (если он есть) и печатает сводку по каждому разрешению. JSON и PNG остаются в
# каталоге -OutDir (по умолчанию %TEMP%\opencode\ue_shots).
#
# -Repeat N делает N прогонов на разрешение и копирует под каноническим именем
# медианный по среднему FPS (разброс печатается в колонке SpreadFps).
param(
    [string]$BuildDir = '',
    [string]$Quality = 'medium',
    [int]$Seconds = 15,
    [string]$OutDir = '',
    [string]$Resolutions = '1920x1080,2560x1440',
    [int]$Repeat = 1
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
if ([string]::IsNullOrWhiteSpace($OutDir)) {
    $OutDir = Join-Path $env:TEMP 'opencode\ue_shots'
}
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null

$search = if ([string]::IsNullOrWhiteSpace($BuildDir)) { Join-Path $root 'unreal\build\windows' } else { $BuildDir }
# Настоящий монолитный Shipping-бинарник (корневой VolchiyBrodUe.exe — лишь 174-КБ заглушка):
# запускаем его напрямую, чтобы Start-Process ждал именно игровой процесс, а не заглушку.
$exe = Get-ChildItem $search -Recurse -Filter '*Win64-Shipping.exe' -ErrorAction SilentlyContinue |
    Select-Object -First 1
if (-not $exe) {
    $exe = Get-ChildItem $search -Recurse -Filter 'VolchiyBrodUe.exe' -ErrorAction SilentlyContinue |
        Select-Object -First 1
}
if (-not $exe) { throw "не нашёл VolchiyBrodUe.exe в $search" }
$exeDir = $exe.DirectoryName
Write-Host "exe: $($exe.FullName)"

$hasSmi = [bool](Get-Command nvidia-smi -ErrorAction SilentlyContinue)
$results = @()

foreach ($res in ($Resolutions -split ',' | ForEach-Object { $_.Trim() } | Where-Object { $_ })) {
    $parts = $res -split 'x'
    if ($parts.Count -ne 2) { throw "разрешение должно быть ВxШ, получено '$res'" }
    $w = [int]$parts[0]
    $h = [int]$parts[1]
    $tag = "{0}x{1}-{2}" -f $w, $h, $Quality
    $json = Join-Path $OutDir "ue-bench-$tag.json"
    $png = Join-Path $OutDir "ue-bench-$tag.png"
    Remove-Item $json, $png -ErrorAction SilentlyContinue

    # Повторы: у 1080p разброс между прогонами доходит до ~7%, поэтому по умолчанию
    # делаем несколько прогонов и в отчёт берём медианный по среднему FPS.
    $runs = @()
    for ($rep = 1; $rep -le $Repeat; $rep++) {
        $repTag = if ($Repeat -gt 1) { "$tag-r$rep" } else { $tag }
        $repJson = Join-Path $OutDir "ue-bench-$repTag.json"
        $repPng = Join-Path $OutDir "ue-bench-$repTag.png"
        $cliArgs = @(
            '-vbbench',
            "-vbbench-seconds=$Seconds",
            "-vbbench-width=$w",
            "-vbbench-height=$h",
            "-vbbench-quality=$Quality",
            "-vbbench-output=$repJson",
            "-vbbench-screenshot=$repPng"
        )
        Write-Host ("прогон {0} [{1}/{2}]: {3}" -f $res, $rep, $Repeat, ($cliArgs -join ' '))

        $peakVram = 0
        $attempt = 0
        do {
            $attempt++
            # Пауза перед запуском: окну и GPU нужно дождаться полного освобождения после
            # прошлого прогона. Без неё новый процесс изредка падает на старте без отчёта
            # (наблюдалось один раз на 2560×1440 medium) — поэтому есть ещё и повтор.
            Start-Sleep -Seconds 4
            Remove-Item $repJson, $repPng -ErrorAction SilentlyContinue
            $watch = [Diagnostics.Stopwatch]::StartNew()
            $proc = Start-Process -FilePath $exe.FullName -ArgumentList $cliArgs -WorkingDirectory $exeDir -PassThru
            while (-not $proc.HasExited) {
                if ($hasSmi) {
                    try {
                        $used = [int](& nvidia-smi --query-gpu=memory.used --format=csv,noheader,nounits 2>$null |
                            Select-Object -First 1)
                        if ($used -gt $peakVram) { $peakVram = $used }
                    } catch { }
                }
                Start-Sleep -Milliseconds 400
                $proc.Refresh()
            }
            $watch.Stop()
            if (Test-Path $repJson) { break }
            Write-Warning ("  прогон без отчёта (exit {0}), повтор" -f $proc.ExitCode)
        } while ($attempt -lt 2)

        $data = $null
        if (Test-Path $repJson) { $data = Get-Content $repJson -Raw | ConvertFrom-Json }
        $runs += [pscustomobject]@{
            Repeat = $rep
            Json   = $repJson
            Png    = $repPng
            Data   = $data
            Exit   = $proc.ExitCode
            Wall   = [math]::Round($watch.Elapsed.TotalSeconds, 1)
            Vram   = $peakVram
        }
        $avg = if ($data) { "{0:N1}" -f $data.avg_fps } else { '—' }
        Write-Host ("  → exit {0}, {1} с, avg {2} FPS, VRAM пик {3} МБ" -f `
            $proc.ExitCode, $runs[-1].Wall, $avg, $peakVram)
        if ($data -and $data.errors.Count -gt 0) {
            Write-Warning ("  ошибки отчёта: " + ($data.errors -join ' | '))
        }
        if ($data -and -not $data.balance_json_loaded) {
            Write-Warning ("  balance.json не прочитан: " + $data.balance_json_path)
        }
    }

    # Представительный прогон — медиана по среднему FPS; его JSON и PNG копируем под
    # каноническим именем ue-bench-<tag>.*, чтобы в отчёт и evidence попал именно он.
    $ok = @($runs | Where-Object { $_.Data })
    $med = if ($ok.Count -gt 0) {
        ($ok | Sort-Object { $_.Data.avg_fps })[[int][math]::Floor($ok.Count / 2)]
    } else { $runs[0] }
    if ($med.Data) {
        Copy-Item $med.Json $json -Force
        if (Test-Path $med.Png) { Copy-Item $med.Png $png -Force }
    }
    $spread = ''
    if ($ok.Count -gt 1) {
        $fps = $ok | ForEach-Object { [double]$_.Data.avg_fps }
        $spread = "{0:N1}-{1:N1}" -f ($fps | Measure-Object -Minimum).Minimum, ($fps | Measure-Object -Maximum).Maximum
    }

    $results += [pscustomobject]([ordered]@{
        Resolution = $res
        Quality    = $Quality
        Runs       = $ok.Count
        SpreadFps  = $spread
        ExitCode   = $med.Exit
        WallSec    = $med.Wall
        Ok         = if ($med.Data) { $med.Data.ok } else { $false }
        AvgFps     = if ($med.Data) { [math]::Round($med.Data.avg_fps, 1) } else { $null }
        Low1Pct    = if ($med.Data) { [math]::Round($med.Data.low_1pct_fps, 1) } else { $null }
        P95Ms      = if ($med.Data) { [math]::Round($med.Data.p95_frame_ms, 3) } else { $null }
        Frames     = if ($med.Data) { [int]$med.Data.frames } else { $null }
        PngSize    = if ($med.Data) { "{0}x{1}" -f $med.Data.screenshot.width, $med.Data.screenshot.height } else { '' }
        PeakVramMB = $med.Vram
    })
}

Write-Host ''
$results | Format-Table -AutoSize | Out-String -Width 200 | Write-Host

# Короткая сводка для передачи: куда легли файлы и хеши PNG.
Get-ChildItem $OutDir -Filter 'ue-bench-*' | Sort-Object Name | ForEach-Object {
    $hash = (Get-FileHash $_.FullName -Algorithm SHA256).Hash.Substring(0, 16)
    Write-Host ("{0,-34} {1,10:N0} Б  sha256:{2}…" -f $_.Name, $_.Length, $hash)
}
Write-Host "каталог: $OutDir"

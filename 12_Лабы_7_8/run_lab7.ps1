# =====================================================================
#  Лаба 7: индексы. Полный прогон опыта «до / после» в Docker.
#  Запуск из папки 12_Лабы_7_8:
#     powershell -ExecutionPolicy Bypass -File .\run_lab7.ps1
#  Результаты (таблицы с замерами) сохраняются в папку results\.
#  Время: 3–6 минут (генерация 3 млн строк и построение индексов).
# =====================================================================
$ErrorActionPreference = "Continue"
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$app  = (Resolve-Path (Join-Path $here "..\08_MVP_MedMonitor")).Path
$out  = Join-Path $here "results"
New-Item -ItemType Directory -Force $out | Out-Null
Set-Location $app

function Run-Psql([string]$db, [string]$file, [string]$log) {
    Write-Host ">>> $file  (база $db)" -ForegroundColor Cyan
    docker compose exec -T -e PGOPTIONS="-c client_min_messages=warning" db `
        psql -U clinic -d $db -v ON_ERROR_STOP=1 -f $file 2>&1 |
        Tee-Object -FilePath (Join-Path $out $log)
    if ($LASTEXITCODE -ne 0) { Write-Host "ОШИБКА в $file, см. results\$log" -ForegroundColor Red; exit 1 }
}

docker compose up -d db | Out-Null
Start-Sleep -Seconds 3
# скрипты курсового проекта и лабы копируются внутрь контейнера с PostgreSQL
docker compose exec -T db rm -rf /tmp/migr /tmp/lab7
docker compose cp "$app\db" db:/tmp/migr
docker compose cp "$here\lab7" db:/tmp/lab7

Run-Psql "postgres"   "/tmp/lab7/00_create_db.sql"      "lab7_00_create_db.txt"
foreach ($m in "001_schema", "002_functions", "003_care", "004_assistant", "005_seed") {
    Run-Psql "medmon_lab" "/tmp/migr/$m.sql" "lab7_migr_$m.txt" | Out-Null
}
Run-Psql "medmon_lab" "/tmp/lab7/01_generate_data.sql" "lab7_01_generate_data.txt"
Run-Psql "medmon_lab" "/tmp/lab7/02_measure_tools.sql" "lab7_02_measure_tools.txt" | Out-Null
Run-Psql "medmon_lab" "/tmp/lab7/03_before.sql"        "lab7_03_before.txt"
Run-Psql "medmon_lab" "/tmp/lab7/04_after.sql"         "lab7_04_after.txt"
Run-Psql "medmon_lab" "/tmp/lab7/05_experiments.sql"   "lab7_05_experiments.txt"
Run-Psql "medmon_lab" "/tmp/lab7/06_report.sql"        "lab7_06_report.txt"
Run-Psql "clinic"     "/tmp/lab7/07_show_indexes.sql"   "lab7_07_show_indexes.txt" | Out-Null
Write-Host "Готово. Итоговое сравнение: results\lab7_06_report.txt" -ForegroundColor Green

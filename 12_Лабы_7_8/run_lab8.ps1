# =====================================================================
#  Лаба 8: объекты базы курсового проекта (History, функции, поиск,
#  отчеты, журнал SSIS) в рабочей базе clinic + демонстрация.
#  Запуск из папки 12_Лабы_7_8:
#     powershell -ExecutionPolicy Bypass -File .\run_lab8.ps1
#  Скрипты можно запускать повторно: объекты пересоздаются.
# =====================================================================
$ErrorActionPreference = "Continue"
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$app  = (Resolve-Path (Join-Path $here "..\08_MVP_MedMonitor")).Path
$out  = Join-Path $here "results"
New-Item -ItemType Directory -Force $out | Out-Null
Set-Location $app

function Run-Psql([string]$file, [string]$log) {
    Write-Host ">>> $file" -ForegroundColor Cyan
    docker compose exec -T -e PGOPTIONS="-c client_min_messages=warning" db `
        psql -U clinic -d clinic -v ON_ERROR_STOP=1 -f $file 2>&1 |
        Tee-Object -FilePath (Join-Path $out $log)
    if ($LASTEXITCODE -ne 0) { Write-Host "ОШИБКА в $file, см. results\$log" -ForegroundColor Red; exit 1 }
}

docker compose up -d | Out-Null      # база и приложение (приложение само создает структуру и демо-семью)
Start-Sleep -Seconds 8
docker compose exec -T db rm -rf /tmp/lab8
docker compose cp "$here\lab8" db:/tmp/lab8

Run-Psql "/tmp/lab8/00_check_requirements.sql" "lab8_00_check_requirements.txt"
Run-Psql "/tmp/lab8/01_history.sql"            "lab8_01_history.txt"
Run-Psql "/tmp/lab8/02_scalar_functions.sql"   "lab8_02_scalar_functions.txt"
Run-Psql "/tmp/lab8/03_search_and_reports.sql" "lab8_03_search_and_reports.txt"
Run-Psql "/tmp/lab8/04_ssis_objects.sql"       "lab8_04_ssis_objects.txt"
Run-Psql "/tmp/lab8/05_demo.sql"               "lab8_05_demo.txt"
Run-Psql "/tmp/lab8/06_show_objects.sql"       "lab8_06_show_objects.txt" | Out-Null
Write-Host "Готово. Демонстрация: results\lab8_05_demo.txt" -ForegroundColor Green

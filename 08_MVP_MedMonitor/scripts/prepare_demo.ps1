# Подготовка к показу: свежие демо-данные + объекты лаб 7/8 + проверка часов на эмуляторе.
# Запуск (PowerShell):  powershell -ExecutionPolicy Bypass -File scripts\prepare_demo.ps1
# 1) резервная копия текущей базы (backups\clinic_before_reseed_*.dump)
# 2) база clinic пересоздается, приложение заново загружает демо-семью с датами «на сегодня»
# 3) заново ставятся объекты лабы 8 (History, функции, процедуры)
# 4) запускается проверка часов (09_WearOS_MedMonitor\tools\verify_wear.ps1)
$ErrorActionPreference = "Stop"
$app = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
Set-Location $app
Write-Host "== 1. Резервная копия базы" -ForegroundColor Cyan
Write-Host "   сборка приложения (первый раз 2-5 минут)..."
docker compose up -d --build
$stamp = Get-Date -Format "yyyyMMdd_HHmm"
docker compose exec -T backup sh -c "pg_dump -Fc -f /backups/clinic_before_reseed_$stamp.dump && ls -la /backups/clinic_before_reseed_$stamp.dump"
Write-Host "== 2. Свежие демо-данные" -ForegroundColor Cyan
docker compose exec -T backup psql -d postgres -c "DROP DATABASE clinic WITH (FORCE)" -c "CREATE DATABASE clinic"
docker compose restart app | Out-Null
$ok = $false
for ($i = 0; $i -lt 90; $i++) {
    try { $r = Invoke-WebRequest -UseBasicParsing http://127.0.0.1:8080/readyz -TimeoutSec 2; if ($r.StatusCode -eq 200) { $ok = $true; break } } catch {}
    Start-Sleep 2
}
if (-not $ok) { Write-Host "Приложение не поднялось, смотри: docker compose logs app" -ForegroundColor Red; exit 1 }
Start-Sleep 5
Write-Host "   приложение готово, демо-семья загружена"
Write-Host "== 3. Объекты лабы 8" -ForegroundColor Cyan
docker compose exec -T -e PGOPTIONS="-c client_min_messages=warning" backup sh -c "cd /backups/labs && for f in 01_history 02_scalar_functions 03_search_and_reports 04_ssis_objects; do psql -X -q -v ON_ERROR_STOP=1 -d clinic -f lab8/`$f.sql > /dev/null && echo `"   `$f ok`"; done"
Write-Host "== 4. Проверка часов на эмуляторе" -ForegroundColor Cyan
$wear = Join-Path (Split-Path -Parent $app) "09_WearOS_MedMonitor\tools\verify_wear.ps1"
powershell -ExecutionPolicy Bypass -File $wear
Write-Host "Готово. Отчет часов: 09_WearOS_MedMonitor\tools\wear_report.txt" -ForegroundColor Green

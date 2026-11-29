# Автоматическая проверка приложения MedMonitor на эмуляторе Wear OS.
# Запуск (PowerShell, из папки tools):
#   powershell -ExecutionPolicy Bypass -File .\verify_wear.ps1
# Что делает: запускает эмулятор часов (если не запущен), устанавливает APK,
# выдает разрешения, включает синтетические данные датчиков Health Services,
# настраивает адрес сервера, запускает мониторинг и ждет, пока часы передадут
# пульс. Если запущен сервер MedMonitor (Docker, порт 8080), проверка идет на
# настоящем сервере: часы автоматически регистрируются за главой семьи Алексеем Рогалем,
# а поступление данных проверяется через API. Иначе используется тестовый
# приемник receiver.ps1. Итог – файл wear_report.txt.
param(
    [string]$Avd = "",
    [int]$WaitSeconds = 240,
    [int]$Port = 8099,
    [string]$Server = "http://127.0.0.1:8080",
    [int]$PatientId = 1
)
$ErrorActionPreference = "Continue"
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$root = Split-Path -Parent $here
$apk = Join-Path $root "apk\MedMonitorWear-debug.apk"
$report = Join-Path $here "wear_report.txt"
$journal = Join-Path $here "wearcheck.jsonl"
$pkg = "by.bsuir.medmon.wear"
"" | Out-File $report -Encoding utf8
function Log($m) { $line = "[{0}] {1}" -f (Get-Date -Format "HH:mm:ss"), $m; Write-Host $line; Add-Content $report $line -Encoding utf8 }

# ---- Android SDK
$sdk = @($env:ANDROID_HOME, $env:ANDROID_SDK_ROOT, "$env:LOCALAPPDATA\Android\Sdk") | Where-Object { $_ -and (Test-Path $_) } | Select-Object -First 1
if (-not $sdk) { Log "ОШИБКА: Android SDK не найден (ожидался $env:LOCALAPPDATA\Android\Sdk)"; exit 1 }
$adb = Join-Path $sdk "platform-tools\adb.exe"
$emu = Join-Path $sdk "emulator\emulator.exe"
Log "SDK: $sdk"

# ---- эмулятор
$devices = & $adb devices | Select-String "emulator-\d+\s+device"
if (-not $devices) {
    if (-not $Avd) {
        $avds = & $emu -list-avds
        $Avd = ($avds | Where-Object { $_ -match "(?i)wear" } | Select-Object -First 1)
        if (-not $Avd) { $Avd = $avds | Select-Object -First 1 }
    }
    if (-not $Avd) { Log "ОШИБКА: нет виртуальных устройств (создайте Wear OS AVD в Device Manager)"; exit 1 }
    Log "Запуск эмулятора: $Avd"
    Start-Process -FilePath $emu -ArgumentList @("-avd", $Avd, "-no-snapshot-save", "-no-boot-anim") -WindowStyle Minimized
    & $adb wait-for-device
    for ($i = 0; $i -lt 120; $i++) {
        if ((& $adb shell getprop sys.boot_completed 2>$null) -match "1") { break }
        Start-Sleep -Seconds 2
    }
}
Log ("Устройство: " + ((& $adb shell getprop ro.product.model) -join "") + ", Android " + ((& $adb shell getprop ro.build.version.release) -join ""))
& $adb shell svc power stayon true | Out-Null
& $adb shell input keyevent KEYCODE_WAKEUP | Out-Null

# ---- установка и разрешения
Log "Установка APK…"
$inst = & $adb install -r -g $apk 2>&1
Log ("adb install: " + ($inst -join " "))
foreach ($p in @("android.permission.BODY_SENSORS", "android.permission.BODY_SENSORS_BACKGROUND", "android.permission.ACTIVITY_RECOGNITION")) {
    & $adb shell pm grant $pkg $p 2>$null | Out-Null
}
& $adb shell cmd appops set $pkg RUN_ANY_IN_BACKGROUND allow 2>$null | Out-Null
& $adb shell dumpsys deviceidle whitelist +$pkg 2>$null | Out-Null

# ---- синтетические данные Health Services (имитация ходьбы: пульс и шаги)
& $adb shell am broadcast -a "whs.USE_SYNTHETIC_PROVIDERS" com.google.android.wearable.healthservices | Out-Null
& $adb shell am broadcast -a "whs.synthetic.user.START_WALKING" com.google.android.wearable.healthservices | Out-Null
Log "Синтетические датчики Health Services включены (ходьба)"

# ---- идентификатор и ключ часов (приложение печатает их в журнал)
& $adb logcat -c
& $adb shell am force-stop $pkg
& $adb shell am start -n "$pkg/.MainActivity" --ez print_device true | Out-Null
$uid = $null; $key = $null
for ($i = 0; $i -lt 10; $i++) {
    Start-Sleep -Seconds 2
    $devLine = (& $adb logcat -d -s MedMon:V) | Select-String "DEVICE uid=(\S+) key=(\S+)" | Select-Object -Last 1
    if ($devLine) { $uid = $devLine.Matches[0].Groups[1].Value; $key = $devLine.Matches[0].Groups[2].Value; break }
}
if ($uid) { Log "Часы: $uid" }

# ---- режим проверки: настоящий сервер MedMonitor или тестовый приемник
$real = $false
try { $real = ((Invoke-WebRequest -UseBasicParsing -TimeoutSec 3 "$Server/readyz").Content -match "ready") } catch {}
if ($real -and -not $uid) { Log "ПРЕДУПРЕЖДЕНИЕ: идентификатор часов не получен из logcat — используется приемник"; $real = $false }
$recv = $null
if ($real -and $uid) {
    $hostPort = ([uri]$Server).Port
    $emuUrl = "http://10.0.2.2:$hostPort"
    Log "Найден сервер MedMonitor ($Server) – проверка на настоящем сервере"
    try {
        $login = Invoke-RestMethod -Method Post -Uri "$Server/api/auth/login" -ContentType "application/json" -Body '{"username":"alexey","password":"Passw0rd!"}'
        $auth = @{ Authorization = "Bearer " + $login.token }
        $body = @{ patientId = $PatientId; deviceUid = $uid; deviceKey = $key; model = "Wear OS (эмулятор)" } | ConvertTo-Json
        try { Invoke-RestMethod -Method Post -Uri "$Server/api/devices" -Headers $auth -ContentType "application/json; charset=utf-8" -Body ([Text.Encoding]::UTF8.GetBytes($body)) | Out-Null; Log "Часы зарегистрированы за членом семьи №$PatientId" }
        catch { Log "Регистрация часов: $($_.Exception.Message) (вероятно, уже зарегистрированы)" }
    } catch { Log "ОШИБКА входа администратора: $($_.Exception.Message)"; $real = $false }
}
if (-not $real) {
    $emuUrl = "http://10.0.2.2:$Port"
    Get-CimInstance Win32_Process -Filter "Name='powershell.exe'" -ErrorAction SilentlyContinue |
        Where-Object { $_.CommandLine -like "*receiver.ps1*" } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force }
    if (Test-Path $journal) { Remove-Item $journal }
    $recv = Start-Process -FilePath "powershell.exe" -ArgumentList @("-NoProfile", "-ExecutionPolicy", "Bypass", "-File", "`"$(Join-Path $here 'receiver.ps1')`"", "-Port", "$Port", "-Out", "`"$journal`"") -PassThru -WindowStyle Minimized
    Start-Sleep -Seconds 2
    $probe = Test-NetConnection -ComputerName 127.0.0.1 -Port $Port -WarningAction SilentlyContinue
    if ($probe.TcpTestSucceeded) { Log "Сервер MedMonitor не запущен – тестовый приемник слушает порт $Port" }
    else { Log "ОШИБКА: приемник на порту $Port не запустился" }
}
$emuPort = ([uri]$emuUrl).Port

# ---- настройка и запуск приложения
& $adb shell am start -n "$pkg/.MainActivity" --es server_url "$emuUrl" --ez monitoring true | Out-Null
Log "Приложение запущено (сервер $emuUrl), ожидание передачи данных до $WaitSeconds с…"

function Received {
    if ($real) {
        try {
            $list = Invoke-RestMethod -Uri "$Server/api/devices" -Headers $auth
            $d = $list | Where-Object { $_.deviceUid -eq $uid } | Select-Object -First 1
            $cnt = 0
            if ($d) { $cnt = [int]$d.measurements }
            return $cnt
        } catch { return 0 }
    }
    if ((Test-Path $journal) -and (Select-String -Path $journal -Pattern '"type":"telemetry".*"accepted":[1-9]' -Quiet)) { return 1 }
    return 0
}

$ok = $false
$got = 0
for ($t = 0; $t -lt $WaitSeconds; $t += 10) {
    Start-Sleep -Seconds 10
    $got = Received
    if ($got -gt 0) { $ok = $true; break }
    if ($t -eq 90) { & $adb shell am start -n "$pkg/.MainActivity" --ez upload_now true | Out-Null }
}

# ---- сбор результатов
$shot = Join-Path $here "wear_screen.png"
& $adb shell screencap -p /sdcard/medmon.png | Out-Null
& $adb pull /sdcard/medmon.png $shot 2>$null | Out-Null
& $adb shell input keyevent KEYCODE_BACK | Out-Null
Log "--- журнал приложения (logcat MedMon) ---"
(& $adb logcat -d -s MedMon:V) | Select-Object -Last 40 | ForEach-Object { Add-Content $report $_ -Encoding utf8 }
if ($real) {
    Log ("--- сервер MedMonitor: измерений от часов $uid – " + (Received) + " ---")
} else {
    Log "--- принято приемником ---"
    if (Test-Path $journal) { Get-Content $journal -Encoding utf8 | ForEach-Object { Add-Content $report $_ -Encoding utf8 } }
    if ($recv) { Stop-Process -Id $recv.Id -Force -ErrorAction SilentlyContinue }
}
if (-not $ok) {
    # диагностика сети эмулятора
    Log "--- диагностика ---"
    Log ("Маршрут по умолчанию: " + ((& $adb shell ip route) -join " | "))
}
& $adb shell svc power stayon false | Out-Null
if ($ok -and $real) { Log "РЕЗУЛЬТАТ: PASS – часы измерили пульс и передали данные на сервер MedMonitor (член семьи №$PatientId, раздел «Устройства» у главы семьи)" }
elseif ($ok) { Log "РЕЗУЛЬТАТ: PASS – часы измерили пульс и передали пакет на тестовый приемник" }
else { Log "РЕЗУЛЬТАТ: FAIL – данные не поступили за $WaitSeconds с (см. журнал выше)" }
Log "Отчет: $report; снимок экрана: $shot"

# Автоматическая проверка приложения MedMonitor на эмуляторе Wear OS.
# Запуск (PowerShell, из папки tools):
#   powershell -ExecutionPolicy Bypass -File .\verify_wear.ps1
# Что делает: запускает эмулятор часов (если не запущен), устанавливает APK,
# выдает разрешения, включает синтетические данные датчиков Health Services,
# настраивает адрес сервера, запускает мониторинг и ждет, пока часы передадут
# пульс на тестовый приемник wearcheck.exe. Итог – файл wear_report.txt.
param(
    [string]$Avd = "",
    [int]$WaitSeconds = 240,
    [int]$Port = 8099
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

# ---- тестовый приемник телеметрии
Get-Process wearcheck -ErrorAction SilentlyContinue | Stop-Process -Force
if (Test-Path $journal) { Remove-Item $journal }
$recv = Start-Process -FilePath (Join-Path $here "wearcheck\wearcheck.exe") -ArgumentList @("-addr", "127.0.0.1:$Port", "-out", $journal) -PassThru -WindowStyle Minimized
Start-Sleep -Seconds 1
Log "Приемник wearcheck запущен на порту $Port (из эмулятора: http://10.0.2.2:$Port)"

# ---- установка и разрешения
Log "Установка APK…"
$inst = & $adb install -r -g $apk 2>&1
Log ("adb install: " + ($inst -join " "))
foreach ($p in @("android.permission.BODY_SENSORS", "android.permission.BODY_SENSORS_BACKGROUND", "android.permission.ACTIVITY_RECOGNITION")) {
    & $adb shell pm grant $pkg $p 2>$null | Out-Null
}
& $adb shell cmd appops set $pkg RUN_ANY_IN_BACKGROUND allow 2>$null | Out-Null

# ---- синтетические данные Health Services (имитация ходьбы: пульс и шаги)
& $adb shell am broadcast -a "whs.USE_SYNTHETIC_PROVIDERS" com.google.android.wearable.healthservices | Out-Null
& $adb shell am broadcast -a "whs.synthetic.user.START_WALKING" com.google.android.wearable.healthservices | Out-Null
Log "Синтетические датчики Health Services включены (ходьба)"

# ---- настройка и запуск приложения
& $adb logcat -c
& $adb shell am force-stop $pkg
& $adb shell am start -n "$pkg/.MainActivity" --es server_url "http://10.0.2.2:$Port" --ez monitoring true --ez print_device true | Out-Null
Log "Приложение запущено, ожидание передачи данных до $WaitSeconds с…"

$ok = $false
for ($t = 0; $t -lt $WaitSeconds; $t += 10) {
    Start-Sleep -Seconds 10
    if ((Test-Path $journal) -and (Select-String -Path $journal -Pattern '"type":"telemetry".*"accepted":[1-9]' -Quiet)) { $ok = $true; break }
    if ($t -eq 90) { & $adb shell am start -n "$pkg/.MainActivity" --ez upload_now true | Out-Null }
}

# ---- сбор результатов
$shot = Join-Path $here "wear_screen.png"
& $adb shell screencap -p /sdcard/medmon.png | Out-Null
& $adb pull /sdcard/medmon.png $shot 2>$null | Out-Null
& $adb shell input keyevent KEYCODE_BACK | Out-Null
Log "--- журнал приложения (logcat MedMon) ---"
(& $adb logcat -d -s MedMon:V) | Select-Object -Last 40 | ForEach-Object { Add-Content $report $_ -Encoding utf8 }
Log "--- принято приемником ---"
if (Test-Path $journal) { Get-Content $journal -Encoding utf8 | ForEach-Object { Add-Content $report $_ -Encoding utf8 } }
Stop-Process -Id $recv.Id -Force -ErrorAction SilentlyContinue
& $adb shell svc power stayon false | Out-Null
if ($ok) { Log "РЕЗУЛЬТАТ: PASS – часы измерили пульс и передали пакет на сервер" }
else { Log "РЕЗУЛЬТАТ: FAIL – данные не поступили за $WaitSeconds с (см. журнал выше)" }
Log "Отчет: $report; снимок экрана: $shot"

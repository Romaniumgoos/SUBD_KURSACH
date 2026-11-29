# Имитация моста Health Connect: телефон члена семьи пересылает в MedMonitor
# измерения медицинских приборов с Bluetooth (тонометр, глюкометр, термометр,
# весы), которые сохранились в Health Connect. Протокол тот же, что у часов:
# POST /api/telemetry с ключом устройства, у измерений source = "DEVICE".
#
#   powershell -ExecutionPolicy Bypass -File scripts\health_connect_demo.ps1
#   параметры: -Server http://localhost:8080 -PatientId 2 -Sys 172 -Dia 104 -Glucose 12.4
param(
    [string]$Server = "http://localhost:8080",
    [int]$PatientId = 2,
    [int]$Sys = 172, [int]$Dia = 104, [int]$Pulse = 88,
    [double]$Glucose = 12.4
)
$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [Text.Encoding]::UTF8

# 1. глава семьи регистрирует телефон члена семьи как устройство (один раз)
$login = Invoke-RestMethod "$Server/api/auth/login" -Method Post -ContentType "application/json" `
    -Body (@{ username = "alexey"; password = "Passw0rd!" } | ConvertTo-Json)
$auth = @{ Authorization = "Bearer $($login.token)" }
$uid = "HC-PHONE-$PatientId"
$key = "hcphone$('{0:d5}' -f $PatientId)"
try {
    Invoke-RestMethod "$Server/api/devices" -Method Post -Headers $auth -ContentType "application/json" `
        -Body (@{ patientId = $PatientId; deviceUid = $uid; deviceKey = $key; model = "Телефон: Health Connect" } | ConvertTo-Json) | Out-Null
    Write-Host "Телефон $uid зарегистрирован за членом семьи №$PatientId"
} catch {
    Write-Host "Телефон $uid уже зарегистрирован"
}

# 2. мост передает новые записи Health Connect (BloodPressure, BloodGlucose, HeartRate)
$now = (Get-Date).ToUniversalTime()
$packet = @{ measurements = @(
    @{ source = "DEVICE"; recordedAt = $now.AddMinutes(-2).ToString("o"); vitals = @{ BP_SYS = $Sys; BP_DIA = $Dia; PULSE = $Pulse } },
    @{ source = "DEVICE"; recordedAt = $now.AddMinutes(-1).ToString("o"); vitals = @{ GLUCOSE = $Glucose } }
) } | ConvertTo-Json -Depth 5
$r = Invoke-RestMethod "$Server/api/telemetry" -Method Post -ContentType "application/json; charset=utf-8" `
    -Headers @{ "X-Device-Id" = $uid; "X-Device-Key" = $key } -Body ([Text.Encoding]::UTF8.GetBytes($packet))
Write-Host "Принято показателей: $($r.vitals), создано оповещений: $($r.alerts)"
Write-Host "Откройте «Семья» → карточку члена семьи: «Показатели здоровья», значения с меткой «прибор»; помощник учтет их при анализе трендов."

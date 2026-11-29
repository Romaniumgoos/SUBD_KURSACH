# Тестовый приемник телеметрии на PowerShell (без сторонних программ):
# тот же протокол, что у сервера АИС – GET /api/telemetry/ping и POST /api/telemetry.
# Принятые пакеты записываются в журнал JSON Lines.
param([int]$Port = 8099, [string]$Out = "wearcheck.jsonl")
$listener = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Loopback, $Port)
$listener.Start()
Write-Host "Приемник телеметрии: 127.0.0.1:$Port (из эмулятора http://10.0.2.2:$Port)"
$utf8 = [System.Text.UTF8Encoding]::new($false)
function Record($obj) {
    $obj["at"] = (Get-Date).ToUniversalTime().ToString("s") + "Z"
    $line = $obj | ConvertTo-Json -Compress
    [System.IO.File]::AppendAllText($Out, $line + "`n", $utf8)
    Write-Host $line
}
while ($true) {
    $client = $listener.AcceptTcpClient()
    try {
        $stream = $client.GetStream()
        $stream.ReadTimeout = 10000
        # заголовки запроса
        $buf = New-Object System.Collections.Generic.List[byte]
        while ($true) {
            $b = $stream.ReadByte(); if ($b -lt 0) { break }
            $buf.Add([byte]$b)
            $n = $buf.Count
            if ($n -ge 4 -and $buf[$n-4] -eq 13 -and $buf[$n-3] -eq 10 -and $buf[$n-2] -eq 13 -and $buf[$n-1] -eq 10) { break }
        }
        $head = $utf8.GetString($buf.ToArray())
        $lines = $head -split "`r`n"
        $reqLine = $lines[0]
        $h = @{}
        foreach ($l in $lines[1..($lines.Count-1)]) { if ($l -match '^([^:]+):\s*(.*)$') { $h[$matches[1].ToLower()] = $matches[2] } }
        $len = 0; if ($h.ContainsKey("content-length")) { $len = [int]$h["content-length"] }
        $body = New-Object byte[] $len
        $read = 0; while ($read -lt $len) { $r = $stream.Read($body, $read, $len - $read); if ($r -le 0) { break }; $read += $r }
        $text = $utf8.GetString($body, 0, $read)
        $dev = $h["x-device-id"]; $key = $h["x-device-key"]
        $okDev = ($dev -and $dev.Length -gt 5 -and $key -and $key.Length -ge 12)
        $code = 200; $resp = '{"patient":"Тестовый член семьи"}'
        if (-not $okDev) {
            $code = 401; $resp = '{"error":"устройство не зарегистрировано"}'
            Record @{ type = "request"; line = $reqLine; error = "нет заголовков устройства" }
        } elseif ($reqLine -like "POST /api/telemetry*") {
            try {
                $data = $text | ConvertFrom-Json
                $items = @($data.measurements)
                $pulses = @($items | Where-Object { $_.pulse -ne $null } | ForEach-Object { [int]$_.pulse })
                $steps = @($items | Where-Object { $_.steps -ne $null } | ForEach-Object { [int]$_.steps })
                $code = 202
                $alerts = 0; if ($pulses.Count -and ($pulses | Measure-Object -Maximum).Maximum -gt 120) { $alerts = 1 }
                $resp = '{"accepted":' + $items.Count + ',"duplicates":0,"alerts":' + $alerts + '}'
                $rec = [ordered]@{ type = "telemetry"; device = $dev; count = $items.Count; accepted = $items.Count }
                if ($pulses.Count) { $rec["pulseMin"] = ($pulses | Measure-Object -Minimum).Minimum; $rec["pulseMax"] = ($pulses | Measure-Object -Maximum).Maximum }
                if ($steps.Count) { $rec["steps"] = $steps[-1] }
                $rec["first"] = $items[0].recordedAt; $rec["last"] = $items[-1].recordedAt
                Record $rec
            } catch {
                $code = 400; $resp = '{"error":"неверный формат пакета"}'
                Record @{ type = "telemetry"; device = $dev; error = "формат: $($_.Exception.Message)" }
            }
        } else {
            Record @{ type = "ping"; device = $dev; ok = $true }
        }
        $status = @{ 200 = "OK"; 202 = "Accepted"; 400 = "Bad Request"; 401 = "Unauthorized" }[$code]
        $rb = $utf8.GetBytes($resp)
        $hdr = "HTTP/1.1 $code $status`r`nContent-Type: application/json; charset=utf-8`r`nContent-Length: $($rb.Length)`r`nConnection: close`r`n`r`n"
        $hb = [System.Text.Encoding]::ASCII.GetBytes($hdr)
        $stream.Write($hb, 0, $hb.Length); $stream.Write($rb, 0, $rb.Length); $stream.Flush()
    } catch { Write-Host "ошибка: $($_.Exception.Message)" }
    finally { $client.Close() }
}

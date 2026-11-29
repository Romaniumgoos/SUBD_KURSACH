package by.bsuir.medmon.wear

import android.Manifest
import android.app.Application
import android.content.pm.PackageManager
import android.os.Build
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import android.util.Log
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalHapticFeedback
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.content.ContextCompat
import androidx.lifecycle.lifecycleScope
import androidx.wear.compose.foundation.lazy.ScalingLazyColumn
import androidx.wear.compose.foundation.lazy.rememberScalingLazyListState
import androidx.wear.compose.material.Chip
import androidx.wear.compose.material.ChipDefaults
import androidx.wear.compose.material.ListHeader
import androidx.wear.compose.material.MaterialTheme
import androidx.wear.compose.material.PositionIndicator
import androidx.wear.compose.material.Scaffold
import androidx.wear.compose.material.Text
import androidx.wear.compose.material.TimeText
import androidx.wear.compose.material.ToggleChip
import androidx.wear.compose.material.ToggleChipDefaults
import androidx.wear.compose.material.Vignette
import androidx.wear.compose.material.VignettePosition
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

class MedMonApp : Application() {
    override fun onCreate() {
        super.onCreate()
        if (Settings(this).monitoringEnabled) UploadWorker.schedulePeriodic(this)
    }
}

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        applyIntent(intent)
        setContent { MaterialTheme { MainScreen() } }
    }

    override fun onNewIntent(intent: android.content.Intent) {
        super.onNewIntent(intent)
        applyIntent(intent)
    }

    /**
     * Настройка без ручного ввода (adb / сценарий проверки на эмуляторе):
     * am start -n by.bsuir.medmon.wear/.MainActivity --es server_url http://10.0.2.2:8090 --ez monitoring true
     */
    private fun applyIntent(i: android.content.Intent?) {
        if (applicationInfo.flags and android.content.pm.ApplicationInfo.FLAG_DEBUGGABLE == 0) return
        val settings = Settings(this)
        i?.getStringExtra("server_url")?.let { settings.serverUrl = it; Log.i(TAG, "server_url=${settings.serverUrl}") }
        if (i?.hasExtra("monitoring") == true) {
            val on = i.getBooleanExtra("monitoring", false)
            lifecycleScope.launch {
                runCatching { if (on) PassiveMonitoring.start(this@MainActivity) else PassiveMonitoring.stop(this@MainActivity) }
                    .onFailure { Log.w(TAG, "monitoring: ${it.message}") }
                Log.i(TAG, "monitoring=${settings.monitoringEnabled}")
            }
        }
        if (i?.getBooleanExtra("upload_now", false) == true) UploadWorker.enqueueNow(this)
        if (i?.getBooleanExtra("print_device", false) == true)
            Log.i(TAG, "DEVICE uid=${settings.deviceUid} key=${settings.deviceKey}")
    }
}

// Единая палитра Soft Clinical Slate & Teal (синхронизирована с Figma Design System)
private val WatchCanvas = Color(0xFF091114)
private val WatchSurface = Color(0xFF111C21)
private val WatchSurfaceAlt = Color(0xFF18272D)
private val WatchBorder = Color(0xFF22363E)
private val WatchTeal = Color(0xFF14B8A6)
private val WatchTealBright = Color(0xFF2DD4BF)
private val WatchRed = Color(0xFFEF4444)
private val WatchRedSoft = Color(0xFF3A161A)
private val WatchAmber = Color(0xFFFBBF24)
private val WatchAmberSoft = Color(0xFF2E2412)
private val WatchText = Color(0xFFF1F6F8)
private val WatchMuted = Color(0xFF9EB3BC)

@Composable
fun MainScreen() {
    val context = LocalContext.current
    val haptic = LocalHapticFeedback.current
    val settings = remember { Settings(context) }
    val store = remember { MeasurementStore(context) }
    val api = remember { ApiClient(settings) }
    val scope = rememberCoroutineScope()

    var lang by remember { mutableStateOf(settings.language) }
    val en = lang == "en"
    var granted by remember { mutableStateOf(hasPermission(context, Manifest.permission.BODY_SENSORS)) }
    var bgGranted by remember {
        mutableStateOf(Build.VERSION.SDK_INT < 33 || hasPermission(context, Manifest.permission.BODY_SENSORS_BACKGROUND))
    }
    var monitoring by remember { mutableStateOf(settings.monitoringEnabled) }
    var livePulse by remember { mutableStateOf<Int?>(null) }
    var pending by remember { mutableIntStateOf(store.size()) }
    var status by remember { mutableStateOf(settings.lastStatus) }
    var server by remember { mutableStateOf(settings.serverUrl) }
    var patient by remember { mutableStateOf<String?>(null) }
    var companion by remember { mutableStateOf<CompanionData?>(null) }
    var showQr by remember { mutableStateOf(false) }
    var steps by remember { mutableIntStateOf(settings.lastSteps) }
    var sosCountdown by remember { mutableIntStateOf(0) }

    val backgroundPermission = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { ok ->
        bgGranted = ok
    }
    val permissions = rememberLauncherForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) { res ->
        granted = res[Manifest.permission.BODY_SENSORS] == true
        if (granted && Build.VERSION.SDK_INT >= 33) backgroundPermission.launch(Manifest.permission.BODY_SENSORS_BACKGROUND)
    }
    LaunchedEffect(Unit) {
        if (!granted) permissions.launch(arrayOf(Manifest.permission.BODY_SENSORS, Manifest.permission.ACTIVITY_RECOGNITION))
    }

    suspend fun syncCompanion() {
        val r = withContext(Dispatchers.IO) { api.companion() }
        if (r is ApiResult.Ok) {
            val data = api.parseCompanion(r.body)
            companion = data
            if (data.patient.isNotBlank()) patient = (if (en) "Owner: " else "Владелец: ") + data.patient
        }
    }

    DisposableEffect(granted) {
        val live = LiveHeartRate(context) { v, _ -> if (v != null) livePulse = v }
        if (granted) live.start()
        onDispose { scope.launch { live.stop() } }
    }
    LaunchedEffect(Unit) {
        syncCompanion()
        while (true) {
            pending = withContext(Dispatchers.IO) { store.size() }
            status = settings.lastStatus
            steps = settings.lastSteps
            monitoring = settings.monitoringEnabled
            delay(3_000)
        }
    }
    // Автосброс подтверждения SOS через 5 секунд
    LaunchedEffect(sosCountdown) {
        if (sosCountdown > 0) {
            delay(1_000)
            sosCountdown--
        }
    }

    if (showQr) {
        // Экран QR-кода: с отступами от круглого ободка экрана (60%), чтобы угловые метки читались целиком
        val bmp = remember(server) { Qr.bitmap(settings.qrPayload()).asImageBitmap() }
        Box(
            Modifier.fillMaxSize().background(WatchCanvas).clickable { showQr = false },
            contentAlignment = Alignment.Center,
        ) {
            Column(horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(6.dp)) {
                Text(settings.deviceUid, fontSize = 11.sp, color = WatchTealBright, fontFamily = FontFamily.Monospace)
                Box(
                    Modifier.fillMaxSize(0.60f).background(Color.White, RoundedCornerShape(12.dp)).padding(6.dp),
                    contentAlignment = Alignment.Center,
                ) {
                    Image(bitmap = bmp, contentDescription = "QR", modifier = Modifier.fillMaxSize())
                }
                Text(if (en) "Tap to close" else "Нажмите для возврата", fontSize = 10.sp, color = WatchMuted)
            }
        }
        return
    }

    val listState = rememberScalingLazyListState()
    Scaffold(
        modifier = Modifier.background(WatchCanvas),
        timeText = { TimeText() },
        vignette = { Vignette(vignettePosition = VignettePosition.TopAndBottom) },
        positionIndicator = { PositionIndicator(scalingLazyListState = listState) },
    ) {
        ScalingLazyColumn(
            state = listState,
            modifier = Modifier.fillMaxSize().background(WatchCanvas),
            contentPadding = PaddingValues(horizontal = 12.dp, vertical = 28.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            // 1. Главный блок пульса, шагов и владельца
            item {
                Column(
                    horizontalAlignment = Alignment.CenterHorizontally,
                    modifier = Modifier.fillMaxWidth().padding(bottom = 2.dp),
                ) {
                    Text(
                        "♥ ${livePulse ?: settings.lastPulse.takeIf { it > 0 } ?: "--"}",
                        fontSize = 36.sp,
                        fontWeight = FontWeight.ExtraBold,
                        color = WatchRed,
                    )
                    Text(if (en) "bpm" else "уд/мин", fontSize = 11.sp, color = WatchMuted)
                    if (steps >= 0) {
                        Text(
                            (if (en) "Steps: " else "Шаги: ") + "%,d".format(Locale("ru"), steps),
                            fontSize = 13.sp,
                            fontWeight = FontWeight.Medium,
                            color = WatchText,
                        )
                    }
                    companion?.patient?.takeIf { it.isNotBlank() }?.let { owner ->
                        Text(owner, fontSize = 11.sp, color = WatchTealBright, maxLines = 1, overflow = TextOverflow.Ellipsis)
                    }
                }
            }

            if (granted && !bgGranted && Build.VERSION.SDK_INT >= 33) {
                item {
                    Chip(
                        onClick = { backgroundPermission.launch(Manifest.permission.BODY_SENSORS_BACKGROUND) },
                        label = { Text(if (en) "Allow background sensor" else "Разрешить датчик в фоне", fontSize = 12.sp) },
                        colors = ChipDefaults.primaryChipColors(backgroundColor = WatchAmberSoft, contentColor = WatchAmber),
                        modifier = Modifier.fillMaxWidth(),
                    )
                }
            }

            // 2. Мониторинг и очередь
            item {
                ToggleChip(
                    checked = monitoring,
                    onCheckedChange = { on ->
                        haptic.performHapticFeedback(HapticFeedbackType.LongPress)
                        scope.launch {
                            runCatching {
                                if (on) PassiveMonitoring.start(context) else PassiveMonitoring.stop(context)
                            }.onFailure { settings.lastStatus = "Health Services: ${it.message}" }
                            monitoring = settings.monitoringEnabled
                        }
                    },
                    enabled = granted,
                    label = { Text(if (en) "Monitoring" else "Мониторинг") },
                    secondaryLabel = {
                        Text(
                            if (monitoring) (if (en) "background active" else "в фоне")
                            else (if (en) "paused" else "выключен")
                        )
                    },
                    colors = ToggleChipDefaults.toggleChipColors(
                        checkedStartBackgroundColor = WatchSurfaceAlt,
                        checkedEndBackgroundColor = WatchSurface,
                        uncheckedStartBackgroundColor = WatchSurface,
                        uncheckedEndBackgroundColor = WatchSurface,
                        checkedContentColor = WatchText,
                        checkedToggleControlColor = WatchTealBright,
                        uncheckedContentColor = WatchMuted,
                    ),
                    toggleControl = {
                        androidx.wear.compose.material.Icon(
                            imageVector = ToggleChipDefaults.switchIcon(monitoring),
                            contentDescription = null,
                        )
                    },
                    modifier = Modifier.fillMaxWidth(),
                )
            }

            item {
                Column(
                    Modifier.fillMaxWidth().background(WatchSurface, RoundedCornerShape(14.dp))
                        .border(1.dp, WatchBorder, RoundedCornerShape(14.dp)).padding(horizontal = 12.dp, vertical = 8.dp),
                    horizontalAlignment = Alignment.CenterHorizontally,
                ) {
                    Text(
                        (if (en) "Queue: " else "В очереди: ") + pending,
                        fontSize = 12.sp,
                        fontWeight = FontWeight.SemiBold,
                        color = if (pending > 0) WatchTealBright else WatchText,
                    )
                    Text(
                        status + if (settings.lastSync > 0) " · " + timeFmt(settings.lastSync) else "",
                        fontSize = 10.sp,
                        color = WatchMuted,
                        textAlign = TextAlign.Center,
                        maxLines = 2,
                        overflow = TextOverflow.Ellipsis,
                    )
                }
            }

            item {
                Chip(
                    onClick = {
                        haptic.performHapticFeedback(HapticFeedbackType.TextHandleMove)
                        UploadWorker.enqueueNow(context)
                        settings.lastStatus = if (en) "Syncing…" else "Отправка…"
                        status = settings.lastStatus
                        scope.launch { syncCompanion() }
                    },
                    label = { Text(if (en) "Sync now" else "Отправить сейчас") },
                    colors = ChipDefaults.primaryChipColors(backgroundColor = WatchTeal, contentColor = WatchCanvas),
                    modifier = Modifier.fillMaxWidth(),
                )
            }

            // 3. Оповещения и лекарства с сервера (/api/telemetry/companion)
            val openAlerts = companion?.alerts.orEmpty()
            if (openAlerts.isNotEmpty()) {
                item { ListHeader { Text(if (en) "Alerts (${openAlerts.size})" else "Оповещения (${openAlerts.size})", color = WatchAmber) } }
                openAlerts.take(2).forEach { alert ->
                    item {
                        Chip(
                            onClick = {
                                haptic.performHapticFeedback(HapticFeedbackType.LongPress)
                                scope.launch {
                                    val r = withContext(Dispatchers.IO) { api.confirmAlert(alert.id) }
                                    if (r is ApiResult.Ok) syncCompanion()
                                }
                            },
                            label = { Text(alert.message, fontSize = 12.sp, maxLines = 2, overflow = TextOverflow.Ellipsis) },
                            secondaryLabel = { Text(if (en) "Tap to confirm" else "Нажмите: ознакомлен", fontSize = 10.sp) },
                            colors = ChipDefaults.primaryChipColors(
                                backgroundColor = if (alert.level == "CRITICAL") WatchRedSoft else WatchAmberSoft,
                                contentColor = if (alert.level == "CRITICAL") WatchRed else WatchAmber,
                            ),
                            modifier = Modifier.fillMaxWidth(),
                        )
                    }
                }
            }

            val dueMeds = companion?.intakes.orEmpty().filter { it.status == "PLANNED" || it.status == "MISSED" }
            item {
                ListHeader {
                    Text(
                        if (en) "Medications (${dueMeds.size})" else "Лекарства (${dueMeds.size})",
                        color = WatchTealBright,
                    )
                }
            }
            if (dueMeds.isEmpty()) {
                item {
                    Text(
                        if (companion == null) (if (en) "Connect watch to sync doses" else "Привяжите часы для плана приема")
                        else (if (en) "All planned doses done" else "Все приемы отмечены"),
                        fontSize = 11.sp,
                        color = WatchMuted,
                        textAlign = TextAlign.Center,
                        modifier = Modifier.fillMaxWidth().padding(vertical = 4.dp),
                    )
                }
            } else {
                dueMeds.take(3).forEach { intake ->
                    val hm = intake.scheduledAt.drop(11).take(5)
                    item {
                        Chip(
                            onClick = {
                                haptic.performHapticFeedback(HapticFeedbackType.LongPress)
                                scope.launch {
                                    val r = withContext(Dispatchers.IO) { api.markIntake(intake.id, "TAKEN") }
                                    when (r) {
                                        is ApiResult.Ok -> {
                                            settings.lastStatus = (if (en) "Taken: " else "Принят: ") + intake.drugName
                                            status = settings.lastStatus
                                            syncCompanion()
                                        }
                                        is ApiResult.Rejected -> { settings.lastStatus = r.message; status = r.message }
                                        is ApiResult.Error -> { settings.lastStatus = r.message; status = r.message }
                                        is ApiResult.Unauthorized -> { settings.lastStatus = r.message; status = r.message }
                                    }
                                }
                            },
                            label = { Text("${intake.drugName} ${intake.dosage}", fontSize = 12.sp, maxLines = 1, overflow = TextOverflow.Ellipsis) },
                            secondaryLabel = { Text(if (en) "$hm · Tap: Taken" else "$hm · Нажмите: принял", fontSize = 10.sp) },
                            colors = ChipDefaults.primaryChipColors(backgroundColor = WatchSurfaceAlt, contentColor = WatchText),
                            modifier = Modifier.fillMaxWidth(),
                        )
                    }
                }
            }

            // 4. Экстренный вызов SOS с 5-секундным автосбросом и отменой
            item { ListHeader { Text(if (en) "Emergency" else "Экстренно", color = WatchRed) } }
            item {
                val armed = sosCountdown > 0
                Chip(
                    onClick = {
                        haptic.performHapticFeedback(HapticFeedbackType.LongPress)
                        if (!armed) {
                            sosCountdown = 5
                            return@Chip
                        }
                        sosCountdown = 0
                        store.add(listOf(sosMeasurement(java.time.Instant.now())))
                        UploadWorker.enqueueNow(context)
                        settings.lastStatus = if (en) "SOS sent to family & doctor" else "Сигнал «Мне плохо» отправляется родным и врачу"
                        status = settings.lastStatus
                    },
                    label = {
                        Text(
                            if (armed) (if (en) "Send SOS (${sosCountdown}s)" else "Отправить SOS (${sosCountdown}с)")
                            else (if (en) "SOS · Need Help" else "Мне плохо (SOS)"),
                            fontWeight = FontWeight.Bold,
                        )
                    },
                    secondaryLabel = {
                        Text(
                            if (armed) (if (en) "tap again to confirm" else "нажмите для отправки")
                            else (if (en) "alert family & doctor" else "сообщить родным и врачу")
                        )
                    },
                    colors = ChipDefaults.primaryChipColors(
                        backgroundColor = if (armed) WatchRed else WatchRedSoft,
                        contentColor = if (armed) Color.White else WatchRed,
                    ),
                    modifier = Modifier.fillMaxWidth(),
                )
            }
            if (sosCountdown > 0) {
                item {
                    Chip(
                        onClick = { sosCountdown = 0 },
                        label = { Text(if (en) "Cancel SOS" else "Отмена") },
                        colors = ChipDefaults.secondaryChipColors(backgroundColor = WatchSurface, contentColor = WatchText),
                        modifier = Modifier.fillMaxWidth(),
                    )
                }
            }

            // 5. Подключение, QR и язык
            item { ListHeader { Text(if (en) "Connection" else "Подключение", color = WatchMuted) } }
            item {
                Column(
                    Modifier.fillMaxWidth().background(WatchSurface, RoundedCornerShape(14.dp))
                        .border(1.dp, WatchBorder, RoundedCornerShape(14.dp)).padding(10.dp),
                    verticalArrangement = Arrangement.spacedBy(3.dp),
                ) {
                    Text(if (en) "Server URL" else "Сервер", fontSize = 10.sp, color = WatchMuted)
                    BasicTextField(
                        value = server,
                        onValueChange = { server = it; settings.serverUrl = it },
                        singleLine = true,
                        cursorBrush = SolidColor(WatchTealBright),
                        textStyle = TextStyle(color = WatchText, fontSize = 12.sp, fontFamily = FontFamily.Monospace),
                        modifier = Modifier.fillMaxWidth(),
                    )
                }
            }
            item {
                Column(Modifier.fillMaxWidth().padding(4.dp), horizontalAlignment = Alignment.CenterHorizontally) {
                    Text("ID: ${settings.deviceUid}", fontSize = 12.sp, fontFamily = FontFamily.Monospace, color = WatchTealBright)
                    Text(
                        (if (en) "Key: " else "Ключ: ") + settings.deviceKeyFormatted,
                        fontSize = 12.sp,
                        fontFamily = FontFamily.Monospace,
                        color = WatchText,
                    )
                }
            }
            item {
                Chip(
                    onClick = { showQr = true },
                    label = { Text(if (en) "Pairing QR Code" else "QR для регистрации") },
                    secondaryLabel = { Text(if (en) "show to family admin" else "показать главе семьи") },
                    colors = ChipDefaults.secondaryChipColors(backgroundColor = WatchSurfaceAlt, contentColor = WatchText),
                    modifier = Modifier.fillMaxWidth(),
                )
            }
            item {
                Chip(
                    onClick = {
                        scope.launch {
                            val r = withContext(Dispatchers.IO) { api.ping() }
                            patient = when (r) {
                                is ApiResult.Ok -> {
                                    syncCompanion()
                                    (if (en) "Owner: " else "Владелец: ") + r.body.optString("patient")
                                }
                                is ApiResult.Unauthorized -> if (en) "Not paired yet" else "Часы не зарегистрированы"
                                is ApiResult.Rejected -> r.message
                                is ApiResult.Error -> r.message
                            }
                        }
                    },
                    label = { Text(if (en) "Check connection" else "Проверить связь") },
                    secondaryLabel = patient?.let { { Text(it, maxLines = 1, overflow = TextOverflow.Ellipsis) } },
                    colors = ChipDefaults.secondaryChipColors(backgroundColor = WatchSurface, contentColor = WatchText),
                    modifier = Modifier.fillMaxWidth(),
                )
            }
            item {
                Chip(
                    onClick = {
                        val next = if (lang == "ru") "en" else "ru"
                        settings.language = next
                        lang = next
                    },
                    label = { Text(if (en) "Language: English" else "Язык: Русский") },
                    secondaryLabel = { Text(if (en) "Switch to RU" else "Переключить на EN") },
                    colors = ChipDefaults.secondaryChipColors(backgroundColor = WatchSurface, contentColor = WatchMuted),
                    modifier = Modifier.fillMaxWidth(),
                )
            }
        }
    }
}

private fun hasPermission(context: android.content.Context, p: String) =
    ContextCompat.checkSelfPermission(context, p) == PackageManager.PERMISSION_GRANTED

private fun timeFmt(ms: Long) = SimpleDateFormat("dd.MM HH:mm", Locale("ru")).format(Date(ms))

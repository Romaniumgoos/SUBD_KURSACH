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
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.ui.graphics.asImageBitmap
import androidx.lifecycle.lifecycleScope
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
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
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.content.ContextCompat
import androidx.wear.compose.foundation.lazy.ScalingLazyColumn
import androidx.wear.compose.foundation.lazy.rememberScalingLazyListState
import androidx.wear.compose.material.Chip
import androidx.wear.compose.material.ChipDefaults
import androidx.wear.compose.material.ListHeader
import androidx.wear.compose.material.MaterialTheme
import androidx.wear.compose.material.Scaffold
import androidx.wear.compose.material.Text
import androidx.wear.compose.material.TimeText
import androidx.wear.compose.material.ToggleChip
import androidx.wear.compose.material.ToggleChipDefaults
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
        // только в отладочной сборке: иначе любое приложение могло бы перенаправить телеметрию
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

private val Teal = Color(0xFF14B8A6)
private val Red = Color(0xFFEF4444)

@Composable
fun MainScreen() {
    val context = LocalContext.current
    val settings = remember { Settings(context) }
    val store = remember { MeasurementStore(context) }
    val scope = rememberCoroutineScope()

    var granted by remember { mutableStateOf(hasPermission(context, Manifest.permission.BODY_SENSORS)) }
    var monitoring by remember { mutableStateOf(settings.monitoringEnabled) }
    var livePulse by remember { mutableStateOf<Int?>(null) }
    var pending by remember { mutableIntStateOf(store.size()) }
    var status by remember { mutableStateOf(settings.lastStatus) }
    var server by remember { mutableStateOf(settings.serverUrl) }
    var patient by remember { mutableStateOf<String?>(null) }
    var showQr by remember { mutableStateOf(false) }
    var steps by remember { mutableIntStateOf(settings.lastSteps) }

    val backgroundPermission = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) {}
    val permissions = rememberLauncherForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) { res ->
        granted = res[Manifest.permission.BODY_SENSORS] == true
        if (granted && Build.VERSION.SDK_INT >= 33) backgroundPermission.launch(Manifest.permission.BODY_SENSORS_BACKGROUND)
    }
    LaunchedEffect(Unit) {
        if (!granted) permissions.launch(arrayOf(Manifest.permission.BODY_SENSORS, Manifest.permission.ACTIVITY_RECOGNITION))
    }
    // пульс в реальном времени, пока экран открыт
    DisposableEffect(granted) {
        val live = LiveHeartRate(context) { v, _ -> if (v != null) livePulse = v }
        if (granted) live.start()
        onDispose { scope.launch { live.stop() } }
    }
    // обновление счетчиков на экране
    LaunchedEffect(Unit) {
        while (true) {
            pending = withContext(Dispatchers.IO) { store.size() }
            status = settings.lastStatus
            steps = settings.lastSteps
            monitoring = settings.monitoringEnabled
            delay(3_000)
        }
    }

    if (showQr) {
        // экран QR-кода: администратор сканирует его камерой в разделе «Смарт-часы»
        val bmp = remember { Qr.bitmap(settings.qrPayload()).asImageBitmap() }
        Box(Modifier.fillMaxSize().background(Color.White).clickable { showQr = false }, contentAlignment = Alignment.Center) {
            Image(bitmap = bmp, contentDescription = "QR-код регистрации часов", modifier = Modifier.fillMaxSize(0.72f))
        }
        return
    }
    var sosArmed by remember { mutableStateOf(false) }
    val listState = rememberScalingLazyListState()
    Scaffold(timeText = { TimeText() }) {
        ScalingLazyColumn(state = listState, modifier = Modifier.fillMaxWidth()) {
            item {
                Column(horizontalAlignment = Alignment.CenterHorizontally, modifier = Modifier.fillMaxWidth()) {
                    Text("♥ ${livePulse ?: settings.lastPulse.takeIf { it > 0 } ?: "--"}",
                        fontSize = 34.sp, fontWeight = FontWeight.Bold, color = Red)
                    Text("уд/мин", fontSize = 12.sp, color = Color.LightGray)
                    if (steps >= 0) Text("Шаги: $steps", fontSize = 13.sp, color = Color.White)
                }
            }
            item {
                ToggleChip(
                    checked = monitoring,
                    onCheckedChange = { on ->
                        scope.launch {
                            runCatching {
                                if (on) PassiveMonitoring.start(context) else PassiveMonitoring.stop(context)
                            }.onFailure { settings.lastStatus = "Health Services: ${it.message}" }
                            monitoring = settings.monitoringEnabled
                        }
                    },
                    enabled = granted,
                    label = { Text("Мониторинг") },
                    secondaryLabel = { Text(if (monitoring) "в фоне" else "выключен") },
                    toggleControl = { androidx.wear.compose.material.Icon(
                        imageVector = ToggleChipDefaults.switchIcon(monitoring), contentDescription = null) },
                    modifier = Modifier.fillMaxWidth(),
                )
            }
            item { Text("В очереди: $pending", fontSize = 13.sp, textAlign = TextAlign.Center, modifier = Modifier.fillMaxWidth()) }
            item {
                Text(status + if (settings.lastSync > 0) "\n" + timeFmt(settings.lastSync) else "",
                    fontSize = 11.sp, color = Color.LightGray, textAlign = TextAlign.Center, modifier = Modifier.fillMaxWidth())
            }
            item {
                Chip(
                    onClick = { UploadWorker.enqueueNow(context); settings.lastStatus = "Отправка…"; status = settings.lastStatus },
                    label = { Text("Отправить сейчас") },
                    colors = ChipDefaults.primaryChipColors(backgroundColor = Teal),
                    modifier = Modifier.fillMaxWidth(),
                )
            }
            item {
                // «Мне плохо»: первое нажатие просит подтвердить, второе отправляет сигнал
                Chip(
                    onClick = {
                        if (!sosArmed) { sosArmed = true; return@Chip }
                        sosArmed = false
                        MeasurementStore(context).add(listOf(sosMeasurement(java.time.Instant.now())))
                        UploadWorker.enqueueNow(context)
                        settings.lastStatus = "Сигнал «Мне плохо» отправляется родным и врачу"
                        status = settings.lastStatus
                    },
                    label = { Text(if (sosArmed) "Нажмите еще раз" else "Мне плохо") },
                    secondaryLabel = { Text(if (sosArmed) "для отправки сигнала" else "сообщить родным и врачу") },
                    colors = ChipDefaults.primaryChipColors(backgroundColor = Red),
                    modifier = Modifier.fillMaxWidth(),
                )
            }
            item { ListHeader { Text("Подключение") } }
            item {
                Column(Modifier.fillMaxWidth().background(Color(0xFF202124), RoundedCornerShape(12.dp)).padding(8.dp),
                    verticalArrangement = Arrangement.spacedBy(2.dp)) {
                    Text("Сервер", fontSize = 11.sp, color = Color.LightGray)
                    BasicTextField(
                        value = server,
                        onValueChange = { server = it; settings.serverUrl = it },
                        singleLine = true,
                        textStyle = TextStyle(color = Color.White, fontSize = 13.sp),
                    )
                }
            }
            item {
                Column(Modifier.fillMaxWidth().padding(4.dp), horizontalAlignment = Alignment.CenterHorizontally) {
                    Text("ID: ${settings.deviceUid}", fontSize = 13.sp, fontFamily = FontFamily.Monospace)
                    Text("Ключ: ${settings.deviceKeyFormatted}", fontSize = 13.sp, fontFamily = FontFamily.Monospace)
                    Text("Сообщите ID и ключ главе семьи для регистрации часов",
                        fontSize = 10.sp, color = Color.LightGray, textAlign = TextAlign.Center)
                }
            }
            item {
                Chip(
                    onClick = { showQr = true },
                    label = { Text("QR для регистрации") },
                    secondaryLabel = { Text("показать главе семьи") },
                    colors = ChipDefaults.secondaryChipColors(),
                    modifier = Modifier.fillMaxWidth(),
                )
            }
            item {
                Chip(
                    onClick = {
                        scope.launch {
                            val r = withContext(Dispatchers.IO) { ApiClient(settings).ping() }
                            patient = when (r) {
                                is ApiResult.Ok -> "Владелец: " + r.body.optString("patient")
                                is ApiResult.Unauthorized -> "Часы не зарегистрированы"
                                is ApiResult.Rejected -> r.message
                                is ApiResult.Error -> r.message
                            }
                        }
                    },
                    label = { Text("Проверить связь") },
                    secondaryLabel = patient?.let { { Text(it) } },
                    colors = ChipDefaults.secondaryChipColors(),
                    modifier = Modifier.fillMaxWidth(),
                )
            }
        }
    }
}

private fun hasPermission(context: android.content.Context, p: String) =
    ContextCompat.checkSelfPermission(context, p) == PackageManager.PERMISSION_GRANTED

private fun timeFmt(ms: Long) = SimpleDateFormat("dd.MM HH:mm", Locale("ru")).format(Date(ms))

package by.bsuir.medmon.wear

import android.content.Context
import android.os.SystemClock
import androidx.health.services.client.HealthServices
import androidx.health.services.client.MeasureCallback
import androidx.health.services.client.PassiveListenerService
import androidx.health.services.client.data.Availability
import androidx.health.services.client.data.DataPointContainer
import androidx.health.services.client.data.DataType
import androidx.health.services.client.data.DeltaDataType
import androidx.health.services.client.data.PassiveListenerConfig
import android.util.Log
import kotlinx.coroutines.guava.await
import java.time.Instant
import kotlin.math.roundToInt

const val TAG = "MedMon"

/** Момент загрузки системы: точки Health Services датируются временем от загрузки. */
private fun bootInstant(): Instant = Instant.ofEpochMilli(System.currentTimeMillis() - SystemClock.elapsedRealtime())

/** Перевод точек пульса Health Services в измерения для отправки на сервер. */
fun DataPointContainer.toMeasurements(): List<Measurement> {
    val boot = bootInstant()
    return pulseToMeasurements(getData(DataType.HEART_RATE_BPM).map { it.value to it.getTimeInstant(boot) })
}

/**
 * Отбор допустимых значений пульса (тот же домен, что и CHECK в таблице iot_logs)
 * и усреднение по минутам: датчик может выдавать значение ежесекундно, а для
 * мониторинга достаточно одного измерения в минуту (в 60 раз меньше трафика
 * и записей в журнале телеметрии).
 */
fun pulseToMeasurements(points: List<Pair<Double, Instant>>): List<Measurement> =
    points.filter { it.first in 20.0..300.0 }
        .groupBy { it.second.truncatedTo(java.time.temporal.ChronoUnit.MINUTES) }
        .toSortedMap()
        .map { (minute, pts) -> Measurement(pulse = pts.map { it.first }.average().roundToInt(), spo2 = null, recordedAt = minute) }

/**
 * Суточная активность (накопительно с начала суток): шаги, энергозатраты,
 * пройденное расстояние и этажи. Из пакета берется последнее значение каждого
 * показателя; часы, не поддерживающие показатель, его просто не присылают.
 */
fun DataPointContainer.toStepsMeasurement(): Measurement? {
    val boot = bootInstant()
    val steps = getData(DataType.STEPS_DAILY).maxByOrNull { it.endDurationFromBoot }
    val kcal = getData(DataType.CALORIES_DAILY).maxByOrNull { it.endDurationFromBoot }
    val dist = getData(DataType.DISTANCE_DAILY).maxByOrNull { it.endDurationFromBoot }
    val floors = getData(DataType.FLOORS_DAILY).maxByOrNull { it.endDurationFromBoot }
    val at = listOfNotNull(steps?.getEndInstant(boot), kcal?.getEndInstant(boot), dist?.getEndInstant(boot),
        floors?.getEndInstant(boot)).maxOrNull() ?: return null
    return dailyMeasurement(steps?.value, kcal?.value, dist?.value, floors?.value, at)
}

fun stepsMeasurement(steps: Long, at: Instant): Measurement? = dailyMeasurement(steps, null, null, null, at)

/** Сигнал «Мне плохо» с часов: измерение без показателей с признаком sos. */
fun sosMeasurement(at: Instant): Measurement = Measurement(null, null, at, sos = true)

/** Отбор правдоподобных значений и перевод в единицы сервера (расстояние – км). */
fun dailyMeasurement(steps: Long?, calories: Double?, distanceMeters: Double?, floors: Double?, at: Instant): Measurement? {
    val vitals = buildMap {
        calories?.takeIf { it in 0.0..10_000.0 }?.let { put("CALORIES", Math.round(it).toDouble()) }
        distanceMeters?.takeIf { it in 0.0..100_000.0 }?.let { put("DISTANCE", Math.round(it / 10.0) / 100.0) }
        floors?.takeIf { it in 0.0..500.0 }?.let { put("FLOORS", Math.floor(it)) }
    }
    val s = steps?.takeIf { it in 0..200_000 }?.toInt()
    if (s == null && vitals.isEmpty()) return null
    return Measurement(pulse = null, spo2 = null, recordedAt = at, steps = s, vitals = vitals)
}

/**
 * Фоновый (пассивный) мониторинг: система сама периодически измеряет пульс
 * и передает точки в этот сервис, даже когда приложение закрыто.
 */
class PassiveDataService : PassiveListenerService() {
    override fun onNewDataPointsReceived(dataPoints: DataPointContainer) {
        val pulse = dataPoints.toMeasurements()
        val steps = dataPoints.toStepsMeasurement()
        val items = pulse + listOfNotNull(steps)
        if (items.isEmpty()) return
        MeasurementStore(this).add(items)
        val settings = Settings(this)
        pulse.lastOrNull()?.pulse?.let { settings.lastPulse = it }
        steps?.steps?.let { settings.lastSteps = it }
        Log.i(TAG, "получено измерений: ${items.size}")
        UploadWorker.enqueueNow(this)
        MedMonTile.requestUpdate(this)
    }
}

/** Управление подпиской на фоновые данные Health Services. */
object PassiveMonitoring {
    suspend fun start(context: Context) {
        val client = HealthServices.getClient(context).passiveMonitoringClient
        // набор показателей зависит от датчиков конкретной модели часов
        val supported = client.getCapabilitiesAsync().await().supportedDataTypesPassiveMonitoring
        val types = setOf(DataType.HEART_RATE_BPM, DataType.STEPS_DAILY, DataType.CALORIES_DAILY,
            DataType.DISTANCE_DAILY, DataType.FLOORS_DAILY).filter { it in supported }.toSet()
        require(DataType.HEART_RATE_BPM in types) { "часы не поддерживают фоновое измерение пульса" }
        val config = PassiveListenerConfig.builder().setDataTypes(types).build()
        client.setPassiveListenerServiceAsync(PassiveDataService::class.java, config).await()
        Settings(context).monitoringEnabled = true
        UploadWorker.schedulePeriodic(context)
    }

    suspend fun stop(context: Context) {
        HealthServices.getClient(context).passiveMonitoringClient.clearPassiveListenerServiceAsync().await()
        Settings(context).monitoringEnabled = false
        UploadWorker.cancelPeriodic(context)
    }
}

/**
 * Измерение пульса в реальном времени, пока экран приложения открыт.
 * Значения сохраняются в буфер не чаще одного раза в минуту.
 */
class LiveHeartRate(private val context: Context, private val onValue: (Int?, Boolean) -> Unit) {
    private val client = HealthServices.getClient(context).measureClient
    private var lastStored = 0L

    private val callback = object : MeasureCallback {
        override fun onAvailabilityChanged(dataType: DeltaDataType<*, *>, availability: Availability) {
            onValue(null, availability.toString().contains("AVAILABLE", ignoreCase = true))
        }

        override fun onDataReceived(data: DataPointContainer) {
            val items = data.toMeasurements()
            val last = items.lastOrNull() ?: return
            onValue(last.pulse, true)
            val now = System.currentTimeMillis()
            if (now - lastStored >= 60_000) {
                lastStored = now
                MeasurementStore(context).add(listOf(last))
                Settings(context).lastPulse = last.pulse ?: 0
                UploadWorker.enqueueNow(context)
                MedMonTile.requestUpdate(context)
            }
        }
    }

    fun start() = client.registerMeasureCallback(DataType.HEART_RATE_BPM, callback)

    suspend fun stop() {
        runCatching { client.unregisterMeasureCallbackAsync(DataType.HEART_RATE_BPM, callback).await() }
    }
}

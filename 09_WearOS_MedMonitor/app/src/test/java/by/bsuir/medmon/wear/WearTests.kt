package by.bsuir.medmon.wear

import android.content.Context
import androidx.test.core.app.ApplicationProvider
import androidx.work.ListenableWorker
import androidx.work.testing.TestListenableWorkerBuilder
import com.google.zxing.BinaryBitmap
import com.google.zxing.RGBLuminanceSource
import com.google.zxing.common.HybridBinarizer
import com.google.zxing.qrcode.QRCodeReader
import kotlinx.coroutines.runBlocking
import okhttp3.mockwebserver.MockResponse
import okhttp3.mockwebserver.MockWebServer
import org.json.JSONObject
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import java.io.File
import java.time.Instant

/**
 * Автотесты приложения часов на JVM (Robolectric): работают без устройства
 * и эмулятора. Сервер АИС заменяется MockWebServer, который проверяет
 * протокол обмена (заголовки устройства, формат JSON) и имитирует ответы.
 */
@RunWith(RobolectricTestRunner::class)
class WearTests {
    private lateinit var ctx: Context
    private lateinit var server: MockWebServer
    private lateinit var settings: Settings
    private lateinit var store: MeasurementStore
    private val t0 = Instant.parse("2026-11-01T10:00:00Z")

    @Before
    fun setUp() {
        ctx = ApplicationProvider.getApplicationContext()
        File(ctx.filesDir, "pending.jsonl").delete()
        ctx.getSharedPreferences("medmon", Context.MODE_PRIVATE).edit().clear().commit()
        server = MockWebServer().apply { start() }
        settings = Settings(ctx).apply { serverUrl = server.url("/").toString() }
        store = MeasurementStore(ctx)
    }

    @After
    fun tearDown() { runCatching { server.shutdown() } }

    private fun pulses(n: Int) = (0 until n).map { Measurement(60 + it % 40, null, t0.plusSeconds(60L * it)) }

    // ------------------------------------------------------------ буфер измерений
    @Test
    fun storeKeepsOrderAndRemovesSentPrefix() {
        store.add(pulses(5))
        assertEquals(5, store.size())
        assertEquals(60, store.peek(2)[0].pulse)
        store.removeFirst(2)
        assertEquals(3, store.size())
        assertEquals(62, store.peek(1)[0].pulse)
    }

    @Test
    fun storeIsLimitedToSevenDays() {
        store.add(pulses(MeasurementStore.MAX_ITEMS + 25))
        assertEquals(MeasurementStore.MAX_ITEMS, store.size())
        assertEquals(t0.plusSeconds(60L * 25), store.peek(1)[0].recordedAt) // отброшены самые старые
    }

    @Test
    fun measurementJsonMatchesServerContract() {
        val j = Measurement(null, null, t0, steps = 4321).toJson()
        assertTrue(j.isNull("pulse"))
        assertEquals(4321, j.getInt("steps"))
        assertEquals("2026-11-01T10:00:00Z", j.getString("recordedAt"))   // RFC 3339, как ожидает сервер Go
        assertEquals(4321, Measurement.fromJson(j).steps)
        // строки буфера прежней версии (без поля steps) читаются
        assertNull(Measurement.fromJson(JSONObject("""{"pulse":70,"spo2":null,"recordedAt":"2026-11-01T10:00:00Z"}""")).steps)
    }

    @Test
    fun invalidSensorValuesAreFiltered() {
        val m = pulseToMeasurements(listOf(0.0 to t0, 72.4 to t0, 512.0 to t0))
        assertEquals(listOf(72), m.map { it.pulse })
        assertNull(stepsMeasurement(-1, t0))
        assertEquals(1500, stepsMeasurement(1500, t0)!!.steps)
    }

    @Test
    fun pulseIsAveragedPerMinute() {
        // датчик выдает значения ежесекундно: 120 точек за 2 минуты → 2 измерения
        val pts = (0 until 120).map { (if (it < 60) 70.0 else 90.0) + (it % 2) to t0.plusSeconds(it.toLong()) }
        val m = pulseToMeasurements(pts)
        assertEquals(2, m.size)
        assertEquals(listOf(71, 91), m.map { it.pulse })      // 70,5 и 90,5 округляются вверх
        assertEquals(t0, m[0].recordedAt)
        assertEquals(t0.plusSeconds(60), m[1].recordedAt)
    }

    // ------------------------------------------------------------ настройки
    @Test
    fun deviceCredentialsAreStableAndWellFormed() {
        val uid = settings.deviceUid
        val key = settings.deviceKey
        assertTrue(uid.matches(Regex("WEAR-\\d{6}")))
        assertTrue(key.matches(Regex("[a-z2-9]{12}")))
        assertEquals(uid, Settings(ctx).deviceUid)               // генерируются один раз
        assertEquals(key.chunked(4).joinToString("-"), settings.deviceKeyFormatted)
        settings.serverUrl = " http://10.0.2.2:8080/ "
        assertEquals("http://10.0.2.2:8080", settings.serverUrl)
    }

    @Test
    fun qrCodeEncodesDeviceCredentials() {
        val payload = settings.qrPayload("Galaxy Watch6")
        val m = Qr.matrix(payload, 200)
        val px = IntArray(m.width * m.height) { i -> if (m[i % m.width, i / m.width]) 0xFF000000.toInt() else -1 }
        val decoded = QRCodeReader().decode(BinaryBitmap(HybridBinarizer(RGBLuminanceSource(m.width, m.height, px)))).text
        val j = JSONObject(decoded)
        assertEquals(settings.deviceUid, j.getString("uid"))
        assertEquals(settings.deviceKey, j.getString("key"))
        assertEquals("Galaxy Watch6", j.getString("model"))
    }

    @Test
    fun summaryForTileAndComplication() {
        assertEquals("--", Summary.pulse(settings))
        settings.lastPulse = 88
        settings.lastSteps = 12500
        assertEquals("88", Summary.pulse(settings))
        assertTrue(Summary.steps(settings).replace(' ', ' ').startsWith("12"))
    }

    // ------------------------------------------------------------ обмен с сервером
    @Test
    fun apiSendsDeviceHeadersAndJson() {
        server.enqueue(MockResponse().setResponseCode(202).setBody("""{"accepted":2,"alerts":1}"""))
        val r = ApiClient(settings).sendTelemetry(pulses(2))
        assertTrue(r is ApiResult.Ok)
        val req = server.takeRequest()
        assertEquals("POST", req.method)
        assertEquals("/api/telemetry", req.path)
        assertEquals(settings.deviceUid, req.getHeader("X-Device-Id"))
        assertEquals(settings.deviceKey, req.getHeader("X-Device-Key"))
        val body = JSONObject(req.body.readUtf8())
        assertEquals(2, body.getJSONArray("measurements").length())
        assertEquals(60, body.getJSONArray("measurements").getJSONObject(0).getInt("pulse"))
    }

    @Test
    fun apiMapsErrorsToResults() {
        server.enqueue(MockResponse().setResponseCode(401).setBody("""{"error":"устройство не зарегистрировано"}"""))
        server.enqueue(MockResponse().setResponseCode(400).setBody("""{"error":"время вне диапазона"}"""))
        server.enqueue(MockResponse().setResponseCode(503))
        val api = ApiClient(settings)
        assertTrue(api.ping() is ApiResult.Unauthorized)
        assertTrue(api.sendTelemetry(pulses(1)) is ApiResult.Rejected)
        assertTrue(api.sendTelemetry(pulses(1)) is ApiResult.Error)
        server.shutdown()                                            // сервер недоступен
        assertTrue(api.sendTelemetry(pulses(1)) is ApiResult.Error)
    }

    // ------------------------------------------------------------ фоновая отправка
    private fun runWorker(): ListenableWorker.Result = runBlocking {
        TestListenableWorkerBuilder<UploadWorker>(ctx).build().doWork()
    }

    @Test
    fun workerDrainsQueueInBatchesOf500() {
        store.add(pulses(1200))
        repeat(3) { server.enqueue(MockResponse().setResponseCode(202).setBody("""{"accepted":500,"alerts":0}""")) }
        assertEquals(ListenableWorker.Result.success(), runWorker())
        assertEquals(0, store.size())
        assertEquals(3, server.requestCount)
        assertTrue(settings.lastSync > 0)
    }

    @Test
    fun workerRetriesWithoutLosingDataWhenServerIsDown() {
        store.add(pulses(10))
        server.enqueue(MockResponse().setResponseCode(502))
        assertEquals(ListenableWorker.Result.retry(), runWorker())
        assertEquals(10, store.size())
    }

    @Test
    fun workerStopsWhenDeviceIsNotRegistered() {
        store.add(pulses(3))
        server.enqueue(MockResponse().setResponseCode(401).setBody("{}"))
        assertEquals(ListenableWorker.Result.failure(), runWorker())
        assertEquals(3, store.size())                                // данные сохраняются до регистрации
        assertTrue(settings.lastStatus.contains("не зарегистрированы"))
    }

    @Test
    fun workerDropsRejectedBatchAndContinues() {
        store.add(pulses(600))
        server.enqueue(MockResponse().setResponseCode(400).setBody("""{"error":"bad"}"""))
        server.enqueue(MockResponse().setResponseCode(202).setBody("""{"accepted":100,"alerts":0}"""))
        assertEquals(ListenableWorker.Result.success(), runWorker())
        assertEquals(0, store.size())
    }

    // ------------------------------------------------------------ суточная активность
    @Test
    fun dailyActivityMappedToServerCodes() {
        val m = dailyMeasurement(steps = 8450, calories = 2034.6, distanceMeters = 6123.0, floors = 7.8, at = t0)!!
        assertEquals(8450, m.steps)
        assertEquals(2035.0, m.vitals["CALORIES"]!!, 0.0)
        assertEquals(6.12, m.vitals["DISTANCE"]!!, 1e-9)   // метры → километры
        assertEquals(7.0, m.vitals["FLOORS"]!!, 0.0)
        // неправдоподобные значения датчика отбрасываются, пустое измерение не создается
        assertNull(dailyMeasurement(steps = -5, calories = 50_000.0, distanceMeters = null, floors = null, at = t0))
        val partial = dailyMeasurement(steps = null, calories = 900.0, distanceMeters = null, floors = null, at = t0)!!
        assertNull(partial.steps)
        assertEquals(setOf("CALORIES"), partial.vitals.keys)
    }

    @Test
    fun vitalsSurviveBufferAndReachServer() {
        store.add(listOf(dailyMeasurement(1200, 1500.0, 900.0, 2.0, t0)!!))
        val back = store.peek(1)[0]
        assertEquals(mapOf("CALORIES" to 1500.0, "DISTANCE" to 0.9, "FLOORS" to 2.0), back.vitals)
        server.enqueue(MockResponse().setResponseCode(202).setBody("""{"accepted":1,"duplicates":0,"vitals":3,"alerts":0}"""))
        ApiClient(settings).sendTelemetry(listOf(back))
        val body = JSONObject(server.takeRequest().body.readUtf8())
        val sent = body.getJSONArray("measurements").getJSONObject(0)
        assertEquals(1500.0, sent.getJSONObject("vitals").getDouble("CALORIES"), 0.0)
        assertEquals(1200, sent.getInt("steps"))
    }

    @Test
    fun sosMeasurementSerializesAndSurvivesQueue() {
        val m = sosMeasurement(t0)
        val j = m.toJson()
        assertEquals(true, j.getBoolean("sos"))
        assertTrue(j.isNull("pulse"))
        val back = Measurement.fromJson(j)
        assertTrue(back.sos)
        assertEquals(false, Measurement(70, 97, t0).toJson().has("sos"))
    }

    @Test
    fun companionSyncsIntakesAndMarksTaken() {
        server.enqueue(
            MockResponse().setResponseCode(200).setBody(
                """{"patient":"Николай Рогаль","intakes":[{"id":12,"drugName":"Эналаприл","dosage":"5 мг","instructions":"после еды","scheduledAt":"2026-11-01T09:00:00Z","status":"PLANNED"}],"alerts":[{"id":5,"level":"HIGH","message":"Высокий пульс","createdAt":"2026-11-01T08:50:00Z"}]}"""
            )
        )
        server.enqueue(MockResponse().setResponseCode(200).setBody("""{"ok":true,"status":"TAKEN"}"""))
        server.enqueue(MockResponse().setResponseCode(200).setBody("""{"ok":true}"""))

        val api = ApiClient(settings)
        val res = api.companion() as ApiResult.Ok
        val data = api.parseCompanion(res.body)
        assertEquals("Николай Рогаль", data.patient)
        assertEquals(1, data.intakes.size)
        assertEquals("Эналаприл", data.intakes[0].drugName)
        assertEquals(1, data.alerts.size)

        assertTrue(api.markIntake(12, "TAKEN") is ApiResult.Ok)
        assertTrue(api.confirmAlert(5) is ApiResult.Ok)
        assertEquals("/api/telemetry/companion", server.takeRequest().path)
        val markReq = server.takeRequest()
        assertEquals("/api/telemetry/intakes/12", markReq.path)
        assertEquals("TAKEN", JSONObject(markReq.body.readUtf8()).getString("status"))
        assertEquals("/api/telemetry/alerts/5/confirm", server.takeRequest().path)
    }

    @Test
    fun languagePreferencePersists() {
        settings.language = "en"
        assertEquals("en", Settings(ctx).language)
        settings.language = "ru"
        assertEquals("ru", Settings(ctx).language)
    }
}

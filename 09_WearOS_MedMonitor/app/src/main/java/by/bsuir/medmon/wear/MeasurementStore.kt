package by.bsuir.medmon.wear

import android.content.Context
import org.json.JSONObject
import java.io.File
import java.time.Instant

/**
 * Одно измерение жизненных показателей. Пульс, SpO2 и шаги идут в поток
 * телеметрии сервера; прочие показатели передаются в [vitals] по кодам
 * справочника сервера (vital_types): CALORIES, DISTANCE, FLOORS, HRV, SKIN_TEMP…
 */
data class Measurement(
    val pulse: Int?, val spo2: Int?, val recordedAt: Instant, val steps: Int? = null,
    val vitals: Map<String, Double> = emptyMap(),
    /** Кнопка «Мне плохо»: сервер сразу создает критическое оповещение главе семьи и врачу. */
    val sos: Boolean = false,
) {
    fun toJson(): JSONObject = JSONObject().apply {
        put("pulse", pulse ?: JSONObject.NULL)
        put("spo2", spo2 ?: JSONObject.NULL)
        put("steps", steps ?: JSONObject.NULL)
        put("recordedAt", recordedAt.toString())
        if (vitals.isNotEmpty()) put("vitals", JSONObject(vitals))
        if (sos) put("sos", true)
    }

    companion object {
        fun fromJson(o: JSONObject) = Measurement(
            pulse = if (o.isNull("pulse")) null else o.getInt("pulse"),
            spo2 = if (o.isNull("spo2")) null else o.getInt("spo2"),
            recordedAt = Instant.parse(o.getString("recordedAt")),
            steps = if (!o.has("steps") || o.isNull("steps")) null else o.getInt("steps"),
            vitals = o.optJSONObject("vitals")?.let { v -> v.keys().asSequence().associateWith { v.getDouble(it) } } ?: emptyMap(),
            sos = o.optBoolean("sos", false),
        )
    }
}

/**
 * Буфер неотправленных измерений в файле (одна строка JSON на измерение).
 * Позволяет не терять данные при отсутствии сети: часы накапливают показания
 * и передают их пакетами, когда связь с сервером восстанавливается.
 */
class MeasurementStore(context: Context) {
    private val file = File(context.filesDir, "pending.jsonl")

    @Synchronized
    fun add(items: List<Measurement>) {
        if (items.isEmpty()) return
        file.appendText(items.joinToString("") { it.toJson().toString() + "\n" })
        trim()
    }

    @Synchronized
    fun peek(limit: Int): List<Measurement> =
        readLines().take(limit).map { Measurement.fromJson(JSONObject(it)) }

    @Synchronized
    fun removeFirst(count: Int) {
        file.writeText(readLines().drop(count).joinToString("") { it + "\n" })
    }

    @Synchronized
    fun size(): Int = readLines().size

    private fun readLines(): List<String> =
        if (file.exists()) file.readLines().filter { it.isNotBlank() } else emptyList()

    /** Хранится не более 7 суток показаний (при частоте раз в минуту). */
    private fun trim() {
        val lines = readLines()
        if (lines.size > MAX_ITEMS) file.writeText(lines.takeLast(MAX_ITEMS).joinToString("") { it + "\n" })
    }

    companion object {
        const val MAX_ITEMS = 10_080
    }
}

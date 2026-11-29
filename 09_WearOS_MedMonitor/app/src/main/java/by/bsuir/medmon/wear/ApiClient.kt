package by.bsuir.medmon.wear

import org.json.JSONArray
import org.json.JSONObject
import java.net.HttpURLConnection
import java.net.URL

/** Результат обращения к серверу. */
sealed class ApiResult {
    data class Ok(val body: JSONObject) : ApiResult()
    data class Unauthorized(val message: String) : ApiResult()
    /** Сервер отклонил данные (нарушены ограничения БД) – повтор бесполезен. */
    data class Rejected(val message: String) : ApiResult()
    data class Error(val message: String) : ApiResult()
}

data class WatchIntake(
    val id: Long,
    val drugName: String,
    val dosage: String,
    val instructions: String,
    val scheduledAt: String,
    val status: String,
)

data class WatchAlert(
    val id: Long,
    val level: String,
    val message: String,
    val createdAt: String,
)

data class CompanionData(
    val patient: String,
    val intakes: List<WatchIntake>,
    val alerts: List<WatchAlert>,
)

/**
 * Клиент REST API АИС. Устройство аутентифицируется заголовками
 * X-Device-Id и X-Device-Key; ключ на сервере хранится в виде хэша BCrypt.
 */
class ApiClient(private val settings: Settings) {

    /** Проверка регистрации часов: возвращает имя пациента. */
    fun ping(): ApiResult = request("GET", "/api/telemetry/ping", null)

    /** Сводка для часов: имя владельца, приемы лекарств на сегодня и открытые оповещения. */
    fun companion(): ApiResult = request("GET", "/api/telemetry/companion", null)

    /** Отметка приема лекарства со смарт-часов (TAKEN / SKIPPED). */
    fun markIntake(id: Long, status: String = "TAKEN"): ApiResult =
        request("POST", "/api/telemetry/intakes/$id", JSONObject().put("status", status).toString())

    /** Подтверждение прочтения оповещения на часах. */
    fun confirmAlert(id: Long): ApiResult = request("POST", "/api/telemetry/alerts/$id/confirm", "{}")

    /** Разбор ответа GET /api/telemetry/companion. */
    fun parseCompanion(body: JSONObject): CompanionData {
        val intakesArr = body.optJSONArray("intakes") ?: JSONArray()
        val intakes = buildList {
            for (i in 0 until intakesArr.length()) {
                val o = intakesArr.getJSONObject(i)
                add(
                    WatchIntake(
                        id = o.optLong("id"),
                        drugName = o.optString("drugName"),
                        dosage = o.optString("dosage"),
                        instructions = o.optString("instructions"),
                        scheduledAt = o.optString("scheduledAt"),
                        status = o.optString("status"),
                    )
                )
            }
        }
        val alertsArr = body.optJSONArray("alerts") ?: JSONArray()
        val alerts = buildList {
            for (i in 0 until alertsArr.length()) {
                val o = alertsArr.getJSONObject(i)
                add(
                    WatchAlert(
                        id = o.optLong("id"),
                        level = o.optString("level"),
                        message = o.optString("message"),
                        createdAt = o.optString("createdAt"),
                    )
                )
            }
        }
        return CompanionData(body.optString("patient"), intakes, alerts)
    }

    /** Передача пакета измерений (POST /api/telemetry). */
    fun sendTelemetry(items: List<Measurement>): ApiResult {
        val body = JSONObject().put("measurements", JSONArray(items.map { it.toJson() }))
        return request("POST", "/api/telemetry", body.toString())
    }

    private fun request(method: String, path: String, body: String?): ApiResult {
        val conn = URL(settings.serverUrl + path).openConnection() as HttpURLConnection
        return try {
            conn.requestMethod = method
            conn.connectTimeout = 10_000
            conn.readTimeout = 15_000
            conn.setRequestProperty("X-Device-Id", settings.deviceUid)
            conn.setRequestProperty("X-Device-Key", settings.deviceKey)
            if (body != null) {
                conn.doOutput = true
                conn.setRequestProperty("Content-Type", "application/json; charset=utf-8")
                conn.outputStream.use { it.write(body.toByteArray(Charsets.UTF_8)) }
            }
            val code = conn.responseCode
            val stream = if (code in 200..299) conn.inputStream else conn.errorStream
            val text = stream?.bufferedReader(Charsets.UTF_8)?.use { it.readText() }.orEmpty()
            val json = runCatching { JSONObject(text) }.getOrDefault(JSONObject())
            when {
                code in 200..299 -> ApiResult.Ok(json)
                code == 401 -> ApiResult.Unauthorized(json.optString("error", "устройство не зарегистрировано"))
                code == 400 || code == 413 -> ApiResult.Rejected(json.optString("error", "HTTP $code"))
                else -> ApiResult.Error("HTTP $code: " + json.optString("error"))
            }
        } catch (e: Exception) {
            ApiResult.Error("нет связи с сервером (${e.javaClass.simpleName})")
        } finally {
            conn.disconnect()
        }
    }
}

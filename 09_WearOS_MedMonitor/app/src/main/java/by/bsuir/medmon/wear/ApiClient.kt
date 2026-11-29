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

/**
 * Клиент REST API АИС. Устройство аутентифицируется заголовками
 * X-Device-Id и X-Device-Key; ключ на сервере хранится в виде хэша BCrypt.
 */
class ApiClient(private val settings: Settings) {

    /** Проверка регистрации часов: возвращает имя пациента. */
    fun ping(): ApiResult = request("GET", "/api/telemetry/ping", null)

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

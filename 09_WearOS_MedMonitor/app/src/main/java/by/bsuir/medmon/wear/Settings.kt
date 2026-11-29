package by.bsuir.medmon.wear

import android.content.Context
import java.security.SecureRandom

/**
 * Настройки подключения часов к серверу АИС.
 * Идентификатор и секретный ключ устройства генерируются на часах один раз;
 * администратор вводит их в веб-интерфейсе при регистрации часов за пациентом.
 */
class Settings(context: Context) {
    private val prefs = context.getSharedPreferences("medmon", Context.MODE_PRIVATE)

    var serverUrl: String
        get() = prefs.getString("server_url", DEFAULT_SERVER)!!
        set(v) = prefs.edit().putString("server_url", v.trim().trimEnd('/')).apply()

    val deviceUid: String
        get() = prefs.getString("device_uid", null) ?: ("WEAR-" + randomString(6, DIGITS)).also {
            prefs.edit().putString("device_uid", it).apply()
        }

    val deviceKey: String
        get() = prefs.getString("device_key", null) ?: randomString(12, ALPHABET).also {
            prefs.edit().putString("device_key", it).apply()
        }

    /** Ключ для отображения на экране: группы по 4 символа. */
    val deviceKeyFormatted: String get() = deviceKey.chunked(4).joinToString("-")

    var monitoringEnabled: Boolean
        get() = prefs.getBoolean("monitoring", false)
        set(v) = prefs.edit().putBoolean("monitoring", v).apply()

    var lastSync: Long
        get() = prefs.getLong("last_sync", 0)
        set(v) = prefs.edit().putLong("last_sync", v).apply()

    var lastStatus: String
        get() = prefs.getString("last_status", "Данные еще не отправлялись")!!
        set(v) = prefs.edit().putString("last_status", v).apply()

    var lastPulse: Int
        get() = prefs.getInt("last_pulse", 0)
        set(v) = prefs.edit().putInt("last_pulse", v).apply()

    var lastSteps: Int
        get() = prefs.getInt("last_steps", -1)
        set(v) = prefs.edit().putInt("last_steps", v).apply()

    var language: String
        get() = prefs.getString("lang", null)
            ?: if (java.util.Locale.getDefault().language.startsWith("en")) "en" else "ru"
        set(v) = prefs.edit().putString("lang", if (v == "en") "en" else "ru").apply()

    /** Содержимое QR-кода для регистрации часов администратором. */
    fun qrPayload(model: String = android.os.Build.MODEL ?: ""): String =
        org.json.JSONObject().put("uid", deviceUid).put("key", deviceKey).put("model", model).toString()

    companion object {
        /** Адрес компьютера-хоста из эмулятора Android; на реальных часах – IP сервера в сети. */
        const val DEFAULT_SERVER = "http://10.0.2.2:8080"
        private const val DIGITS = "0123456789"
        private const val ALPHABET = "abcdefghijkmnpqrstuvwxyz23456789"
        private val random = SecureRandom()

        private fun randomString(len: Int, chars: String) =
            (1..len).map { chars[random.nextInt(chars.length)] }.joinToString("")
    }
}

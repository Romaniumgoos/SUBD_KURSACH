package by.bsuir.medmon.wear

import android.content.Context
import android.util.Log
import androidx.work.BackoffPolicy
import androidx.work.CoroutineWorker
import androidx.work.ExistingPeriodicWorkPolicy
import androidx.work.ExistingWorkPolicy
import androidx.work.OneTimeWorkRequestBuilder
import androidx.work.PeriodicWorkRequestBuilder
import androidx.work.WorkManager
import androidx.work.WorkerParameters
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.util.concurrent.TimeUnit

/**
 * Фоновая отправка накопленных измерений на сервер пакетами до 500 штук.
 * WorkManager повторяет попытку при отсутствии сети с экспоненциальной задержкой.
 */
class UploadWorker(context: Context, params: WorkerParameters) : CoroutineWorker(context, params) {

    override suspend fun doWork(): Result = withContext(Dispatchers.IO) {
        val settings = Settings(applicationContext)
        val store = MeasurementStore(applicationContext)
        val api = ApiClient(settings)
        Log.i(TAG, "UPLOAD start pending=${store.size()} server=${settings.serverUrl}")
        while (true) {
            val batch = store.peek(BATCH)
            if (batch.isEmpty()) return@withContext Result.success()
            when (val r = api.sendTelemetry(batch)) {
                is ApiResult.Ok -> {
                    store.removeFirst(batch.size)
                    settings.lastSync = System.currentTimeMillis()
                    val alerts = r.body.optInt("alerts")
                    settings.lastStatus = "Отправлено: ${batch.size}" +
                        if (alerts > 0) ", оповещений: $alerts" else ""
                    Log.i(TAG, "UPLOAD OK sent=${batch.size} accepted=${r.body.optInt("accepted")} alerts=$alerts")
                }
                is ApiResult.Unauthorized -> {
                    settings.lastStatus = "Часы не зарегистрированы на сервере"
                    Log.w(TAG, "UPLOAD UNAUTHORIZED device=${settings.deviceUid}")
                    return@withContext Result.failure()
                }
                is ApiResult.Rejected -> {
                    // пакет с недопустимыми значениями удаляется, иначе очередь зациклится
                    store.removeFirst(batch.size)
                    settings.lastStatus = "Пакет отклонен сервером: ${r.message}"
                    Log.w(TAG, "UPLOAD REJECTED ${r.message}")
                }
                is ApiResult.Error -> {
                    settings.lastStatus = r.message
                    Log.w(TAG, "UPLOAD RETRY ${r.message}")
                    return@withContext Result.retry()
                }
            }
        }
        @Suppress("UNREACHABLE_CODE")
        Result.success()
    }

    companion object {
        private const val BATCH = 500
        private const val ONE_TIME = "medmon-upload-now"
        private const val PERIODIC = "medmon-upload-periodic"
        // Ограничение «есть сеть» не задается: часы часто выходят в сеть через
        // телефон (Bluetooth-прокси), и система может не считать такое соединение
        // доступным. При отсутствии связи запрос завершится ошибкой, и WorkManager
        // повторит попытку с нарастающей задержкой; данные остаются в буфере.

        /** Немедленная отправка (после новых измерений или по кнопке). */
        fun enqueueNow(context: Context) {
            val req = OneTimeWorkRequestBuilder<UploadWorker>()
                .setBackoffCriteria(BackoffPolicy.EXPONENTIAL, 30, TimeUnit.SECONDS).build()
            // REPLACE: новая попытка сразу, без ожидания паузы предыдущего повтора;
            // повторно отправленные измерения сервер отбрасывает как дубликаты
            WorkManager.getInstance(context).enqueueUniqueWork(ONE_TIME, ExistingWorkPolicy.REPLACE, req)
        }

        /** Периодическая отправка раз в 15 минут (минимальный интервал WorkManager). */
        fun schedulePeriodic(context: Context) {
            val req = PeriodicWorkRequestBuilder<UploadWorker>(15, TimeUnit.MINUTES)
                .setBackoffCriteria(BackoffPolicy.EXPONENTIAL, 30, TimeUnit.SECONDS).build()
            WorkManager.getInstance(context)
                .enqueueUniquePeriodicWork(PERIODIC, ExistingPeriodicWorkPolicy.KEEP, req)
        }

        fun cancelPeriodic(context: Context) = WorkManager.getInstance(context).cancelUniqueWork(PERIODIC)
    }
}

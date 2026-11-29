package by.bsuir.medmon.wear

import android.app.PendingIntent
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.graphics.Bitmap
import android.graphics.Color
import androidx.concurrent.futures.CallbackToFutureAdapter
import androidx.wear.protolayout.ActionBuilders
import androidx.wear.protolayout.ColorBuilders.argb
import androidx.wear.protolayout.DimensionBuilders.dp
import androidx.wear.protolayout.DimensionBuilders.sp
import androidx.wear.protolayout.LayoutElementBuilders
import androidx.wear.protolayout.ModifiersBuilders
import androidx.wear.protolayout.ResourceBuilders
import androidx.wear.protolayout.TimelineBuilders
import androidx.wear.tiles.RequestBuilders
import androidx.wear.tiles.TileBuilders
import androidx.wear.tiles.TileService
import androidx.wear.watchface.complications.data.ComplicationData
import androidx.wear.watchface.complications.data.ComplicationType
import androidx.wear.watchface.complications.data.PlainComplicationText
import androidx.wear.watchface.complications.data.ShortTextComplicationData
import androidx.wear.watchface.complications.datasource.ComplicationDataSourceUpdateRequester
import androidx.wear.watchface.complications.datasource.ComplicationRequest
import androidx.wear.watchface.complications.datasource.SuspendingComplicationDataSourceService
import com.google.common.util.concurrent.ListenableFuture
import com.google.zxing.BarcodeFormat
import com.google.zxing.EncodeHintType
import com.google.zxing.common.BitMatrix
import com.google.zxing.qrcode.QRCodeWriter
import com.google.zxing.qrcode.decoder.ErrorCorrectionLevel
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

/** Текстовое состояние для плитки и усложнения (вынесено для модульных тестов). */
object Summary {
    fun pulse(s: Settings): String = s.lastPulse.takeIf { it > 0 }?.toString() ?: "--"
    fun steps(s: Settings): String = s.lastSteps.takeIf { it >= 0 }?.let { "%,d".format(Locale("ru"), it) } ?: "—"
    fun sync(s: Settings): String {
        val en = s.language == "en"
        return if (s.lastSync > 0) (if (en) "sync " else "синхр. ") + SimpleDateFormat("HH:mm", Locale.US).format(Date(s.lastSync))
        else if (en) "not synced" else "нет синхронизации"
    }
}

/**
 * Плитка (Tile) Wear OS: последний пульс, шаги за день, очередь неотправленных
 * измерений и время синхронизации; касание открывает приложение.
 */
class MedMonTile : TileService() {

    override fun onTileRequest(requestParams: RequestBuilders.TileRequest): ListenableFuture<TileBuilders.Tile> =
        CallbackToFutureAdapter.getFuture { done ->
            val s = Settings(this)
            val en = s.language == "en"
            val pending = MeasurementStore(this).size()
            fun text(t: String, size: Float, color: Int) = LayoutElementBuilders.Text.Builder()
                .setText(t)
                .setFontStyle(LayoutElementBuilders.FontStyle.Builder().setSize(sp(size)).setColor(argb(color)).build())
                .build()
            val open = ModifiersBuilders.Clickable.Builder().setId("open").setOnClick(
                ActionBuilders.LaunchAction.Builder().setAndroidActivity(
                    ActionBuilders.AndroidActivity.Builder()
                        .setPackageName(packageName).setClassName(MainActivity::class.java.name).build()
                ).build()
            ).build()
            val column = LayoutElementBuilders.Column.Builder()
                .setModifiers(ModifiersBuilders.Modifiers.Builder().setClickable(open).build())
                .addContent(text("MedMonitor", 13f, 0xFF14B8A6.toInt()))
                .addContent(text("♥ ${Summary.pulse(s)}", 36f, 0xFFF87171.toInt()))
                .addContent(text(if (en) "bpm" else "уд/мин", 12f, 0xFF9EB3BC.toInt()))
                .addContent(LayoutElementBuilders.Spacer.Builder().setHeight(dp(6f)).build())
                .addContent(text((if (en) "Steps: " else "Шаги: ") + Summary.steps(s), 14f, 0xFFF1F6F8.toInt()))
                .addContent(text(if (pending > 0) (if (en) "queued: $pending" else "в очереди: $pending") else Summary.sync(s), 12f, 0xFF9EB3BC.toInt()))
                .build()
            done.set(
                TileBuilders.Tile.Builder()
                    .setResourcesVersion(RES_VERSION)
                    .setFreshnessIntervalMillis(15 * 60_000L)
                    .setTileTimeline(TimelineBuilders.Timeline.fromLayoutElement(column))
                    .build()
            )
            "tile"
        }

    override fun onTileResourcesRequest(requestParams: RequestBuilders.ResourcesRequest): ListenableFuture<ResourceBuilders.Resources> =
        CallbackToFutureAdapter.getFuture { it.set(ResourceBuilders.Resources.Builder().setVersion(RES_VERSION).build()); "res" }

    companion object {
        private const val RES_VERSION = "1"

        /** Обновить плитку и усложнение циферблата после новых данных. */
        fun requestUpdate(context: Context) {
            runCatching { getUpdater(context).requestUpdate(MedMonTile::class.java) }
            runCatching {
                ComplicationDataSourceUpdateRequester.create(
                    context, ComponentName(context, PulseComplicationService::class.java)
                ).requestUpdateAll()
            }
        }
    }
}

/** Усложнение (complication) циферблата: последний измеренный пульс. */
class PulseComplicationService : SuspendingComplicationDataSourceService() {

    override fun getPreviewData(type: ComplicationType): ComplicationData? =
        if (type == ComplicationType.SHORT_TEXT) build("72") else null

    override suspend fun onComplicationRequest(request: ComplicationRequest): ComplicationData? =
        if (request.complicationType == ComplicationType.SHORT_TEXT) build(Summary.pulse(Settings(this))) else null

    private fun build(value: String): ComplicationData {
        val tap = PendingIntent.getActivity(
            this, 0, Intent(this, MainActivity::class.java), PendingIntent.FLAG_IMMUTABLE
        )
        return ShortTextComplicationData.Builder(
            PlainComplicationText.Builder(value).build(),
            PlainComplicationText.Builder("Пульс $value уд/мин").build()
        ).setTitle(PlainComplicationText.Builder("♥").build()).setTapAction(tap).build()
    }
}

/** QR-код с идентификатором и ключом часов для регистрации в веб-интерфейсе. */
object Qr {
    fun matrix(text: String, size: Int = 220): BitMatrix = QRCodeWriter().encode(
        text, BarcodeFormat.QR_CODE, size, size,
        mapOf(EncodeHintType.MARGIN to 1, EncodeHintType.ERROR_CORRECTION to ErrorCorrectionLevel.M, EncodeHintType.CHARACTER_SET to "UTF-8")
    )

    fun bitmap(text: String, size: Int = 220): Bitmap {
        val m = matrix(text, size)
        val px = IntArray(m.width * m.height) { i -> if (m[i % m.width, i / m.width]) Color.BLACK else Color.WHITE }
        return Bitmap.createBitmap(px, m.width, m.height, Bitmap.Config.ARGB_8888)
    }
}

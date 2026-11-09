package th.ntdpz.ytdw.prototype.storage

import android.content.ContentValues
import android.content.Context
import android.net.Uri
import android.os.Environment
import android.provider.MediaStore
import java.io.File

/** Commit only a complete app-owned file; rollback only the URI created by this call. */
class DownloadsWriter(private val context: Context) {
    fun save(source: File, displayName: String, mimeType: String, cancelled: () -> Boolean = { false }): Uri {
        val ownedRoots = listOf(context.filesDir, context.cacheDir, context.noBackupFilesDir)
            .map { it.canonicalPath + File.separator }
        val path = source.canonicalPath
        require(ownedRoots.any { path.startsWith(it) } && source.isFile && source.length() > 0L) {
            "เลือกได้เฉพาะไฟล์ที่แอปสร้างเสร็จแล้ว"
        }
        require(Regex("[A-Za-z0-9._-]{1,120}").matches(displayName)) { "ชื่อไฟล์ไม่ถูกต้อง" }
        require(mimeType == "video/mp4" || mimeType == "audio/mpeg") { "ชนิดไฟล์ไม่รองรับ" }
        check(!cancelled()) { "ยกเลิกก่อนบันทึกไฟล์" }
        val resolver = context.contentResolver
        val values = ContentValues().apply {
            put(MediaStore.MediaColumns.DISPLAY_NAME, displayName)
            put(MediaStore.MediaColumns.MIME_TYPE, mimeType)
            put(MediaStore.MediaColumns.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS + "/YT-DW/")
            put(MediaStore.MediaColumns.IS_PENDING, 1)
        }
        val uri = resolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, values)
            ?: error("สร้างรายการ Downloads ไม่สำเร็จ")
        try {
            check(!cancelled()) { "ยกเลิกก่อนเขียนไฟล์" }
            source.inputStream().use { input ->
                resolver.openOutputStream(uri, "w")?.use { output ->
                    val buffer = ByteArray(64 * 1024)
                    while (true) {
                        check(!cancelled()) { "ยกเลิกระหว่างบันทึกไฟล์" }
                        val count = input.read(buffer)
                        if (count < 0) break
                        output.write(buffer, 0, count)
                    }
                    output.flush()
                } ?: error("เปิด Downloads ไม่สำเร็จ")
            }
            check(!cancelled()) { "ยกเลิกก่อนยืนยันไฟล์" }
            val committed = ContentValues().apply { put(MediaStore.MediaColumns.IS_PENDING, 0) }
            check(resolver.update(uri, committed, null, null) == 1) { "ยืนยันไฟล์ใน Downloads ไม่สำเร็จ" }
            return uri
        } catch (failure: Exception) {
            // This URI was created above by this invocation; never inspect or delete other Downloads.
            try { resolver.delete(uri, null, null) } catch (_: Exception) { /* Preserve original failure. */ }
            throw failure
        }
    }
}

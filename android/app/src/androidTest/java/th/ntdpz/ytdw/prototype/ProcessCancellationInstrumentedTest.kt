package th.ntdpz.ytdw.prototype

import androidx.test.ext.junit.runners.AndroidJUnit4
import androidx.test.platform.app.InstrumentationRegistry
import org.junit.Assert.*
import org.junit.Test
import org.junit.runner.RunWith
import th.ntdpz.ytdw.prototype.engine.OfflineProbe
import th.ntdpz.ytdw.prototype.engine.OwnedPythonProcess
import java.io.File
import java.util.UUID
import java.util.concurrent.TimeUnit

@RunWith(AndroidJUnit4::class)
class ProcessCancellationInstrumentedTest {
    @Test fun cancellationStopsInheritedChildBeforeNextToolLaunch() {
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        OfflineProbe(context).execute { }
        val root = File(context.cacheDir, "cancel-group-test-${UUID.randomUUID()}").apply { check(mkdir()) }
        val script = File(root, "parent.py")
        val childReceipt = File(root, "child")
        script.writeText("""
            import os, sys, subprocess, time
            child = subprocess.Popen(['/system/bin/sleep', '60'])
            with open(sys.argv[1], 'x') as output:
                output.write(str(child.pid))
            while True:
                time.sleep(0.1)
        """.trimIndent())
        val runtime = File(context.noBackupFilesDir, "offline-probe/2026.08.19/python/usr")
        val python = File(context.applicationInfo.nativeLibraryDir, "libpython.so")
        val builder = ProcessBuilder(python.path, script.path, childReceipt.path)
        builder.environment().apply {
            clear(); put("PYTHONHOME", runtime.path); put("LD_LIBRARY_PATH", "${runtime.path}/lib")
            put("PATH", "/system/bin"); put("HOME", root.path); put("TMPDIR", root.path)
        }
        var owned: OwnedPythonProcess? = null
        try {
            owned = OwnedPythonProcess.start(builder, context.cacheDir)
            val deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(5)
            while (!childReceipt.isFile && System.nanoTime() < deadline) Thread.sleep(20)
            val pid = childReceipt.readText().toInt()
            assertTrue(pid > 1)
            fun childIsLive(): Boolean {
                val status = File("/proc/$pid/stat")
                if (!status.exists()) return false
                val state = try { status.readText().substringAfterLast(") ").substringBefore(' ') }
                    catch (_: java.io.FileNotFoundException) { return false }
                return state != "Z" && state != "X"
            }
            assertTrue(childIsLive())
            owned.stop()
            owned.close()
            val stoppedDeadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(5)
            while (childIsLive() && System.nanoTime() < stoppedDeadline) Thread.sleep(20)
            assertFalse("inherited child is still running", childIsLive())
            assertFalse(owned.process.isAlive)
            // A fresh tool still works after cancellation; no app-wide kill or stale group owner.
            OfflineProbe(context).execute { }
        } finally {
            owned?.close()
            root.listFiles()?.forEach { it.delete() }
            root.delete()
        }
    }
}

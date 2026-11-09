package th.ntdpz.ytdw.prototype.engine

import android.system.ErrnoException
import android.system.Os
import android.system.OsConstants
import java.io.File
import java.util.UUID
import java.util.concurrent.TimeUnit

/** Owns a new Python session, including inherited QuickJS children. No shell or Process.pid API. */
class OwnedPythonProcess private constructor(val process: Process, private val group: Int, private val directory: File) {
    private var signalled = false
    @Synchronized fun stop() {
        if (signalled) return
        // Only the group reported by our checked Python wrapper, before its go handshake.
        try { Os.kill(-group, OsConstants.SIGKILL) }
        catch (error: ErrnoException) { if (error.errno != OsConstants.ESRCH) throw error }
        signalled = true
    }

    fun close() {
        stop()
        check(process.waitFor(5, TimeUnit.SECONDS)) { "หยุด process ของเครื่องมือไม่สำเร็จ" }
        directory.listFiles()?.forEach { it.delete() }
        directory.delete() // Unique app-cache receipt directory only.
    }

    companion object {
        fun start(builder: ProcessBuilder, cache: File): OwnedPythonProcess {
            val original = builder.command().toList()
            require(original.size >= 2) { "ต้องระบุ Python และ script" }
            val directory = File(cache, "python-group-${UUID.randomUUID()}")
            check(directory.mkdir())
            val receipt = File(directory, "group")
            val go = File(directory, "go")
            val wrapper = """
                import os, sys, time, runpy
                receipt, go = sys.argv[1:3]
                os.setsid()
                pid = os.getpid()
                assert os.getpgrp() == pid and pid > 1
                with open(receipt, 'x') as output:
                    output.write(str(pid))
                    output.flush()
                    os.fsync(output.fileno())
                deadline = time.monotonic() + 10
                while not os.path.isfile(go):
                    if time.monotonic() > deadline:
                        raise RuntimeError('group handshake timed out')
                    time.sleep(0.01)
                sys.argv = sys.argv[3:]
                runpy.run_path(sys.argv[0], run_name='__main__')
            """.trimIndent()
            builder.command(listOf(original.first(), "-c", wrapper, receipt.path, go.path) + original.drop(1))
            val child = try { builder.start() } catch (error: Exception) { directory.delete(); throw error }
            try {
                val deadline = System.nanoTime() + TimeUnit.SECONDS.toNanos(5)
                var group: Int? = null
                while (group == null && child.isAlive && System.nanoTime() < deadline) {
                    if (receipt.isFile && receipt.length() in 1..16) group = receipt.readText().toIntOrNull()
                    if (group == null) Thread.sleep(10)
                }
                check(group != null && group > 1 && group != android.os.Process.myPid()) {
                    "เครื่องมือไม่ยืนยัน process group"
                }
                val owned = OwnedPythonProcess(child, group, directory)
                check(go.createNewFile())
                return owned
            } catch (error: Exception) {
                // No go file exists on a failed handshake, so the wrapper has spawned no children.
                child.destroyForcibly()
                child.waitFor(5, TimeUnit.SECONDS)
                directory.listFiles()?.forEach { it.delete() }
                directory.delete()
                throw error
            }
        }
    }
}

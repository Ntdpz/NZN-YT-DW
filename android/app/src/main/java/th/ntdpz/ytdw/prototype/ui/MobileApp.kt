package th.ntdpz.ytdw.prototype.ui

import android.Manifest
import android.content.pm.PackageManager
import android.os.Build
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Modifier
import androidx.compose.ui.Alignment
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.platform.*
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.lifecycle.viewmodel.compose.viewModel
import th.ntdpz.ytdw.core.*
import th.ntdpz.ytdw.core.State
import th.ntdpz.ytdw.prototype.HomeModel
import th.ntdpz.ytdw.prototype.ProbeModel
import th.ntdpz.ytdw.prototype.background.DownloadService

/* Hallmark · P5 H5 E4 S5 R5 V5 · native task workspace · design-system: android/design.md */
private enum class Page(val title: String, val nav: String) { ADD("เพิ่มลิงก์", "โหลด"), QUEUE("คิวดาวน์โหลด", "คิว"), TOOLS("เพิ่มเติม", "อื่น ๆ") }
private enum class Mark { DOWNLOAD, QUEUE, TOOLS, VIDEO, AUDIO, CHECK, LINK }

@Composable private fun MarkIcon(mark: Mark, color: Color = LocalContentColor.current, size: Int = 24) {
    Canvas(Modifier.size(size.dp).clearAndSetSemantics { }) {
        val unit = this.size.width / 24f
        fun line(a: Float, b: Float, c: Float, d: Float) = drawLine(color, Offset(a * unit,b * unit),Offset(c * unit,d * unit),2 * unit,StrokeCap.Round)
        when (mark) {
            Mark.DOWNLOAD -> { line(12f,3f,12f,15f); line(7f,10f,12f,15f); line(12f,15f,17f,10f); line(4f,17f,4f,21f); line(4f,21f,20f,21f); line(20f,21f,20f,17f) }
            Mark.QUEUE -> for (y in listOf(5f,12f,19f)) { drawCircle(color, unit, Offset(4*unit,y*unit)); line(9f,y,21f,y) }
            Mark.TOOLS -> for (x in listOf(5f,12f,19f)) drawCircle(color,2*unit,Offset(x*unit,12*unit))
            Mark.VIDEO -> { drawRoundRect(color,Offset(2*unit,5*unit),androidx.compose.ui.geometry.Size(15*unit,14*unit),androidx.compose.ui.geometry.CornerRadius(2*unit),style=Stroke(2*unit)); line(17f,9f,22f,6f); line(22f,6f,22f,18f); line(22f,18f,17f,15f) }
            Mark.AUDIO -> { line(9f,17f,9f,5f); line(9f,5f,20f,3f); line(20f,3f,20f,15f); drawCircle(color,3*unit,Offset(6*unit,18*unit),style=Stroke(2*unit)); drawCircle(color,3*unit,Offset(17*unit,16*unit),style=Stroke(2*unit)) }
            Mark.CHECK -> { line(5f,12f,10f,17f); line(10f,17f,20f,6f) }
            Mark.LINK -> { line(9f,15f,15f,9f); drawRoundRect(color,Offset(2*unit,11*unit),androidx.compose.ui.geometry.Size(11*unit,9*unit),androidx.compose.ui.geometry.CornerRadius(4*unit),style=Stroke(2*unit)); drawRoundRect(color,Offset(11*unit,3*unit),androidx.compose.ui.geometry.Size(11*unit,9*unit),androidx.compose.ui.geometry.CornerRadius(4*unit),style=Stroke(2*unit)) }
        }
    }
}

@Composable private fun Modifier.focusOutline(): Modifier {
    var focus by remember { mutableStateOf(false) }
    return this.onFocusChanged { focus = it.hasFocus }.border(2.dp, if (focus) AppTokens.Blue else AppTokens.Transparent, AppTokens.ControlShape)
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable fun MobileApp(sharedText: String?, shareRevision: Int) {
    val home: HomeModel = viewModel()
    val probe: ProbeModel = viewModel()
    val context = LocalContext.current
    val clipboard = LocalClipboardManager.current
    val keyboard = LocalSoftwareKeyboardController.current
    val busy by DownloadService.busy.collectAsState()
    val downloadMessage by DownloadService.message.collectAsState()
    var page by rememberSaveable { mutableStateOf(Page.ADD) }
    var draft by rememberSaveable { mutableStateOf("") }
    var format by rememberSaveable { mutableStateOf(Format.MP4) }
    var quality by rememberSaveable { mutableStateOf(Quality.BEST) }
    var audioQuality by rememberSaveable { mutableStateOf(AudioQuality.BEST) }
    var qualitySheet by rememberSaveable { mutableStateOf(false) }
    var about by rememberSaveable { mutableStateOf(false) }
    val diagnosticsBusy = probe.busy || probe.sampleBusy || probe.saveBusy
    val queued = home.jobs.count { it.state == State.QUEUED }
    val permission = rememberLauncherForActivityResult(ActivityResultContracts.RequestPermission()) { home.startQueue() }
    fun startQueue() {
        if (Build.VERSION.SDK_INT >= 33 && context.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED)
            permission.launch(Manifest.permission.POST_NOTIFICATIONS)
        else home.startQueue()
    }
    LaunchedEffect(shareRevision) {
        if (sharedText != null) {
            page = Page.ADD
            try { draft = YouTubeInput.validate(sharedText); home.shareError("ตรวจลิงก์แล้ว พร้อมเพิ่มลงคิว") }
            catch (_: Exception) { home.shareError("ลิงก์นี้ไม่รองรับ ใช้ลิงก์วิดีโอ YouTube", true) }
        }
    }
    val keyboardVisible = WindowInsets.ime.getBottom(LocalDensity.current) > 0
    BoxWithConstraints(Modifier.fillMaxSize()) {
        val rail = maxWidth >= 768.dp
        Scaffold(containerColor = AppTokens.Paper,
            topBar = { TopAppBar(title = { Text("YT-DW", style = MaterialTheme.typography.titleLarge) },
                actions = { TextButton(onClick = { about = true }, modifier = Modifier.focusOutline()) { Text("รุ่นทดลอง", style = MaterialTheme.typography.bodyMedium) } },
                colors = TopAppBarDefaults.topAppBarColors(containerColor = AppTokens.Paper)) },
            bottomBar = {
                Column(Modifier.imePadding()) {
                    if (page == Page.ADD || (page == Page.QUEUE && (queued > 0 || busy))) {
                        Surface(color = AppTokens.Surface) {
                            Box(Modifier.fillMaxWidth().padding(horizontal = AppTokens.SpaceXl, vertical = AppTokens.SpaceLg), contentAlignment = Alignment.Center) {
                                Button(onClick = {
                                    if (page == Page.ADD) {
                                        keyboard?.hide()
                                        home.add(draft,format,quality,audioQuality) { draft = ""; page = Page.QUEUE }
                                    } else startQueue()
                                }, enabled = home.loaded && !diagnosticsBusy && if (page == Page.ADD) draft.isNotBlank() else queued > 0 && !busy,
                                    shape = AppTokens.ControlShape, modifier = Modifier.widthIn(max = 640.dp).fillMaxWidth().heightIn(min = AppTokens.Target).focusOutline()) {
                                    if (page == Page.QUEUE && busy) CircularProgressIndicator(Modifier.size(20.dp), strokeWidth = 2.dp, color = LocalContentColor.current)
                                    else MarkIcon(if (page == Page.ADD) Mark.QUEUE else Mark.DOWNLOAD)
                                    Spacer(Modifier.width(AppTokens.SpaceSm))
                                    Text(if (page == Page.ADD) "เพิ่มลงคิว" else if (busy) "กำลังทำงาน" else "เริ่มโหลด", maxLines = 1)
                                }
                            }
                        }
                    }
                    if (!rail && !keyboardVisible) NavigationBar(containerColor = AppTokens.Surface) {
                        Page.entries.forEach { target -> NavigationBarItem(selected = page == target, onClick = { keyboard?.hide(); page = target },
                            icon = { NavigationMark(target, queued) }, label = { Text(target.nav, maxLines = 1) },
                            colors = NavigationBarItemDefaults.colors(indicatorColor = AppTokens.SoftBlue), modifier = Modifier.focusOutline()) }
                    }
                }
            }) { padding ->
            Row(Modifier.fillMaxSize().padding(padding)) {
                if (rail) NavigationRail(containerColor = AppTokens.Surface) {
                    Spacer(Modifier.height(AppTokens.SpaceXl))
                    Page.entries.forEach { target -> NavigationRailItem(selected = page == target, onClick = { keyboard?.hide(); page = target },
                        icon = { NavigationMark(target,queued) }, label = { Text(target.nav,maxLines=1) }, modifier = Modifier.focusOutline()) }
                }
                Box(Modifier.weight(1f).fillMaxHeight(), contentAlignment = Alignment.TopCenter) {
                    when(page) {
                        Page.ADD -> AddPage(draft,{ draft=it; home.clearMessage() },format,{format=it},
                            if (format == Format.MP4) videoQuality(quality) else soundQuality(audioQuality),
                            {qualitySheet=true}, { clipboard.getText()?.text?.let { draft=it; home.clearMessage() } },home)
                        Page.QUEUE -> QueuePage(home,busy,downloadMessage,{page=Page.ADD})
                        Page.TOOLS -> ToolsPage(probe,busy,{about=true})
                    }
                }
            }
        }
    }
    if (qualitySheet) ModalBottomSheet(onDismissRequest={qualitySheet=false},containerColor=AppTokens.Surface) {
        Column(Modifier.fillMaxWidth().verticalScroll(rememberScrollState()).padding(horizontal=AppTokens.SpaceXl).padding(bottom=AppTokens.SpaceXl)) {
            Text(if(format==Format.MP4) "คุณภาพวิดีโอ" else "คุณภาพเสียง",style=MaterialTheme.typography.titleLarge)
            Spacer(Modifier.height(AppTokens.SpaceLg))
            if(format==Format.MP4) Quality.entries.forEach { option ->
                QualityRow(videoQuality(option),quality==option) {quality=option;qualitySheet=false}
            } else AudioQuality.entries.forEach { option ->
                QualityRow(soundQuality(option),audioQuality==option) {audioQuality=option;qualitySheet=false}
            }
        }
    }
    if(about) AlertDialog(onDismissRequest={about=false}, title={Text("เกี่ยวกับรุ่นทดลอง")},
        text={Column(Modifier.heightIn(max=420.dp).verticalScroll(rememberScrollState()),verticalArrangement=Arrangement.spacedBy(AppTokens.SpaceLg)) {
            Text("ดาวน์โหลดและแปลงไฟล์ในเครื่อง การอ่านข้อมูลและดาวน์โหลดยังติดต่อ YouTube / CDN พรีวิวในรุ่นถัดไปจะติดต่อ YouTube เช่นกัน")
            Text("ยังไม่ใช่รุ่นแจกทั่วไป: ต้องตรวจมือถือ ARM64 จริง ใบอนุญาตและซอร์สเครื่องมือ ความปลอดภัย และ Android หลายรุ่น")
            Text("ต้นแบบจำกัดสตรีมละ 250 MiB งานละ 20 นาที และการแปลงครั้งละ 60 วินาที เตรียมเครื่องมือต้องมีพื้นที่มากกว่า 700 MB และเผื่อไฟล์เพิ่ม")
            Text("ไฟล์สำเร็จอยู่ใน Download/YT-DW หากระบบหยุดแอป งานค้างจะพักเมื่อเปิดใหม่ ต้องกดเริ่มเอง ไม่รับประกันการโหลดต่อทุกครั้ง")
            Text("ยังไม่รองรับโฟลเดอร์อื่น Playlist หรือเครื่องเล่น ไม่มีโฆษณา telemetry การอ่านบัญชี/cookie หรือการอ่าน clipboard เบื้องหลัง")
        }},confirmButton={TextButton(onClick={about=false}) {Text("ปิด")}})
}

@Composable private fun NavigationMark(page: Page,queued:Int) {
    BadgedBox(badge={if(page==Page.QUEUE && queued>0) Badge(containerColor=AppTokens.Blue,contentColor=AppTokens.Surface) {Text(queued.toString())}}) {
        MarkIcon(when(page){Page.ADD->Mark.DOWNLOAD;Page.QUEUE->Mark.QUEUE;Page.TOOLS->Mark.TOOLS})
    }
}

@Composable private fun AddPage(draft:String,onDraft:(String)->Unit,format:Format,onFormat:(Format)->Unit,quality:String,onQuality:()->Unit,onPaste:()->Unit,home:HomeModel) {
    Column(Modifier.widthIn(max=640.dp).fillMaxWidth().verticalScroll(rememberScrollState()).padding(AppTokens.SpaceXl),verticalArrangement=Arrangement.spacedBy(AppTokens.SpaceXl)) {
        Column(verticalArrangement=Arrangement.spacedBy(AppTokens.SpaceXs)) {
            Text("ดาวน์โหลดจากลิงก์",style=MaterialTheme.typography.headlineSmall)
            Text("วางลิงก์ YouTube แล้วเลือกไฟล์ที่ต้องการ",style=MaterialTheme.typography.bodyMedium,color=AppTokens.Muted)
        }
        Surface(shape=AppTokens.CardShape,color=AppTokens.Surface) {
            Column(Modifier.padding(AppTokens.SpaceLg),verticalArrangement=Arrangement.spacedBy(AppTokens.SpaceMd)) {
                Text("ลิงก์วิดีโอ",style=MaterialTheme.typography.titleMedium)
                OutlinedTextField(value=draft,onValueChange=onDraft,placeholder={Text("https://youtu.be/…",style=MaterialTheme.typography.bodyMedium)},
                    isError=home.messageIsError, keyboardOptions=KeyboardOptions(keyboardType=KeyboardType.Uri),maxLines=3,
                    shape=AppTokens.ControlShape,modifier=Modifier.fillMaxWidth().semantics{contentDescription="ลิงก์วิดีโอ"})
                OutlinedButton(onClick=onPaste,shape=AppTokens.ControlShape,modifier=Modifier.fillMaxWidth().heightIn(min=AppTokens.Target).focusOutline()) {
                    MarkIcon(Mark.LINK); Spacer(Modifier.width(AppTokens.SpaceSm)); Text("วางลิงก์",maxLines=1)
                }
                if(home.message.isNotBlank()) Text(home.message,style=MaterialTheme.typography.bodyMedium,color=if(home.messageIsError) AppTokens.Error else AppTokens.Blue,
                    modifier=Modifier.semantics{liveRegion=LiveRegionMode.Polite})
            }
        }
        Column(verticalArrangement=Arrangement.spacedBy(AppTokens.SpaceMd)) {
            Text("ไฟล์ที่ต้องการ",style=MaterialTheme.typography.titleMedium)
            Row(horizontalArrangement=Arrangement.spacedBy(AppTokens.SpaceMd)) {
                FormatTile(Format.MP4,format==Format.MP4,{onFormat(Format.MP4)},Modifier.weight(1f))
                FormatTile(Format.MP3,format==Format.MP3,{onFormat(Format.MP3)},Modifier.weight(1f))
            }
        }
        Surface(onClick=onQuality,shape=AppTokens.CardShape,color=AppTokens.Surface,modifier=Modifier.fillMaxWidth().focusOutline()) {
            Column(Modifier.padding(AppTokens.SpaceLg),verticalArrangement=Arrangement.spacedBy(AppTokens.SpaceXs)) {
                Text("คุณภาพ",style=MaterialTheme.typography.bodyMedium,color=AppTokens.Muted)
                Row(Modifier.fillMaxWidth(),verticalAlignment=Alignment.CenterVertically) {
                    Text(quality,style=MaterialTheme.typography.titleMedium,modifier=Modifier.weight(1f))
                    Text("เลือก",style=MaterialTheme.typography.bodyMedium,color=AppTokens.Blue)
                }
            }
        }
        Column(verticalArrangement=Arrangement.spacedBy(AppTokens.SpaceXs)) {
            Text("บันทึกใน Download/YT-DW",style=MaterialTheme.typography.bodyMedium)
            Text("แปลงในเครื่อง · ใช้อินเทอร์เน็ต",style=MaterialTheme.typography.bodyMedium,color=AppTokens.Muted)
        }
    }
}

@Composable private fun FormatTile(format:Format,selected:Boolean,onClick:()->Unit,modifier:Modifier) {
    Surface(onClick=onClick,shape=AppTokens.ControlShape,color=if(selected) AppTokens.SoftBlue else AppTokens.Surface,
        border=BorderStroke(2.dp,if(selected) AppTokens.Blue else AppTokens.Rule),
        modifier=modifier.focusOutline().semantics{this.selected=selected;role=Role.RadioButton}) {
        Column(Modifier.padding(AppTokens.SpaceLg),verticalArrangement=Arrangement.spacedBy(AppTokens.SpaceSm)) {
            Row(Modifier.fillMaxWidth(),horizontalArrangement=Arrangement.SpaceBetween) {
                MarkIcon(if(format==Format.MP4) Mark.VIDEO else Mark.AUDIO,AppTokens.Blue)
                if(selected) MarkIcon(Mark.CHECK,AppTokens.Blue,20)
            }
            Text(format.name,style=MaterialTheme.typography.titleLarge)
            Text(if(format==Format.MP4) "วิดีโอ" else "เสียง",style=MaterialTheme.typography.bodyMedium,color=AppTokens.Muted)
        }
    }
}

@Composable private fun QualityRow(text:String,selected:Boolean,onClick:()->Unit) {
    Surface(onClick=onClick,color=if(selected) AppTokens.SoftBlue else AppTokens.Surface,shape=AppTokens.ControlShape,
        modifier=Modifier.fillMaxWidth().heightIn(min=AppTokens.Target).focusOutline().semantics{this.selected=selected;role=Role.RadioButton}) {
        Row(Modifier.padding(AppTokens.SpaceLg),verticalAlignment=Alignment.CenterVertically) {
            Text(text,modifier=Modifier.weight(1f)); if(selected) MarkIcon(Mark.CHECK,AppTokens.Blue)
        }
    }
}

@Composable private fun QueuePage(home:HomeModel,busy:Boolean,message:String,onAdd:()->Unit) {
    val queued=home.jobs.count{it.state==State.QUEUED}
    val completed=home.jobs.count{it.state==State.SUCCESS}
    LazyColumn(Modifier.widthIn(max=840.dp).fillMaxSize(),contentPadding=PaddingValues(AppTokens.SpaceXl),verticalArrangement=Arrangement.spacedBy(AppTokens.SpaceLg)) {
        item {Column(verticalArrangement=Arrangement.spacedBy(AppTokens.SpaceXs)) {
            Text("คิวดาวน์โหลด",style=MaterialTheme.typography.headlineSmall)
            Text(if(busy) "ทำงานทีละรายการ" else "รอ $queued · เสร็จแล้ว $completed",style=MaterialTheme.typography.bodyMedium,color=AppTokens.Muted)
        }}
        if(home.jobs.isEmpty()) item {
            Column(Modifier.fillMaxWidth().padding(vertical=AppTokens.Space2xl),horizontalAlignment=Alignment.CenterHorizontally,verticalArrangement=Arrangement.spacedBy(AppTokens.SpaceLg)) {
                MarkIcon(Mark.QUEUE,AppTokens.Muted,40)
                Text("คิวยังว่าง",style=MaterialTheme.typography.titleLarge)
                Text("เพิ่มลิงก์เพื่อเริ่มดาวน์โหลด",style=MaterialTheme.typography.bodyMedium,color=AppTokens.Muted)
                OutlinedButton(onClick=onAdd,modifier=Modifier.heightIn(min=AppTokens.Target).focusOutline()) {Text("เพิ่มลิงก์",maxLines=1)}
            }
        }
        if(message.isNotBlank()) item {Text(message,style=MaterialTheme.typography.bodyMedium,color=AppTokens.Muted)}
        if(home.messageIsError && home.message.isNotBlank()) item {Text(home.message,color=AppTokens.Error,modifier=Modifier.semantics{liveRegion=LiveRegionMode.Polite})}
        items(home.jobs,key={it.id}) {job-> JobRow(job,{home.cancel(job.id)},{home.retry(job.id)})}
    }
}

@Composable private fun JobRow(job:Job,onCancel:()->Unit,onRetry:()->Unit) {
    val active=job.state in activeStates
    Surface(color=AppTokens.Surface,shape=AppTokens.CardShape) {
        Column(Modifier.fillMaxWidth().padding(AppTokens.SpaceLg),verticalArrangement=Arrangement.spacedBy(AppTokens.SpaceMd)) {
            Row(verticalAlignment=Alignment.CenterVertically,horizontalArrangement=Arrangement.spacedBy(AppTokens.SpaceMd)) {
                MarkIcon(if(job.request.format==Format.MP4) Mark.VIDEO else Mark.AUDIO,AppTokens.Blue,28)
                Column(Modifier.weight(1f)) {
                    Text("คลิป ${YouTubeInput.resourceKey(job.request.url).substringAfter(':')}",style=MaterialTheme.typography.titleMedium)
                    Text("${job.request.format} · ${if(job.request.format==Format.MP4) videoQuality(job.request.quality) else soundQuality(job.request.audioQuality)}",style=MaterialTheme.typography.bodyMedium,color=AppTokens.Muted)
                }
            }
            val color=when(job.state){State.ERROR->AppTokens.Error;State.SUCCESS->AppTokens.Success;else->AppTokens.Blue}
            Text(jobStatus(job.state),style=MaterialTheme.typography.titleMedium,color=color,modifier=Modifier.semantics{liveRegion=LiveRegionMode.Polite})
            if(active) LinearProgressIndicator(Modifier.fillMaxWidth(),color=AppTokens.Blue,trackColor=AppTokens.SoftBlue)
            if(job.error.isNotBlank()) Text(job.error,style=MaterialTheme.typography.bodyMedium,color=AppTokens.Error)
            if(job.state==State.SUCCESS) Text("บันทึกใน Download/YT-DW",style=MaterialTheme.typography.bodyMedium,color=AppTokens.Muted)
            if(job.state==State.QUEUED || (active && job.state!=State.CANCELLING)) OutlinedButton(onClick=onCancel,
                modifier=Modifier.heightIn(min=AppTokens.Target).focusOutline(),shape=AppTokens.ControlShape) {Text(if(active) "ยกเลิก" else "นำออก",maxLines=1)}
            if(job.state==State.ERROR || job.state==State.CANCELLED) OutlinedButton(onClick=onRetry,
                modifier=Modifier.heightIn(min=AppTokens.Target).focusOutline(),shape=AppTokens.ControlShape) {Text("ลองใหม่",maxLines=1)}
        }
    }
}

@Composable private fun ToolsPage(probe:ProbeModel,downloading:Boolean,onAbout:()->Unit) {
    var details by rememberSaveable{mutableStateOf(false)}
    Column(Modifier.widthIn(max=640.dp).fillMaxWidth().verticalScroll(rememberScrollState()).padding(AppTokens.SpaceXl),verticalArrangement=Arrangement.spacedBy(AppTokens.SpaceXl)) {
        Text("เพิ่มเติม",style=MaterialTheme.typography.headlineSmall)
        Surface(onClick=onAbout,color=AppTokens.Surface,shape=AppTokens.CardShape,modifier=Modifier.fillMaxWidth().focusOutline()) {
            Column(Modifier.padding(AppTokens.SpaceLg)) {Text("เกี่ยวกับแอป",style=MaterialTheme.typography.titleMedium);Text("รุ่นทดลองและข้อควรรู้",style=MaterialTheme.typography.bodyMedium,color=AppTokens.Muted)}
        }
        Column(verticalArrangement=Arrangement.spacedBy(AppTokens.SpaceMd)) {
            Text("ตรวจเครื่องมือ",style=MaterialTheme.typography.titleLarge)
            Text("ตรวจไฟล์เครื่องมือและลองรวมวิดีโอ / แปลงเสียงในเครื่อง",style=MaterialTheme.typography.bodyMedium,color=AppTokens.Muted)
            Text(if(probe.error) "ตรวจไม่ผ่าน" else if(probe.done) "ตรวจผ่านรอบนี้" else if(probe.busy) "กำลังตรวจ" else "ยังไม่ได้ตรวจรอบนี้",
                color=if(probe.error) AppTokens.Error else AppTokens.Blue,modifier=Modifier.semantics{liveRegion=LiveRegionMode.Polite})
            if(probe.busy) {LinearProgressIndicator(Modifier.fillMaxWidth());OutlinedButton(onClick=probe::cancel,modifier=Modifier.heightIn(min=AppTokens.Target).focusOutline()) {Text("ยกเลิก",maxLines=1)}}
            else OutlinedButton(onClick=probe::start,enabled=!downloading && !probe.sampleBusy && !probe.saveBusy,modifier=Modifier.fillMaxWidth().heightIn(min=AppTokens.Target).focusOutline()) {Text("เริ่มตรวจ",maxLines=1)}
            TextButton(onClick={details=!details},modifier=Modifier.heightIn(min=AppTokens.Target).focusOutline()) {Text(if(details) "ซ่อนรายละเอียด" else "ดูรายละเอียด",maxLines=1)}
            if(details || probe.error) probe.lines.forEach{Text(it,style=MaterialTheme.typography.bodyMedium)}
        }
        if(probe.done) Column(verticalArrangement=Arrangement.spacedBy(AppTokens.SpaceMd)) {
            HorizontalDivider(color=AppTokens.Rule)
            Text("ไฟล์ทดลอง",style=MaterialTheme.typography.titleLarge)
            Text("สร้างไฟล์ใหม่ใน Download/YT-DW ไม่เขียนทับไฟล์เดิม",style=MaterialTheme.typography.bodyMedium,color=AppTokens.Muted)
            OutlinedButton(onClick=probe::saveTestFiles,enabled=!downloading && !probe.busy && !probe.saveBusy && !probe.sampleBusy,
                modifier=Modifier.fillMaxWidth().heightIn(min=AppTokens.Target).focusOutline()) {Text(if(probe.saveBusy) "กำลังบันทึก" else "บันทึกสื่อจำลอง",maxLines=1)}
            if(probe.savedMessage.isNotBlank()) Text(probe.savedMessage,style=MaterialTheme.typography.bodyMedium)
            Text("คลิปตัวอย่างใช้เน็ตและสร้าง MP4/MP3 ควรเปิดหน้านี้ค้างไว้",style=MaterialTheme.typography.bodyMedium,color=AppTokens.Muted)
            Button(onClick=probe::startSample,enabled=!downloading && !probe.sampleBusy && !probe.busy && !probe.saveBusy,
                modifier=Modifier.fillMaxWidth().heightIn(min=AppTokens.Target).focusOutline()) {Text(if(probe.sampleBusy) "กำลังทดสอบ" else "โหลดคลิปตัวอย่าง",maxLines=1)}
            if(probe.sampleBusy) {LinearProgressIndicator(Modifier.fillMaxWidth());OutlinedButton(onClick=probe::cancelSample,modifier=Modifier.heightIn(min=AppTokens.Target).focusOutline()){Text("ยกเลิก",maxLines=1)}}
            if(probe.sampleMessage.isNotBlank()) Text(probe.sampleMessage,style=MaterialTheme.typography.bodyMedium)
            probe.sampleLines.forEach{Text(it,style=MaterialTheme.typography.bodyMedium)}
        }
    }
}

private fun videoQuality(quality:Quality)=quality.height?.let{"${it}p"} ?: "ดีที่สุด"
private fun soundQuality(quality:AudioQuality)=quality.bitrateKbps?.let{"$it kbps"} ?: "ดีที่สุด"
private fun jobStatus(state:State)=when(state){State.QUEUED->"รอเริ่ม";State.RUNNING->"กำลังดาวน์โหลด";State.PROCESSING->"กำลังแปลง";State.SAVING->"กำลังบันทึก";State.CANCELLING->"กำลังยกเลิก";State.SUCCESS->"เสร็จแล้ว";State.ERROR->"โหลดไม่สำเร็จ";State.CANCELLED->"ยกเลิกแล้ว"}

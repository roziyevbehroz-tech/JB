package uz.behruz.jb

import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.AccountCircle
import androidx.compose.material.icons.filled.Home
import androidx.compose.material.icons.filled.Person
import androidx.compose.material.icons.filled.Refresh
import androidx.compose.material.icons.filled.Settings
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CenterAlignedTopAppBar
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.FilterChip
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.ListItem
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.RadioButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SegmentedButton
import androidx.compose.material3.SegmentedButtonDefaults
import androidx.compose.material3.SingleChoiceSegmentedButtonRow
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import com.journeyapps.barcodescanner.ScanContract
import com.journeyapps.barcodescanner.ScanOptions
import androidx.activity.compose.rememberLauncherForActivityResult
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneId
import java.time.format.DateTimeFormatter

// ============================================================================
// Ulanish
// ============================================================================
@Composable
fun SetupScreen(vm: AppViewModel) {
    var url by rememberSaveable { mutableStateOf("") }
    var token by rememberSaveable { mutableStateOf("") }
    val snackbar = remember { SnackbarHostState() }
    MessageEffect(vm, snackbar)

    val scanner = rememberLauncherForActivityResult(ScanContract()) { result ->
        val raw = result.contents ?: return@rememberLauncherForActivityResult
        val pair = parsePairing(raw)
        if (pair == null) vm.message = "Bu JB QR kodi emas"
        else vm.connect(pair.first, pair.second)
    }

    Scaffold(snackbarHost = { SnackbarHost(snackbar) }) { pad ->
        Column(
            Modifier.padding(pad).padding(24.dp).fillMaxSize().verticalScroll(rememberScrollState()),
            verticalArrangement = Arrangement.spacedBy(16.dp),
        ) {
            Spacer(Modifier.height(24.dp))
            Text("JB ga ulanish", style = MaterialTheme.typography.headlineMedium)
            Text(
                "Kompyuterdagi QR kodni skanerlang. Server manzili va maxfiy kalit telefonda shifrlangan holda saqlanadi.",
                style = MaterialTheme.typography.bodyMedium,
            )
            Button(
                onClick = {
                    scanner.launch(
                        ScanOptions()
                            .setDesiredBarcodeFormats(ScanOptions.QR_CODE)
                            .setPrompt("JB QR kodini kameraga tuting")
                            .setBeepEnabled(false)
                            .setOrientationLocked(false)
                    )
                },
                enabled = !vm.loading,
                modifier = Modifier.fillMaxWidth(),
            ) { Text("QR kodni skanerlash") }

            HorizontalDivider()
            Text("yoki qo'lda kiriting", style = MaterialTheme.typography.labelLarge)
            OutlinedTextField(
                value = url, onValueChange = { url = it },
                label = { Text("Server manzili (https://...)") },
                singleLine = true, modifier = Modifier.fillMaxWidth(),
            )
            OutlinedTextField(
                value = token, onValueChange = { token = it },
                label = { Text("Maxfiy kalit (token)") },
                singleLine = true, visualTransformation = PasswordVisualTransformation(),
                modifier = Modifier.fillMaxWidth(),
            )
            OutlinedButton(
                onClick = { vm.connect(url, token) },
                enabled = !vm.loading && url.startsWith("https://") && token.length >= 20,
                modifier = Modifier.fillMaxWidth(),
            ) { Text("Ulanish") }
            if (vm.loading) LinearProgressIndicator(Modifier.fillMaxWidth())
        }
    }
}

// ============================================================================
// Asosiy oyna: pastki menyu + 4 bo'lim
// ============================================================================
private data class Tab(val title: String, val icon: ImageVector)

private val TABS = listOf(
    Tab("Bosh", Icons.Filled.Home),
    Tab("Kontaktlar", Icons.Filled.Person),
    Tab("Men haqimda", Icons.Filled.AccountCircle),
    Tab("Sozlamalar", Icons.Filled.Settings),
)

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun MainScreen(vm: AppViewModel) {
    var tab by rememberSaveable { mutableIntStateOf(0) }
    val snackbar = remember { SnackbarHostState() }
    MessageEffect(vm, snackbar)

    Scaffold(
        topBar = {
            CenterAlignedTopAppBar(
                title = { Text(TABS[tab].title) },
                actions = {
                    IconButton(onClick = { vm.refresh() }) { Icon(Icons.Filled.Refresh, "Yangilash") }
                },
            )
        },
        bottomBar = {
            NavigationBar {
                TABS.forEachIndexed { i, t ->
                    NavigationBarItem(
                        selected = tab == i, onClick = { tab = i },
                        icon = { Icon(t.icon, t.title) }, label = { Text(t.title) },
                    )
                }
            }
        },
        snackbarHost = { SnackbarHost(snackbar) },
    ) { pad ->
        Column(Modifier.padding(pad).fillMaxSize()) {
            if (vm.loading) LinearProgressIndicator(Modifier.fillMaxWidth())
            when (tab) {
                0 -> HomeTab(vm)
                1 -> ContactsTab(vm)
                2 -> AboutTab(vm)
                else -> SettingsTab(vm)
            }
        }
    }
}

@Composable
private fun MessageEffect(vm: AppViewModel, snackbar: SnackbarHostState) {
    val msg = vm.message
    LaunchedEffect(msg) {
        if (msg != null) {
            snackbar.showSnackbar(msg)
            vm.message = null
        }
    }
}

@Composable
private fun Section(title: String, content: @Composable () -> Unit) {
    Card(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
            Text(title, style = MaterialTheme.typography.titleMedium)
            content()
        }
    }
}

private val TIME = DateTimeFormatter.ofPattern("HH:mm")
private val DATE_TIME = DateTimeFormatter.ofPattern("dd.MM HH:mm")

private fun fmt(ts: Double, withDate: Boolean = false): String {
    val t = Instant.ofEpochMilli((ts * 1000).toLong()).atZone(ZoneId.systemDefault())
    val today = t.toLocalDate() == LocalDate.now()
    return if (today && !withDate) t.format(TIME) else t.format(DATE_TIME)
}

// ============================================================================
// Bosh: rejim, hozirgi holat, so'nggi faollik
// ============================================================================
@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun HomeTab(vm: AppViewModel) {
    val st = vm.state
    var statusText by rememberSaveable(st.status.text) { mutableStateOf(st.status.text) }
    var hours by rememberSaveable { mutableIntStateOf(1) } // 1, 3, -1 = bugun, 0 = muddatsiz

    LazyColumn(
        contentPadding = PaddingValues(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        item {
            Section("Rejim") {
                val modes = listOf("off", "draft", "auto")
                SingleChoiceSegmentedButtonRow(Modifier.fillMaxWidth()) {
                    modes.forEachIndexed { i, m ->
                        SegmentedButton(
                            selected = st.mode == m,
                            onClick = { if (st.mode != m) vm.setMode(m) },
                            shape = SegmentedButtonDefaults.itemShape(i, modes.size),
                        ) { Text(modeLabel(m)) }
                    }
                }
                Text(
                    when (st.mode) {
                        "auto" -> "Bot oddiy xabarlarga o'zi javob beradi."
                        "draft" -> "Bot javobni tayyorlaydi, yubormaydi."
                        else -> "Bot hech narsa qilmaydi."
                    },
                    style = MaterialTheme.typography.bodySmall,
                )
            }
        }
        item {
            Section("Hozirgi holat") {
                if (st.status.text.isNotBlank()) {
                    val until = if (st.status.until > 0) " · ${fmt(st.status.until)} gacha" else ""
                    Text("Hozir: ${st.status.text}$until", style = MaterialTheme.typography.bodyMedium)
                }
                OutlinedTextField(
                    value = statusText, onValueChange = { statusText = it },
                    placeholder = { Text("masalan: darsdaman, metrodaman") },
                    singleLine = true, modifier = Modifier.fillMaxWidth(),
                )
                Row(Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                    listOf(1 to "1 soat", 3 to "3 soat", -1 to "Bugun", 0 to "Muddatsiz").forEach { (h, label) ->
                        FilterChip(selected = hours == h, onClick = { hours = h }, label = { Text(label) })
                    }
                }
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    Button(onClick = { vm.setStatus(statusText, untilFor(hours)) }, enabled = statusText.isNotBlank()) {
                        Text("Saqlash")
                    }
                    OutlinedButton(onClick = { statusText = ""; vm.setStatus("", 0.0) }) { Text("Tozalash") }
                }
            }
        }
        item { Text("So'nggi faollik", style = MaterialTheme.typography.titleMedium) }
        if (vm.activity.isEmpty()) {
            item { Text("Hali hech kim yozmagan.", style = MaterialTheme.typography.bodySmall) }
        }
        items(vm.activity, key = { it.id }) { a ->
            ListItem(
                headlineContent = { Text("${a.name} — ${actionLabel(a.action)}") },
                supportingContent = { if (a.reason.isNotBlank()) Text(a.reason) },
                trailingContent = { Text(fmt(a.ts)) },
            )
        }
    }
}

private fun untilFor(hours: Int): Double {
    val now = System.currentTimeMillis() / 1000.0
    return when (hours) {
        0 -> 0.0
        -1 -> LocalDate.now().atTime(23, 59).atZone(ZoneId.systemDefault()).toEpochSecond().toDouble()
        else -> now + hours * 3600
    }
}

private fun actionLabel(action: String) = when (action) {
    "reply" -> "bot javob berdi"
    "draft" -> "qoralama tayyorlandi"
    "notify", "notify_hold" -> "sizga xabar berildi"
    "notify_limit" -> "suhbat uzaydi, sizga uzatildi"
    "ignore" -> "bot jim turdi"
    else -> action
}

// ============================================================================
// Kontaktlar
// ============================================================================
@Composable
private fun ContactsTab(vm: AppViewModel) {
    var editing by remember { mutableStateOf<Contact?>(null) }
    if (vm.contacts.isEmpty()) {
        Text(
            "Bu yerda sizga yozgan odamlar paydo bo'ladi. Har biriga kimligini va qanday murojaat qilishni yozib qo'ying.",
            Modifier.padding(24.dp), style = MaterialTheme.typography.bodyMedium,
        )
    }
    LazyColumn(contentPadding = PaddingValues(vertical = 8.dp)) {
        items(vm.contacts, key = { it.user_id }) { c ->
            val details = listOfNotNull(
                c.relation.ifBlank { null },
                c.address.ifBlank { null }?.let { "\"$it\"" },
                if (!c.auto_reply) "bot javob bermaydi" else null,
            ).joinToString(" · ").ifBlank { "ma'lumot kiritilmagan" }
            ListItem(
                headlineContent = { Text(c.name.ifBlank { "Noma'lum" }) },
                supportingContent = { Text(details) },
                trailingContent = { if (c.last_seen > 0) Text(fmt(c.last_seen)) },
                modifier = Modifier.clickable { editing = c },
            )
            HorizontalDivider()
        }
    }
    editing?.let { c -> ContactDialog(c, onDismiss = { editing = null }) { vm.saveContact(it); editing = null } }
}

@Composable
private fun ContactDialog(c: Contact, onDismiss: () -> Unit, onSave: (Contact) -> Unit) {
    var relation by remember { mutableStateOf(c.relation) }
    var address by remember { mutableStateOf(c.address) }
    var notes by remember { mutableStateOf(c.notes) }
    var auto by remember { mutableStateOf(c.auto_reply) }
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(c.name.ifBlank { "Kontakt" }) },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(10.dp), modifier = Modifier.verticalScroll(rememberScrollState())) {
                OutlinedTextField(
                    value = relation, onValueChange = { relation = it },
                    label = { Text("Kim? (do'st, o'quvchi, oila...)") }, singleLine = true,
                )
                Text("Murojaat", style = MaterialTheme.typography.labelLarge)
                Row(verticalAlignment = Alignment.CenterVertically) {
                    listOf("" to "—", "siz" to "siz", "sen" to "sen").forEach { (v, label) ->
                        RadioButton(selected = address == v, onClick = { address = v })
                        Text(label)
                        Spacer(Modifier.width(8.dp))
                    }
                }
                OutlinedTextField(
                    value = notes, onValueChange = { notes = it },
                    label = { Text("Eslatma (bot shuni biladi)") },
                    modifier = Modifier.heightIn(min = 90.dp),
                )
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text("Bot javob bersin", Modifier.weight(1f))
                    Switch(checked = auto, onCheckedChange = { auto = it })
                }
            }
        },
        confirmButton = {
            TextButton(onClick = { onSave(c.copy(relation = relation, address = address, notes = notes, auto_reply = auto)) }) {
                Text("Saqlash")
            }
        },
        dismissButton = { TextButton(onClick = onDismiss) { Text("Bekor") } },
    )
}

// ============================================================================
// Men haqimda
// ============================================================================
private const val ABOUT_HINT = """Kim man: ...
Kasbim: ...
Shahrim: ...
Loyihalarim: ...
Ish jadvalim: ...
Tez-tez so'raladigan savollar va javoblari: ...
Nima qilmaslik kerak: narx va uchrashuv bo'yicha kelishmasin"""

@Composable
private fun AboutTab(vm: AppViewModel) {
    var text by rememberSaveable(vm.state.about) { mutableStateOf(vm.state.about) }
    Column(
        Modifier.padding(16.dp).fillMaxSize().verticalScroll(rememberScrollState()),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Text(
            "Bot faqat shu yerdagi faktlarga tayanadi. Bu yerda yo'q narsani o'zidan to'qimaydi.",
            style = MaterialTheme.typography.bodyMedium,
        )
        OutlinedTextField(
            value = text, onValueChange = { text = it },
            placeholder = { Text(ABOUT_HINT) },
            modifier = Modifier.fillMaxWidth().heightIn(min = 320.dp),
        )
        Button(onClick = { vm.saveAbout(text) }, modifier = Modifier.fillMaxWidth()) { Text("Saqlash") }
    }
}

// ============================================================================
// Sozlamalar
// ============================================================================
@Composable
private fun SettingsTab(vm: AppViewModel) {
    val s = vm.state.settings
    var takeover by rememberSaveable(s.takeover_min) { mutableStateOf(s.takeover_min.toString()) }
    var turns by rememberSaveable(s.max_auto_turns) { mutableStateOf(s.max_auto_turns.toString()) }
    var window by rememberSaveable(s.window_min) { mutableStateOf(s.window_min.toString()) }
    var confirmLogout by remember { mutableStateOf(false) }

    Column(
        Modifier.padding(16.dp).fillMaxSize().verticalScroll(rememberScrollState()),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Section("Bot xulqi") {
            NumberField("Siz yozsangiz, bot necha daqiqa jim tursin (0 = o'chiq)", takeover) { takeover = it }
            NumberField("Bitta suhbatda bot ko'pi bilan nechta javob bersin", turns) { turns = it }
            NumberField("Suhbat oynasi (daqiqa)", window) { window = it }
            Button(
                onClick = {
                    vm.saveSettings(
                        BotSettings(
                            takeover_min = takeover.toIntOrNull() ?: s.takeover_min,
                            max_auto_turns = turns.toIntOrNull() ?: s.max_auto_turns,
                            window_min = window.toIntOrNull() ?: s.window_min,
                        )
                    )
                },
                modifier = Modifier.fillMaxWidth(),
            ) { Text("Saqlash") }
        }
        Section("Ulanish") {
            Text(vm.serverUrl, style = MaterialTheme.typography.bodySmall)
            OutlinedButton(onClick = { confirmLogout = true }, modifier = Modifier.fillMaxWidth()) {
                Text("Ulanishni o'chirish")
            }
        }
        Text("JB ${BuildConfig.VERSION_NAME}", style = MaterialTheme.typography.labelSmall)
    }
    if (confirmLogout) {
        AlertDialog(
            onDismissRequest = { confirmLogout = false },
            title = { Text("Ulanishni o'chirasizmi?") },
            text = { Text("Bot serverda ishlashda davom etadi. Qayta ulanish uchun QR kod kerak bo'ladi.") },
            confirmButton = { TextButton(onClick = { confirmLogout = false; vm.disconnect() }) { Text("O'chirish") } },
            dismissButton = { TextButton(onClick = { confirmLogout = false }) { Text("Bekor") } },
        )
    }
}

@Composable
private fun NumberField(label: String, value: String, onChange: (String) -> Unit) {
    OutlinedTextField(
        value = value, onValueChange = { v -> onChange(v.filter { it.isDigit() }.take(4)) },
        label = { Text(label) }, singleLine = true,
        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
        modifier = Modifier.fillMaxWidth(),
    )
}

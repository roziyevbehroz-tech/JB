package uz.behruz.jb

import android.app.Application
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.AndroidViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.launch

class AppViewModel(app: Application) : AndroidViewModel(app) {
    private val prefs = Prefs(app)
    private var api: Api? = null

    var connected by mutableStateOf(false); private set
    var loading by mutableStateOf(false); private set
    var state by mutableStateOf(BotState()); private set
    var contacts by mutableStateOf<List<Contact>>(emptyList()); private set
    var activity by mutableStateOf<List<ActivityItem>>(emptyList()); private set
    /** Ekranda bir marta ko'rsatiladigan xabar (snackbar). */
    var message by mutableStateOf<String?>(null)

    val serverUrl: String get() = prefs.url

    init {
        if (prefs.url.isNotBlank() && prefs.token.isNotBlank()) {
            api = Api(prefs.url, prefs.token)
            connected = true
            refresh()
        }
    }

    private fun launchApi(okMessage: String? = null, block: suspend (Api) -> Unit) {
        val a = api ?: return
        viewModelScope.launch {
            loading = true
            try {
                block(a)
                if (okMessage != null) message = okMessage
            } catch (e: ApiException) {
                message = e.message
            } finally {
                loading = false
            }
        }
    }

    fun connect(url: String, token: String) {
        val candidate = Api(url, token)
        viewModelScope.launch {
            loading = true
            try {
                state = candidate.state()  // ulanishni tekshiramiz
                prefs.url = url.trim()
                prefs.token = token.trim()
                api = candidate
                connected = true
                refresh()
            } catch (e: ApiException) {
                message = e.message
            } finally {
                loading = false
            }
        }
    }

    fun disconnect() {
        prefs.clear()
        api = null
        connected = false
        state = BotState()
        contacts = emptyList()
        activity = emptyList()
    }

    fun refresh() = launchApi { a ->
        state = a.state()
        contacts = a.contacts()
        activity = a.activity()
    }

    fun setMode(mode: String) = launchApi("Rejim: ${modeLabel(mode)}") { a -> state = a.setMode(mode) }

    fun setStatus(text: String, until: Double) =
        launchApi(if (text.isBlank()) "Holat tozalandi" else "Holat saqlandi") { a -> state = a.setStatus(text, until) }

    fun saveAbout(text: String) = launchApi("Saqlandi") { a -> state = a.setAbout(text) }

    fun saveSettings(s: BotSettings) = launchApi("Sozlamalar saqlandi") { a -> state = a.setSettings(s) }

    fun saveContact(c: Contact) = launchApi("${c.name} saqlandi") { a ->
        val saved = a.updateContact(c)
        contacts = contacts.map { if (it.user_id == saved.user_id) saved else it }
    }
}

fun modeLabel(mode: String) = when (mode) {
    "off" -> "O'chiq"
    "draft" -> "Qoralama"
    "auto" -> "Avto"
    else -> mode
}

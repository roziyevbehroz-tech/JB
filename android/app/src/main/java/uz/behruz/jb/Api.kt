package uz.behruz.jb

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.serialization.Serializable
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import java.util.concurrent.TimeUnit

// --- Server API'sidagi ma'lumotlar (jb/api.py bilan bir xil nomlar) ---------
@Serializable
data class Status(val text: String = "", val until: Double = 0.0)

@Serializable
data class BotSettings(
    val takeover_min: Int = 30,
    val max_auto_turns: Int = 4,
    val window_min: Int = 60,
)

@Serializable
data class BotState(
    val mode: String = "off",
    val status: Status = Status(),
    val about: String = "",
    val settings: BotSettings = BotSettings(),
)

@Serializable
data class Contact(
    val user_id: Long,
    val name: String = "",
    val username: String = "",
    val relation: String = "",
    val address: String = "",
    val notes: String = "",
    val auto_reply: Boolean = true,
    val last_seen: Double = 0.0,
)

@Serializable
data class ActivityItem(
    val id: Long,
    val ts: Double,
    val user_id: Long,
    val name: String,
    val level: String,
    val action: String,
    val reason: String = "",
)

class ApiException(message: String) : Exception(message)

/** Server bilan aloqa. Har so'rovda token yuboriladi; faqat HTTPS. */
class Api(baseUrl: String, private val token: String) {
    private val base = baseUrl.trim().trimEnd('/')
    private val json = Json { ignoreUnknownKeys = true; encodeDefaults = true }
    private val client = OkHttpClient.Builder()
        .connectTimeout(15, TimeUnit.SECONDS)
        .readTimeout(20, TimeUnit.SECONDS)
        .build()

    private suspend fun call(method: String, path: String, body: String? = null): String =
        withContext(Dispatchers.IO) {
            val req = Request.Builder()
                .url(base + path)
                .header("Authorization", "Bearer $token")
                .method(method, body?.toRequestBody("application/json".toMediaType()))
                .build()
            try {
                client.newCall(req).execute().use { r ->
                    val text = r.body?.string().orEmpty()
                    if (!r.isSuccessful) {
                        throw ApiException(
                            when (r.code) {
                                401 -> "Token noto'g'ri — qayta ulaning"
                                else -> "Server xatosi ${r.code}: ${text.take(120)}"
                            }
                        )
                    }
                    text
                }
            } catch (e: ApiException) {
                throw e
            } catch (e: Exception) {
                throw ApiException("Serverga ulanib bo'lmadi: ${e.message ?: e.javaClass.simpleName}")
            }
        }

    suspend fun state(): BotState = json.decodeFromString(call("GET", "/api/state"))

    suspend fun setMode(mode: String): BotState =
        json.decodeFromString(call("PUT", "/api/mode", buildJsonObject { put("mode", mode) }.toString()))

    suspend fun setStatus(text: String, until: Double): BotState = json.decodeFromString(
        call("PUT", "/api/status", buildJsonObject { put("text", text); put("until", until) }.toString())
    )

    suspend fun setSettings(s: BotSettings): BotState =
        json.decodeFromString(call("PUT", "/api/settings", json.encodeToString(s)))

    suspend fun setAbout(text: String): BotState =
        json.decodeFromString(call("PUT", "/api/about", buildJsonObject { put("text", text) }.toString()))

    suspend fun contacts(): List<Contact> = json.decodeFromString(call("GET", "/api/contacts"))

    suspend fun updateContact(c: Contact): Contact = json.decodeFromString(
        call("PUT", "/api/contacts/${c.user_id}", buildJsonObject {
            put("relation", c.relation)
            put("address", c.address)
            put("notes", c.notes)
            put("auto_reply", c.auto_reply)
        }.toString())
    )

    suspend fun activity(limit: Int = 50): List<ActivityItem> =
        json.decodeFromString(call("GET", "/api/activity?limit=$limit"))
}

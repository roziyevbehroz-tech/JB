package uz.behruz.jb

import android.content.Context
import androidx.security.crypto.EncryptedSharedPreferences
import androidx.security.crypto.MasterKey

/** Server manzili va token telefonda shifrlangan holda saqlanadi (Android Keystore). */
class Prefs(context: Context) {
    private val sp = EncryptedSharedPreferences.create(
        context,
        "jb_secure",
        MasterKey.Builder(context).setKeyScheme(MasterKey.KeyScheme.AES256_GCM).build(),
        EncryptedSharedPreferences.PrefKeyEncryptionScheme.AES256_SIV,
        EncryptedSharedPreferences.PrefValueEncryptionScheme.AES256_GCM,
    )

    var url: String
        get() = sp.getString("url", "").orEmpty()
        set(v) = sp.edit().putString("url", v).apply()

    var token: String
        get() = sp.getString("token", "").orEmpty()
        set(v) = sp.edit().putString("token", v).apply()

    fun clear() = sp.edit().clear().apply()
}

/** QR kod ichidagi matn: "JB1|https://server|token". */
fun parsePairing(raw: String): Pair<String, String>? {
    val parts = raw.trim().split("|")
    if (parts.size != 3 || parts[0] != "JB1") return null
    val (_, url, token) = parts
    if (!url.startsWith("https://") || token.length < 20) return null
    return url to token
}

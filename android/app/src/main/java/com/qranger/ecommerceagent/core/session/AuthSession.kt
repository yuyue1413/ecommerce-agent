package com.qranger.ecommerceagent.core.session

import android.content.Context

object AuthSession {
    private const val PREFS_NAME = "auth_session"
    private const val KEY_TOKEN = "token"
    private const val KEY_USER_ID = "user_id"
    private const val KEY_ACCOUNT = "account"
    private const val KEY_NICKNAME = "nickname"
    private const val LEGACY_KEY_USERNAME = "username"
    private const val LEGACY_KEY_DISPLAY_NAME = "display_name"

    private lateinit var appContext: Context

    fun init(context: Context) {
        appContext = context.applicationContext
    }

    var token: String?
        get() = prefs().getString(KEY_TOKEN, null)
        private set(value) = prefs().edit().putString(KEY_TOKEN, value).apply()

    val userId: String?
        get() = prefs().getString(KEY_USER_ID, null)

    val account: String?
        get() = prefs().getString(KEY_ACCOUNT, null) ?: prefs().getString(LEGACY_KEY_USERNAME, null)

    val nickname: String?
        get() = prefs().getString(KEY_NICKNAME, null) ?: prefs().getString(LEGACY_KEY_DISPLAY_NAME, null)

    val isLoggedIn: Boolean
        get() = !token.isNullOrBlank()

    val historyIdentityKey: String
        get() = userId?.takeIf { it.isNotBlank() }?.let { "users/$it" } ?: "guest"

    fun save(token: String, user: RemoteUser) {
        prefs().edit()
            .putString(KEY_TOKEN, token)
            .putString(KEY_USER_ID, user.id)
            .putString(KEY_ACCOUNT, user.account)
            .putString(KEY_NICKNAME, user.nickname)
            .remove(LEGACY_KEY_USERNAME)
            .remove(LEGACY_KEY_DISPLAY_NAME)
            .apply()
    }

    fun updateUser(user: RemoteUser) {
        prefs().edit()
            .putString(KEY_USER_ID, user.id)
            .putString(KEY_ACCOUNT, user.account)
            .putString(KEY_NICKNAME, user.nickname)
            .remove(LEGACY_KEY_USERNAME)
            .remove(LEGACY_KEY_DISPLAY_NAME)
            .apply()
    }

    fun clear() {
        prefs().edit().clear().apply()
    }

    private fun prefs() = appContext.getSharedPreferences(PREFS_NAME, Context.MODE_PRIVATE)
}

data class RemoteUser(
    val id: String,
    val account: String,
    val nickname: String?,
)

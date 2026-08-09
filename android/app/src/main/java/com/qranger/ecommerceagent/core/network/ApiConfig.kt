package com.qranger.ecommerceagent.core.network

import com.qranger.ecommerceagent.BuildConfig
import java.net.URI

object ApiConfig {
    const val BASE_URL: String = BuildConfig.API_BASE_URL
    const val CHAT_ATTACHMENT_PUBLIC_BASE_URL: String = BuildConfig.CHAT_ATTACHMENT_PUBLIC_BASE_URL

    val BASE_URL_CANDIDATES: List<String> = (listOf(BASE_URL) + localFallbackBaseUrls(BASE_URL))
        .map { it.trim() }
        .filter { it.isNotEmpty() }
        .map { if (it.endsWith("/")) it else "$it/" }
        .distinct()

    val DOWNLOADABLE_BASE_URL: String = (
        listOf(CHAT_ATTACHMENT_PUBLIC_BASE_URL) + BASE_URL_CANDIDATES
    )
        .map { it.trim() }
        .filter { it.isNotEmpty() }
        .map { if (it.endsWith("/")) it else "$it/" }
        .firstOrNull { !it.isLocalOnlyBaseUrl() }
        ?: BASE_URL.trim().let { if (it.endsWith("/")) it else "$it/" }

    internal fun localFallbackBaseUrls(primaryBaseUrl: String): List<String> =
        if (primaryBaseUrl.contains("127.0.0.1")) {
            listOf(primaryBaseUrl.replace("127.0.0.1", "10.0.2.2"))
        } else {
            emptyList()
        }

    fun externalizeAttachmentUrl(value: String): String {
        val text = value.trim()
        if (text.isBlank()) return text
        if (!text.startsWith("http://") && !text.startsWith("https://")) {
            val base = DOWNLOADABLE_BASE_URL.trimEnd('/')
            return if (text.startsWith("/")) "$base$text" else "$base/$text"
        }
        if (!text.isLocalOnlyBaseUrl()) return text
        if (!text.contains("/api/chat/attachments/")) return text
        return text.replaceOrigin(DOWNLOADABLE_BASE_URL)
    }
}

private fun String.replaceOrigin(baseUrl: String): String {
    return runCatching {
        val source = URI(this)
        val target = URI(baseUrl)
        URI(
            target.scheme,
            target.authority,
            source.path,
            source.query,
            source.fragment,
        ).toString()
    }.getOrDefault(this)
}

private fun String.isLocalOnlyBaseUrl(): Boolean {
    val host = runCatching { URI(this).host.orEmpty().lowercase() }.getOrDefault("")
    if (host.isBlank()) return false
    return host == "localhost" ||
        host == "127.0.0.1" ||
        host == "0.0.0.0" ||
        host == "::1" ||
        host == "10.0.2.2" ||
        host.endsWith(".localhost")
}

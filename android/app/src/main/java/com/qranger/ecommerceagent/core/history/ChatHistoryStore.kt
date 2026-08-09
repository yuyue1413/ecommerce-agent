package com.qranger.ecommerceagent.core.history

import android.content.Context
import java.io.File
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.decodeFromString
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.Json

class ChatHistoryStore(
    private val rootDir: File,
    private val json: Json = Json {
        ignoreUnknownKeys = true
        prettyPrint = true
    },
) {
    fun loadSessions(identityKey: String): List<ChatHistorySessionSummaryDto> {
        val indexFile = identityDir(identityKey).resolve(SESSIONS_FILE)
        if (!indexFile.exists()) return emptyList()
        return runCatching {
            json.decodeFromString<ChatHistoryIndexDto>(indexFile.readText()).sessions
                .sortedByDescending { it.updatedAt }
        }.getOrDefault(emptyList())
    }

    fun loadLatestSession(identityKey: String): ChatHistorySessionDto? {
        val latest = loadSessions(identityKey).firstOrNull() ?: return null
        return loadSession(identityKey = identityKey, localSessionId = latest.localSessionId)
    }

    fun loadSession(identityKey: String, localSessionId: String): ChatHistorySessionDto? {
        val sessionFile = identityDir(identityKey).resolve("session_$localSessionId.json")
        if (!sessionFile.exists()) return null
        return runCatching {
            json.decodeFromString<ChatHistorySessionDto>(sessionFile.readText())
        }.getOrNull()
    }

    fun saveSession(identityKey: String, session: ChatHistorySessionDto) {
        val dir = identityDir(identityKey).apply { mkdirs() }
        dir.resolve("session_${session.localSessionId}.json").writeText(json.encodeToString(session))

        val summaries = loadSessions(identityKey)
            .filterNot { it.localSessionId == session.localSessionId }
            .plus(session.toSummary())
            .sortedByDescending { it.updatedAt }
        dir.resolve(SESSIONS_FILE).writeText(json.encodeToString(ChatHistoryIndexDto(summaries)))
    }

    fun deleteSession(identityKey: String, localSessionId: String): Boolean {
        val dir = identityDir(identityKey)
        val sessionFile = dir.resolve("session_$localSessionId.json")
        val existed = sessionFile.exists()
        if (existed) {
            sessionFile.delete()
        }

        val summaries = loadSessions(identityKey).filterNot { it.localSessionId == localSessionId }
        if (dir.exists()) {
            dir.resolve(SESSIONS_FILE).writeText(json.encodeToString(ChatHistoryIndexDto(summaries)))
        }
        return existed
    }

    private fun identityDir(identityKey: String): File {
        val parts = identityKey.split("/").filter { it.isNotBlank() }
        return parts.fold(rootDir) { dir, part -> dir.resolve(part.safeFileName()) }
    }

    private fun String.safeFileName(): String = replace(Regex("[^A-Za-z0-9._-]"), "_")

    private fun ChatHistorySessionDto.toSummary(): ChatHistorySessionSummaryDto {
        return ChatHistorySessionSummaryDto(
            localSessionId = localSessionId,
            backendSessionId = backendSessionId,
            title = title,
            createdAt = createdAt,
            updatedAt = updatedAt,
        )
    }

    companion object {
        private const val SESSIONS_FILE = "sessions.json"
    }
}

object ChatHistoryStores {
    private lateinit var defaultStore: ChatHistoryStore

    fun init(context: Context) {
        defaultStore = ChatHistoryStore(context.filesDir.resolve("chat_history"))
    }

    fun default(): ChatHistoryStore = defaultStore
}

@Serializable
data class ChatHistoryIndexDto(
    val sessions: List<ChatHistorySessionSummaryDto> = emptyList(),
)

@Serializable
data class ChatHistorySessionSummaryDto(
    @SerialName("local_session_id")
    val localSessionId: String,
    @SerialName("backend_session_id")
    val backendSessionId: String? = null,
    val title: String,
    @SerialName("created_at")
    val createdAt: Long,
    @SerialName("updated_at")
    val updatedAt: Long,
)

@Serializable
data class ChatHistorySessionDto(
    @SerialName("local_session_id")
    val localSessionId: String,
    @SerialName("backend_session_id")
    val backendSessionId: String? = null,
    val title: String,
    @SerialName("created_at")
    val createdAt: Long,
    @SerialName("updated_at")
    val updatedAt: Long,
    val items: List<ChatHistoryItemDto> = emptyList(),
)

@Serializable
data class ChatHistoryItemDto(
    val id: String,
    val type: String,
    val role: String? = null,
    val content: String? = null,
    @SerialName("trace_id")
    val traceId: String? = null,
    val attachments: List<ChatHistoryAttachmentDto> = emptyList(),
    val cards: List<ChatHistoryProductCardDto> = emptyList(),
    val question: String? = null,
    val options: List<String> = emptyList(),
    val columns: List<String> = emptyList(),
    val rows: List<List<String>> = emptyList(),
    val conclusion: String? = null,
    val cart: JsonElement? = null,
)

@Serializable
data class ChatHistoryAttachmentDto(
    val id: String,
    val type: String = "image",
    val url: String,
    @SerialName("mime_type")
    val mimeType: String? = null,
    val source: String? = null,
)

@Serializable
data class ChatHistoryProductCardDto(
    @SerialName("product_id")
    val productId: String,
    val name: String,
    val price: Double,
    @SerialName("image_url")
    val imageUrl: String? = null,
    val reason: String,
    @SerialName("average_rating")
    val averageRating: Double? = null,
    @SerialName("review_count")
    val reviewCount: Int = 0,
    @SerialName("my_rating")
    val myRating: Int? = null,
    val highlights: List<String> = emptyList(),
    val risks: List<String> = emptyList(),
    @SerialName("best_sku")
    val bestSku: ChatHistoryProductCardSkuDto? = null,
    @SerialName("price_range")
    val priceRange: ChatHistoryProductCardPriceRangeDto? = null,
    @SerialName("review_summary")
    val reviewSummary: String? = null,
)

@Serializable
data class ChatHistoryProductCardSkuDto(
    @SerialName("sku_id")
    val skuId: String? = null,
    val properties: Map<String, String> = emptyMap(),
    val price: Double? = null,
    @SerialName("capacity_value")
    val capacityValue: Double? = null,
    @SerialName("capacity_unit")
    val capacityUnit: String? = null,
    @SerialName("unit_price")
    val unitPrice: Double? = null,
    @SerialName("sku_positioning")
    val skuPositioning: String? = null,
    @SerialName("suitable_scene")
    val suitableScene: String? = null,
    @SerialName("is_best_value")
    val isBestValue: Boolean = false,
)

@Serializable
data class ChatHistoryProductCardPriceRangeDto(
    val min: Double? = null,
    val max: Double? = null,
)

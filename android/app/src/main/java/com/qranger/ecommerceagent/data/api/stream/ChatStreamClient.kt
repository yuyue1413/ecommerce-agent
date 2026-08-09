package com.qranger.ecommerceagent.data.api.stream

import com.qranger.ecommerceagent.core.network.ApiConfig
import com.qranger.ecommerceagent.core.network.NetworkModule
import com.qranger.ecommerceagent.data.api.dto.chat.ChatCartUpdateDto
import com.qranger.ecommerceagent.data.api.dto.chat.ChatCardsDto
import com.qranger.ecommerceagent.data.api.dto.chat.ChatClarificationDto
import com.qranger.ecommerceagent.data.api.dto.chat.ChatCompareTableDto
import com.qranger.ecommerceagent.data.api.dto.chat.ChatErrorDto
import com.qranger.ecommerceagent.data.api.dto.chat.ChatMessageDto
import com.qranger.ecommerceagent.data.api.dto.chat.ChatStartDto
import com.qranger.ecommerceagent.data.api.dto.chat.ChatStatusDto
import com.qranger.ecommerceagent.data.api.dto.chat.ChatStreamEnvelopeDto
import com.qranger.ecommerceagent.data.api.dto.chat.ChatStreamEventDto
import com.qranger.ecommerceagent.data.api.dto.chat.ChatStreamRequestDto
import com.qranger.ecommerceagent.data.api.dto.chat.ChatTraceRefDto
import java.io.IOException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.serialization.decodeFromString
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.decodeFromJsonElement
import kotlinx.serialization.json.Json
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody

class ChatStreamClient(
    private val client: OkHttpClient = NetworkModule.okHttpClient,
    private val json: Json = NetworkModule.json,
    private val endpoint: String = ApiConfig.BASE_URL + "api/chat/stream",
) {
    suspend fun streamChat(
        payload: ChatStreamRequestDto,
        onEvent: suspend (ChatStreamEventDto) -> Unit,
    ) = withContext(Dispatchers.IO) {
        val request = Request.Builder()
            .url(endpoint)
            .header("Accept", "text/event-stream")
            .post(json.encodeToString(payload).toRequestBody("application/json".toMediaType()))
            .build()

        client.newCall(request).execute().use { response ->
            if (!response.isSuccessful) {
                val errorBody = response.body?.string().orEmpty()
                throw IOException("Chat stream failed: HTTP ${response.code} ${errorBody.take(300)}")
            }
            val source = response.body?.source() ?: throw IOException("Chat stream body is empty")
            readSseEvents(
                readLine = { source.readUtf8Line() },
                dispatch = { name, data -> dispatchEvent(name, data, onEvent) },
            )
        }
    }

    private suspend fun dispatchEvent(
        eventName: String?,
        data: String,
        onEvent: suspend (ChatStreamEventDto) -> Unit,
    ) {
        if (eventName.isNullOrBlank()) return
        parseChatStreamEvent(eventName, data, json)?.let { onEvent(it) }
    }
}

internal suspend fun readSseEvents(
    readLine: () -> String?,
    dispatch: suspend (eventName: String, data: String) -> Unit,
) {
    var eventName: String? = null
    val dataLines = mutableListOf<String>()
    while (true) {
        val line = readLine() ?: break
        when {
            line.startsWith("event:") -> eventName = line.removePrefix("event:").trim()
            line.startsWith("data:") -> dataLines += line.removePrefix("data:").trim()
            line.isBlank() -> {
                val name = eventName
                if (name != null) {
                    dispatch(name, dataLines.joinToString("\n"))
                }
                eventName = null
                dataLines.clear()
            }
        }
    }
    val name = eventName
    if (name != null) {
        dispatch(name, dataLines.joinToString("\n"))
    }
}

internal fun parseChatStreamEvent(
    eventName: String,
    data: String,
    json: Json,
): ChatStreamEventDto? {
    val envelope = json.decodeFromString<ChatStreamEnvelopeDto>(data)
    val type = envelope.type.ifBlank { eventName }
    return when (type) {
        "start" -> ChatStreamEventDto.Start(json.decodeFromJsonElement<ChatStartDto>(envelope.data))
        "status" -> ChatStreamEventDto.Status(json.decodeFromJsonElement<ChatStatusDto>(envelope.data))
        "message" -> ChatStreamEventDto.Message(json.decodeFromJsonElement<ChatMessageDto>(envelope.data))
        "cards" -> ChatStreamEventDto.Cards(json.decodeFromJsonElement<ChatCardsDto>(envelope.data))
        "clarification" -> ChatStreamEventDto.Clarification(json.decodeFromJsonElement<ChatClarificationDto>(envelope.data))
        "compare_table" -> ChatStreamEventDto.CompareTable(json.decodeFromJsonElement<ChatCompareTableDto>(envelope.data))
        "cart_update" -> ChatStreamEventDto.CartUpdate(json.decodeFromJsonElement<ChatCartUpdateDto>(envelope.data))
        "trace_ref" -> ChatStreamEventDto.TraceRef(json.decodeFromJsonElement<ChatTraceRefDto>(envelope.data))
        "done" -> ChatStreamEventDto.Done
        "error" -> ChatStreamEventDto.Error(json.decodeFromJsonElement<ChatErrorDto>(envelope.data))
        else -> null
    }
}

package com.qranger.ecommerceagent.domain.model

import kotlinx.serialization.json.JsonElement

data class ChatProductCard(
    val productId: String,
    val name: String,
    val price: Double,
    val imageUrl: String?,
    val reason: String,
    val averageRating: Double? = null,
    val reviewCount: Int = 0,
    val myRating: Int? = null,
    val highlights: List<String> = emptyList(),
    val risks: List<String> = emptyList(),
    val bestSku: ChatProductCardSku? = null,
    val priceRange: ChatProductCardPriceRange? = null,
    val reviewSummary: String? = null,
)

data class ChatProductCardSku(
    val skuId: String?,
    val properties: Map<String, String> = emptyMap(),
    val price: Double? = null,
    val capacityValue: Double? = null,
    val capacityUnit: String? = null,
    val unitPrice: Double? = null,
    val skuPositioning: String? = null,
    val suitableScene: String? = null,
    val isBestValue: Boolean = false,
)

data class ChatProductCardPriceRange(
    val min: Double? = null,
    val max: Double? = null,
)

data class ChatAttachment(
    val id: String,
    val type: String = "image",
    val url: String,
    val mimeType: String? = null,
    val width: Int? = null,
    val height: Int? = null,
    val source: String? = null,
)

data class ChatCompareTable(
    val columns: List<String>,
    val rows: List<List<String>>,
    val conclusion: String,
)

data class ChatClarificationGroup(
    val id: String,
    val title: String,
    val options: List<ChatClarificationOption>,
)

data class ChatClarificationOption(
    val id: String,
    val label: String,
    val value: String?,
    val custom: Boolean,
    val optionId: String? = null,
    val filter: Map<String, JsonElement> = emptyMap(),
    val candidateCount: Int? = null,
)

data class ChatClarificationAnswer(
    val groupId: String,
    val optionId: String? = null,
    val value: String? = null,
    val customValue: String? = null,
    val filter: Map<String, JsonElement> = emptyMap(),
)

sealed interface ChatEvent {
    data class Start(val messageId: String, val sessionId: String) : ChatEvent
    data class Status(val stage: String, val text: String) : ChatEvent
    data class Message(val content: String, val mode: String) : ChatEvent
    data class Delta(val content: String) : ChatEvent
    data class ProductCards(val items: List<ChatProductCard>) : ChatEvent
    data class Clarification(
        val question: String,
        val options: List<String>,
        val groups: List<ChatClarificationGroup> = emptyList(),
        val allowCustom: Boolean = false,
    ) : ChatEvent
    data class CompareTable(val table: ChatCompareTable) : ChatEvent
    data class CartUpdate(val message: String, val cart: Cart) : ChatEvent
    data class TraceRef(val traceId: String) : ChatEvent
    data object Done : ChatEvent
    data class Error(val message: String) : ChatEvent
}

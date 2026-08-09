package com.qranger.ecommerceagent.data.api.dto.chat

import com.qranger.ecommerceagent.data.api.dto.cart.CartResponseDto
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonElement

@Serializable
data class ChatStreamRequestDto(
    val message: String,
    @SerialName("session_id")
    val sessionId: String? = null,
    @SerialName("user_id")
    val userId: String = "android-local-user",
    @SerialName("location_city")
    val locationCity: String? = null,
    @SerialName("location_lat")
    val locationLat: Double? = null,
    @SerialName("location_lng")
    val locationLng: Double? = null,
    @SerialName("client_timezone")
    val clientTimezone: String? = null,
    @SerialName("clarification_answer")
    val clarificationAnswer: ClarificationAnswerDto? = null,
    val attachments: List<ChatAttachmentDto> = emptyList(),
)

@Serializable
data class ChatAttachmentDto(
    val id: String,
    val type: String = "image",
    val url: String,
    @SerialName("mime_type")
    val mimeType: String? = null,
    val width: Int? = null,
    val height: Int? = null,
    val source: String? = null,
)

@Serializable
data class ChatStartDto(
    @SerialName("message_id")
    val messageId: String,
    @SerialName("session_id")
    val sessionId: String,
)

@Serializable
data class ChatStatusDto(
    val stage: String,
    val text: String,
)

@Serializable
data class ChatMessageDto(
    val content: String,
    val mode: String = "delta",
)

@Serializable
data class ChatCardsDto(
    val items: List<ProductCardDto> = emptyList(),
)

@Serializable
data class ChatClarificationDto(
    val question: String,
    val options: List<String> = emptyList(),
    val groups: List<ClarificationGroupDto> = emptyList(),
    @SerialName("allow_custom")
    val allowCustom: Boolean = false,
)

@Serializable
data class ClarificationAnswerDto(
    val answers: List<ClarificationAnswerItemDto> = emptyList(),
)

@Serializable
data class ClarificationAnswerItemDto(
    @SerialName("group_id")
    val groupId: String,
    @SerialName("option_id")
    val optionId: String? = null,
    val value: String? = null,
    @SerialName("custom_value")
    val customValue: String? = null,
    val filter: Map<String, JsonElement> = emptyMap(),
)

@Serializable
data class ClarificationGroupDto(
    val id: String,
    val title: String,
    val options: List<ClarificationOptionDto> = emptyList(),
)

@Serializable
data class ClarificationOptionDto(
    val id: String,
    val label: String,
    val value: String? = null,
    val custom: Boolean = false,
    @SerialName("option_id")
    val optionId: String? = null,
    val filter: Map<String, JsonElement> = emptyMap(),
    @SerialName("candidate_count")
    val candidateCount: Int? = null,
)

@Serializable
data class ChatCompareTableDto(
    val columns: List<String> = emptyList(),
    val rows: List<List<String>> = emptyList(),
    val conclusion: String,
)

@Serializable
data class ChatCartUpdateDto(
    val action: String,
    val message: String,
    val cart: CartResponseDto,
)

@Serializable
data class ProductCardDto(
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
    val bestSku: ProductCardBestSkuDto? = null,
    @SerialName("price_range")
    val priceRange: ProductCardPriceRangeDto? = null,
    @SerialName("review_summary")
    val reviewSummary: String? = null,
)

@Serializable
data class ProductCardBestSkuDto(
    @SerialName("sku_id")
    val skuId: String? = null,
    val properties: Map<String, JsonElement> = emptyMap(),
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
data class ProductCardPriceRangeDto(
    val min: Double? = null,
    val max: Double? = null,
)

@Serializable
data class ChatErrorDto(
    val code: String,
    val message: String,
)

@Serializable
data class ChatTraceRefDto(
    @SerialName("trace_id")
    val traceId: String,
)

@Serializable
data class ChatStreamEnvelopeDto(
    val type: String,
    val data: JsonElement,
)

sealed interface ChatStreamEventDto {
    data class Start(val data: ChatStartDto) : ChatStreamEventDto
    data class Status(val data: ChatStatusDto) : ChatStreamEventDto
    data class Message(val data: ChatMessageDto) : ChatStreamEventDto
    data class Cards(val data: ChatCardsDto) : ChatStreamEventDto
    data class Clarification(val data: ChatClarificationDto) : ChatStreamEventDto
    data class CompareTable(val data: ChatCompareTableDto) : ChatStreamEventDto
    data class CartUpdate(val data: ChatCartUpdateDto) : ChatStreamEventDto
    data class TraceRef(val data: ChatTraceRefDto) : ChatStreamEventDto
    data object Done : ChatStreamEventDto
    data class Error(val data: ChatErrorDto) : ChatStreamEventDto
}

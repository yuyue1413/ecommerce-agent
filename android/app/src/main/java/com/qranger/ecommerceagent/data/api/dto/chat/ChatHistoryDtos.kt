package com.qranger.ecommerceagent.data.api.dto.chat

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

@Serializable
data class RemoteChatHistorySessionListDto(
    val sessions: List<RemoteChatHistorySessionSummaryDto> = emptyList(),
)

@Serializable
data class RemoteChatHistorySessionSummaryDto(
    @SerialName("session_id")
    val sessionId: String,
    val title: String,
    @SerialName("created_at")
    val createdAt: String,
    @SerialName("updated_at")
    val updatedAt: String,
    @SerialName("last_message_at")
    val lastMessageAt: String? = null,
)

@Serializable
data class RemoteChatHistorySessionDetailDto(
    @SerialName("session_id")
    val sessionId: String,
    val title: String,
    @SerialName("created_at")
    val createdAt: String,
    @SerialName("updated_at")
    val updatedAt: String,
    @SerialName("last_message_at")
    val lastMessageAt: String? = null,
    val items: List<RemoteChatHistoryItemDto> = emptyList(),
)

@Serializable
data class RemoteChatHistoryItemDto(
    val id: String,
    val type: String,
    val role: String? = null,
    val content: String? = null,
    @SerialName("trace_id")
    val traceId: String? = null,
    val cards: List<RemoteChatHistoryProductCardDto> = emptyList(),
    val question: String? = null,
    val options: List<String> = emptyList(),
    val columns: List<String> = emptyList(),
    val rows: List<List<String>> = emptyList(),
    val conclusion: String? = null,
)

@Serializable
data class RemoteChatHistoryProductCardDto(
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
    val bestSku: RemoteChatHistoryProductCardSkuDto? = null,
    @SerialName("price_range")
    val priceRange: RemoteChatHistoryProductCardPriceRangeDto? = null,
    @SerialName("review_summary")
    val reviewSummary: String? = null,
)

@Serializable
data class RemoteChatHistoryProductCardSkuDto(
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
data class RemoteChatHistoryProductCardPriceRangeDto(
    val min: Double? = null,
    val max: Double? = null,
)

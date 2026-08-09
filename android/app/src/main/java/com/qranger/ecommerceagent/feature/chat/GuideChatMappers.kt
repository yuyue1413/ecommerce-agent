package com.qranger.ecommerceagent.feature.chat

import com.qranger.ecommerceagent.domain.model.ChatAttachment
import kotlinx.serialization.Serializable

internal fun List<PendingChatImage>.toChatAttachments(): List<ChatAttachment> =
    map {
        ChatAttachment(
            id = it.id,
            type = "image",
            url = it.uri,
            source = it.source.name.lowercase(),
        )
    }

internal fun List<ChatAttachment>.toGuideMessageAttachments(): List<GuideMessageAttachment> =
    map {
        GuideMessageAttachment(
            id = it.id,
            type = it.type,
            url = it.url,
            mimeType = it.mimeType,
            source = it.source,
        )
    }

internal fun String.withoutProductCardPlaceholders(): String {
    return replace(Regex("\\[\\[\\s*(?:PRODUCT_CARD|product_card|product|card)\\s*[:=][^\\]]+\\]\\]"), "").trim()
}

internal fun Throwable.chatApiErrorMessage(defaultMessage: String): String {
    val detail = message?.takeIf { it.isNotBlank() }
    return if (detail == null) defaultMessage else "$defaultMessage：$detail"
}

internal fun String.isCheckoutNavigationCommand(): Boolean {
    val text = trim().replace(" ", "")
    if (text.isBlank()) return false
    return listOf("去结算", "去下单", "结算", "下单", "确认订单", "提交订单").any { text.contains(it) }
}

@Serializable
internal data class ChatHistoryCartDto(
    val items: List<ChatHistoryCartItemDto> = emptyList(),
    val totalQuantity: Int = 0,
    val totalAmount: Double = 0.0,
)

@Serializable
internal data class ChatHistoryCartItemDto(
    val id: String,
    val productId: String,
    val skuId: String? = null,
    val name: String,
    val price: Double,
    val imageUrl: String? = null,
    val quantity: Int = 0,
)

package com.qranger.ecommerceagent.feature.chat

import com.qranger.ecommerceagent.core.history.ChatHistorySessionSummaryDto
import com.qranger.ecommerceagent.domain.model.ChatClarificationAnswer
import com.qranger.ecommerceagent.domain.model.ChatClarificationGroup
import com.qranger.ecommerceagent.domain.model.Cart
import com.qranger.ecommerceagent.domain.model.TraceTimeline

data class GuideChatUiState(
    val inputText: String = "",
    val inputMode: ChatInputMode = ChatInputMode.TEXT,
    val pendingImages: List<PendingChatImage> = emptyList(),
    val composerMessage: String? = null,
    val chatItems: List<GuideChatItem> = emptyList(),
    val historySessions: List<ChatHistorySessionSummaryDto> = emptyList(),
    val currentLocalSessionId: String = "",
    val historyRevision: Long = 0,
    val scrollTick: Long = 0,
    val activeAssistantMessageId: String? = null,
    val isSending: Boolean = false,
    val addingProductId: String? = null,
    val cartQuantity: Int = 0,
    val cartFeedbackMessage: String? = null,
    val streamStatusText: String? = null,
    val traceId: String? = null,
    val canShowTrace: Boolean = false,
    val isTraceLoading: Boolean = false,
    val showTraceTimeline: Boolean = false,
    val traceTimeline: TraceTimeline? = null,
    val traceErrorMessage: String? = null,
    val errorMessage: String? = null,
    val pendingClarification: GuidePendingClarification? = null,
    val checkoutNavigationTick: Long = 0,
)

sealed interface GuideChatItem {
    val id: String

    data class Message(
        override val id: String,
        val message: GuideMessage,
    ) : GuideChatItem

    data class ProductCards(
        override val id: String,
        val cards: List<GuideProductCard>,
    ) : GuideChatItem

    data class Clarification(
        override val id: String,
        val question: String,
        val options: List<String>,
        val groups: List<ChatClarificationGroup> = emptyList(),
    ) : GuideChatItem

    data class CompareTable(
        override val id: String,
        val columns: List<String>,
        val rows: List<List<String>>,
        val conclusion: String,
    ) : GuideChatItem

    data class CartSummary(
        override val id: String,
        val cart: Cart,
    ) : GuideChatItem
}

data class GuideMessage(
    val id: String,
    val role: GuideMessageRole,
    val content: String,
    val traceId: String? = null,
    val attachments: List<GuideMessageAttachment> = emptyList(),
)

enum class GuideMessageRole {
    USER,
    ASSISTANT,
}

enum class ChatInputMode {
    TEXT,
    VOICE,
}

enum class PendingChatImageSource {
    CAMERA,
    GALLERY,
}

data class PendingChatImage(
    val id: String,
    val uri: String,
    val source: PendingChatImageSource,
)

data class GuideMessageAttachment(
    val id: String,
    val type: String = "image",
    val url: String,
    val mimeType: String? = null,
    val source: String? = null,
)

data class GuideProductCard(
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
    val bestSku: GuideProductCardSku? = null,
    val priceRange: GuideProductCardPriceRange? = null,
    val reviewSummary: String? = null,
)

data class GuideProductCardSku(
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

data class GuideProductCardPriceRange(
    val min: Double? = null,
    val max: Double? = null,
)

data class GuidePendingClarification(
    val question: String,
    val options: List<String>,
    val groups: List<ChatClarificationGroup> = emptyList(),
)

sealed interface GuideChatIntent {
    data class InputChanged(val value: String) : GuideChatIntent
    data class PendingImageAdded(val uri: String, val source: PendingChatImageSource) : GuideChatIntent
    data class PendingImageRemoved(val imageId: String) : GuideChatIntent
    data class VoiceInputResult(val value: String) : GuideChatIntent
    data class ComposerNoticeShown(val message: String) : GuideChatIntent
    data class ClarificationOptionClicked(val value: String) : GuideChatIntent
    data class ClarificationSubmitted(val answers: List<ChatClarificationAnswer>, val summary: String) : GuideChatIntent
    data class OpenHistorySession(val localSessionId: String) : GuideChatIntent
    data class DeleteHistorySession(val localSessionId: String) : GuideChatIntent
    data class IdentityChanged(val identityKey: String) : GuideChatIntent
    data class AddProductToCartClicked(val productId: String) : GuideChatIntent
    data class OpenTraceTimeline(val traceId: String) : GuideChatIntent
    data object CartFeedbackDismissed : GuideChatIntent
    data object CheckoutNavigationHandled : GuideChatIntent
    data object RefreshIdentity : GuideChatIntent
    data object RefreshHistorySessions : GuideChatIntent
    data object DismissTraceTimeline : GuideChatIntent
    data object ToggleInputMode : GuideChatIntent
    data object CompareFirstTwoProductsClicked : GuideChatIntent
    data object SendClicked : GuideChatIntent
    data object StopGenerationClicked : GuideChatIntent
    data object RetryClicked : GuideChatIntent
    data object NewChatClicked : GuideChatIntent
}

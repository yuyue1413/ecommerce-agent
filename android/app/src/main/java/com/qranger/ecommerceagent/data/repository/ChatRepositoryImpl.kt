package com.qranger.ecommerceagent.data.repository

import android.content.Context
import android.net.Uri
import com.qranger.ecommerceagent.core.network.ApiConfig
import com.qranger.ecommerceagent.data.api.EcommerceApi
import com.qranger.ecommerceagent.data.api.dto.chat.ChatStreamEventDto
import com.qranger.ecommerceagent.data.api.dto.chat.ChatStreamRequestDto
import com.qranger.ecommerceagent.data.api.dto.chat.ChatAttachmentDto
import com.qranger.ecommerceagent.data.api.dto.chat.ClarificationAnswerDto
import com.qranger.ecommerceagent.data.api.dto.chat.ClarificationAnswerItemDto
import com.qranger.ecommerceagent.data.api.dto.chat.ClarificationGroupDto
import com.qranger.ecommerceagent.data.api.dto.chat.ClarificationOptionDto
import com.qranger.ecommerceagent.data.api.dto.chat.ProductCardDto
import com.qranger.ecommerceagent.data.api.dto.chat.ProductCardBestSkuDto
import com.qranger.ecommerceagent.data.api.dto.chat.ProductCardPriceRangeDto
import com.qranger.ecommerceagent.data.api.dto.cart.CartItemDto
import com.qranger.ecommerceagent.data.api.dto.cart.CartResponseDto
import com.qranger.ecommerceagent.data.api.stream.ChatStreamClient
import com.qranger.ecommerceagent.domain.model.Cart
import com.qranger.ecommerceagent.domain.model.CartItem
import com.qranger.ecommerceagent.domain.model.ChatClarificationGroup
import com.qranger.ecommerceagent.domain.model.ChatClarificationAnswer
import com.qranger.ecommerceagent.domain.model.ChatAttachment
import com.qranger.ecommerceagent.domain.model.ChatClarificationOption
import com.qranger.ecommerceagent.domain.model.ChatCompareTable
import com.qranger.ecommerceagent.domain.model.ChatEvent
import com.qranger.ecommerceagent.domain.model.ChatProductCard
import com.qranger.ecommerceagent.domain.model.ChatProductCardPriceRange
import com.qranger.ecommerceagent.domain.model.ChatProductCardSku
import com.qranger.ecommerceagent.domain.repository.ChatRepository
import com.qranger.ecommerceagent.domain.repository.SessionRepository
import java.io.IOException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.jsonPrimitive
import okhttp3.MediaType.Companion.toMediaTypeOrNull
import okhttp3.RequestBody.Companion.toRequestBody

class ChatRepositoryImpl(
    private val chatStreamClient: ChatStreamClient,
    private val api: EcommerceApi,
    private val appContext: Context,
    private val sessionRepository: SessionRepository,
) : ChatRepository {
    override suspend fun uploadAttachments(attachments: List<ChatAttachment>): List<ChatAttachment> {
        if (attachments.isEmpty()) return emptyList()
        return withContext(Dispatchers.IO) {
            attachments.map { attachment ->
                if (attachment.url.isRemoteUrl()) {
                    attachment.copy(url = attachment.url.absoluteApiUrl())
                } else {
                    uploadLocalAttachment(attachment)
                }
            }
        }
    }

    override suspend fun streamChat(
        message: String,
        sessionId: String?,
        clarificationAnswer: List<ChatClarificationAnswer>,
        attachments: List<ChatAttachment>,
        onEvent: (ChatEvent) -> Unit,
    ) {
        withContext(Dispatchers.IO) {
            chatStreamClient.streamChat(
                payload = ChatStreamRequestDto(
                    message = message,
                    sessionId = sessionId,
                    userId = sessionRepository.userId ?: "android-local-user",
                    clarificationAnswer = clarificationAnswer.toDto(),
                    attachments = attachments.toAttachmentDtos(),
                ),
            ) { event ->
                onEvent(event.toDomain())
            }
        }
    }

    private suspend fun uploadLocalAttachment(attachment: ChatAttachment): ChatAttachment {
        val uri = Uri.parse(attachment.url)
        val resolver = appContext.contentResolver
        val bytes = resolver.openInputStream(uri)?.use { it.readBytes() }
            ?: throw IOException("Unable to read selected image.")
        val mimeType = attachment.mimeType
            ?: resolver.getType(uri)
            ?: "image/jpeg"
        val filename = uri.lastPathSegment
            ?.substringAfterLast('/')
            ?.takeIf { it.isNotBlank() }
            ?: "${attachment.id}.${mimeType.substringAfter('/', "jpg")}"
        val uploaded = api.uploadChatAttachment(
            filename = filename,
            userId = sessionRepository.userId ?: "android-local-user",
            body = bytes.toRequestBody(mimeType.toMediaTypeOrNull()),
        )
        return ChatAttachment(
            id = uploaded.id,
            type = uploaded.type,
            url = uploaded.url.absoluteApiUrl(),
            mimeType = uploaded.mimeType ?: mimeType,
            width = uploaded.width,
            height = uploaded.height,
            source = attachment.source ?: uploaded.source,
        )
    }
}

private fun List<ChatAttachment>.toAttachmentDtos(): List<ChatAttachmentDto> =
    map {
        ChatAttachmentDto(
            id = it.id,
            type = it.type,
            url = it.url,
            mimeType = it.mimeType,
            width = it.width,
            height = it.height,
            source = it.source,
        )
    }

private fun ChatStreamEventDto.toDomain(): ChatEvent =
    when (this) {
        is ChatStreamEventDto.Start -> ChatEvent.Start(
            messageId = data.messageId,
            sessionId = data.sessionId,
        )
        is ChatStreamEventDto.Status -> ChatEvent.Status(
            stage = data.stage,
            text = data.text,
        )
        is ChatStreamEventDto.Message -> ChatEvent.Message(
            content = data.content,
            mode = data.mode,
        )
        is ChatStreamEventDto.Cards -> ChatEvent.ProductCards(
            items = data.items.map { it.toDomain() },
        )
        is ChatStreamEventDto.Clarification -> ChatEvent.Clarification(
            question = data.question,
            options = data.options,
            groups = data.groups.map { it.toDomain() },
            allowCustom = data.allowCustom,
        )
        is ChatStreamEventDto.CompareTable -> ChatEvent.CompareTable(
            table = ChatCompareTable(
                columns = data.columns,
                rows = data.rows,
                conclusion = data.conclusion,
            ),
        )
        is ChatStreamEventDto.CartUpdate -> ChatEvent.CartUpdate(
            message = data.message,
            cart = data.cart.toChatCart(),
        )
        ChatStreamEventDto.Done -> ChatEvent.Done
        is ChatStreamEventDto.TraceRef -> ChatEvent.TraceRef(traceId = data.traceId)
        is ChatStreamEventDto.Error -> ChatEvent.Error(message = data.message)
    }

private fun ProductCardDto.toDomain(): ChatProductCard =
    ChatProductCard(
        productId = productId,
        name = name,
        price = price,
        imageUrl = imageUrl,
        reason = reason,
        averageRating = averageRating,
        reviewCount = reviewCount,
        myRating = myRating,
        highlights = highlights,
        risks = risks,
        bestSku = bestSku?.toDomain(),
        priceRange = priceRange?.toDomain(),
        reviewSummary = reviewSummary,
    )

private fun ProductCardBestSkuDto.toDomain(): ChatProductCardSku =
    ChatProductCardSku(
        skuId = skuId,
        properties = properties.mapValues { (_, value) ->
            (value as? JsonPrimitive)?.contentOrNull
                ?: runCatching { value.jsonPrimitive.content }.getOrNull()
                ?: value.toString().trim('"')
        },
        price = price,
        capacityValue = capacityValue,
        capacityUnit = capacityUnit,
        unitPrice = unitPrice,
        skuPositioning = skuPositioning,
        suitableScene = suitableScene,
        isBestValue = isBestValue,
    )

private fun ProductCardPriceRangeDto.toDomain(): ChatProductCardPriceRange =
    ChatProductCardPriceRange(min = min, max = max)

private fun CartResponseDto.toChatCart(): Cart =
    Cart(
        items = items.map { it.toChatCartItem() },
        totalQuantity = totalQuantity,
        totalAmount = totalAmount,
    )

private fun CartItemDto.toChatCartItem(): CartItem =
    CartItem(
        id = id,
        productId = productId,
        skuId = skuId,
        name = name,
        price = price,
        imageUrl = imageUrl,
        quantity = quantity,
    )

private fun List<ChatClarificationAnswer>.toDto(): ClarificationAnswerDto? {
    if (isEmpty()) return null
    return ClarificationAnswerDto(
        answers = map { answer ->
            ClarificationAnswerItemDto(
                groupId = answer.groupId,
                optionId = answer.optionId,
                value = answer.value,
                customValue = answer.customValue,
                filter = answer.filter,
            )
        },
    )
}

private fun ClarificationGroupDto.toDomain(): ChatClarificationGroup =
    ChatClarificationGroup(
        id = id,
        title = title,
        options = options.map { it.toDomain() },
    )

private fun ClarificationOptionDto.toDomain(): ChatClarificationOption =
    ChatClarificationOption(
        id = id,
        label = label,
        value = value,
        custom = custom,
        optionId = optionId,
        filter = filter,
        candidateCount = candidateCount,
    )

private fun String.isRemoteUrl(): Boolean = startsWith("http://") || startsWith("https://")

private fun String.absoluteApiUrl(): String {
    if (isRemoteUrl()) return ApiConfig.externalizeAttachmentUrl(this)
    val base = ApiConfig.BASE_URL.trim().trimEnd('/')
    val path = trim()
    if (path.isBlank()) return path
    val absolute = if (path.startsWith("/")) "$base$path" else "$base/$path"
    return ApiConfig.externalizeAttachmentUrl(absolute)
}

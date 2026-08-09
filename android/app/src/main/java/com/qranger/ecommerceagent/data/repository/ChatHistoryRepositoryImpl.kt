package com.qranger.ecommerceagent.data.repository

import com.qranger.ecommerceagent.core.history.ChatHistoryItemDto
import com.qranger.ecommerceagent.core.history.ChatHistoryProductCardDto
import com.qranger.ecommerceagent.core.history.ChatHistoryProductCardPriceRangeDto
import com.qranger.ecommerceagent.core.history.ChatHistoryProductCardSkuDto
import com.qranger.ecommerceagent.core.history.ChatHistorySessionDto
import com.qranger.ecommerceagent.core.history.ChatHistorySessionSummaryDto
import com.qranger.ecommerceagent.core.history.ChatHistoryStore
import com.qranger.ecommerceagent.data.api.EcommerceApi
import com.qranger.ecommerceagent.data.api.dto.chat.RemoteChatHistoryItemDto
import com.qranger.ecommerceagent.data.api.dto.chat.RemoteChatHistoryProductCardDto
import com.qranger.ecommerceagent.data.api.dto.chat.RemoteChatHistorySessionDetailDto
import com.qranger.ecommerceagent.data.api.dto.chat.RemoteChatHistorySessionSummaryDto
import com.qranger.ecommerceagent.domain.repository.ChatHistoryRepository
import com.qranger.ecommerceagent.domain.repository.SessionRepository
import java.time.OffsetDateTime

class ChatHistoryRepositoryImpl(
    private val api: EcommerceApi,
    private val sessionRepository: SessionRepository,
    private val localStore: ChatHistoryStore,
) : ChatHistoryRepository {
    override suspend fun loadSessions(identityKey: String): List<ChatHistorySessionSummaryDto> {
        return if (sessionRepository.isLoggedIn) {
            api.chatSessions().sessions.map { it.toLocalSummary() }
        } else {
            localStore.loadSessions(identityKey)
        }
    }

    override suspend fun loadLatestSession(identityKey: String): ChatHistorySessionDto? {
        val latest = loadSessions(identityKey).firstOrNull() ?: return null
        return loadSession(identityKey, latest.localSessionId)
    }

    override suspend fun loadSession(identityKey: String, localSessionId: String): ChatHistorySessionDto? {
        return if (sessionRepository.isLoggedIn) {
            runCatching { api.chatSession(localSessionId).toLocalSession() }.getOrNull()
        } else {
            localStore.loadSession(identityKey, localSessionId)
        }
    }

    override suspend fun saveSession(identityKey: String, session: ChatHistorySessionDto) {
        if (sessionRepository.isLoggedIn) {
            return
        }
        localStore.saveSession(identityKey, session)
    }

    override suspend fun deleteSession(identityKey: String, localSessionId: String): Boolean {
        return if (sessionRepository.isLoggedIn) {
            runCatching { api.deleteChatSession(localSessionId) }.isSuccess
        } else {
            localStore.deleteSession(identityKey, localSessionId)
        }
    }
}

private fun RemoteChatHistorySessionSummaryDto.toLocalSummary(): ChatHistorySessionSummaryDto =
    ChatHistorySessionSummaryDto(
        localSessionId = sessionId,
        backendSessionId = sessionId,
        title = title,
        createdAt = parseBackendTime(createdAt),
        updatedAt = parseBackendTime(updatedAt),
    )

private fun RemoteChatHistorySessionDetailDto.toLocalSession(): ChatHistorySessionDto =
    ChatHistorySessionDto(
        localSessionId = sessionId,
        backendSessionId = sessionId,
        title = title,
        createdAt = parseBackendTime(createdAt),
        updatedAt = parseBackendTime(updatedAt),
        items = items.map { it.toLocalItem() },
    )

private fun RemoteChatHistoryItemDto.toLocalItem(): ChatHistoryItemDto =
    ChatHistoryItemDto(
        id = id,
        type = type,
        role = role,
        content = content,
        traceId = traceId,
        cards = cards.map { it.toLocalCard() },
        question = question,
        options = options,
        columns = columns,
        rows = rows,
        conclusion = conclusion,
    )

private fun RemoteChatHistoryProductCardDto.toLocalCard(): ChatHistoryProductCardDto =
    ChatHistoryProductCardDto(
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
        bestSku = bestSku?.let {
            ChatHistoryProductCardSkuDto(
                skuId = it.skuId,
                properties = it.properties,
                price = it.price,
                capacityValue = it.capacityValue,
                capacityUnit = it.capacityUnit,
                unitPrice = it.unitPrice,
                skuPositioning = it.skuPositioning,
                suitableScene = it.suitableScene,
                isBestValue = it.isBestValue,
            )
        },
        priceRange = priceRange?.let { ChatHistoryProductCardPriceRangeDto(min = it.min, max = it.max) },
        reviewSummary = reviewSummary,
    )

private fun parseBackendTime(value: String): Long {
    return runCatching { OffsetDateTime.parse(value).toInstant().toEpochMilli() }
        .getOrDefault(System.currentTimeMillis())
}

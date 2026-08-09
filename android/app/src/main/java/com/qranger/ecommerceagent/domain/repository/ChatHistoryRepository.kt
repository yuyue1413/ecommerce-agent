package com.qranger.ecommerceagent.domain.repository

import com.qranger.ecommerceagent.core.history.ChatHistorySessionDto
import com.qranger.ecommerceagent.core.history.ChatHistorySessionSummaryDto

interface ChatHistoryRepository {
    suspend fun loadSessions(identityKey: String): List<ChatHistorySessionSummaryDto>
    suspend fun loadLatestSession(identityKey: String): ChatHistorySessionDto?
    suspend fun loadSession(identityKey: String, localSessionId: String): ChatHistorySessionDto?
    suspend fun saveSession(identityKey: String, session: ChatHistorySessionDto)
    suspend fun deleteSession(identityKey: String, localSessionId: String): Boolean
}

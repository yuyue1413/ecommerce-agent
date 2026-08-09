package com.qranger.ecommerceagent.domain.repository

import com.qranger.ecommerceagent.domain.model.ChatEvent
import com.qranger.ecommerceagent.domain.model.ChatClarificationAnswer
import com.qranger.ecommerceagent.domain.model.ChatAttachment

interface ChatRepository {
    suspend fun uploadAttachments(attachments: List<ChatAttachment>): List<ChatAttachment> = attachments

    suspend fun streamChat(
        message: String,
        sessionId: String?,
        clarificationAnswer: List<ChatClarificationAnswer> = emptyList(),
        attachments: List<ChatAttachment> = emptyList(),
        onEvent: (ChatEvent) -> Unit,
    )
}

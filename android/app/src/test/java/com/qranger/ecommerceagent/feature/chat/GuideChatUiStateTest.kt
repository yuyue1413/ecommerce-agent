package com.qranger.ecommerceagent.feature.chat

import org.junit.Assert.assertEquals
import org.junit.Test

class GuideChatUiStateTest {
    @Test
    fun uiStateExposesCurrentLocalSessionId() {
        val state = GuideChatUiState(currentLocalSessionId = "local-123")

        assertEquals("local-123", state.currentLocalSessionId)
    }
}

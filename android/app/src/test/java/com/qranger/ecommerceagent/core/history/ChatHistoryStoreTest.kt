package com.qranger.ecommerceagent.core.history

import java.io.File
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class ChatHistoryStoreTest {
    @Test
    fun savesAndLoadsGuestSessionFromGuestFolder() {
        val root = createTempDir(prefix = "chat-history-test")
        val store = ChatHistoryStore(root)
        val session = ChatHistorySessionDto(
            localSessionId = "local-1",
            backendSessionId = "backend-1",
            title = "推荐手机",
            createdAt = 100,
            updatedAt = 200,
            items = listOf(
                ChatHistoryItemDto(
                    id = "m1",
                    type = "message",
                    role = "user",
                    content = "推荐手机",
                ),
            ),
        )

        store.saveSession(identityKey = "guest", session = session)

        assertTrue(File(root, "guest/sessions.json").exists())
        assertTrue(File(root, "guest/session_local-1.json").exists())
        assertEquals(session, store.loadSession(identityKey = "guest", localSessionId = "local-1"))
        assertEquals("推荐手机", store.loadSessions(identityKey = "guest").single().title)
        root.deleteRecursively()
    }

    @Test
    fun userHistoryIsStoredSeparatelyFromGuestHistory() {
        val root = createTempDir(prefix = "chat-history-test")
        val store = ChatHistoryStore(root)

        store.saveSession(identityKey = "guest", session = sampleSession("guest-session", "游客会话"))
        store.saveSession(identityKey = "users/u1", session = sampleSession("user-session", "用户会话"))

        assertEquals("游客会话", store.loadSessions(identityKey = "guest").single().title)
        assertEquals("用户会话", store.loadSessions(identityKey = "users/u1").single().title)
        assertTrue(File(root, "users/u1/session_user-session.json").exists())
        root.deleteRecursively()
    }

    @Test
    fun savesMultipleSessionsWithoutOverwritingOldSession() {
        val root = createTempDir(prefix = "chat-history-test")
        val store = ChatHistoryStore(root)

        store.saveSession(identityKey = "guest", session = sampleSession("local-old", "旧对话", updatedAt = 100))
        store.saveSession(identityKey = "guest", session = sampleSession("local-new", "新对话", updatedAt = 200))

        val sessions = store.loadSessions(identityKey = "guest")
        assertEquals(listOf("local-new", "local-old"), sessions.map { it.localSessionId })
        assertTrue(File(root, "guest/session_local-old.json").exists())
        assertTrue(File(root, "guest/session_local-new.json").exists())
        root.deleteRecursively()
    }

    @Test
    fun deletesSessionSummaryAndSessionFile() {
        val root = createTempDir(prefix = "chat-history-test")
        val store = ChatHistoryStore(root)

        store.saveSession(identityKey = "guest", session = sampleSession("local-1", "对话 1"))
        store.saveSession(identityKey = "guest", session = sampleSession("local-2", "对话 2"))

        assertTrue(store.deleteSession(identityKey = "guest", localSessionId = "local-1"))

        assertEquals(listOf("local-2"), store.loadSessions(identityKey = "guest").map { it.localSessionId })
        assertEquals(null, store.loadSession(identityKey = "guest", localSessionId = "local-1"))
        assertTrue(File(root, "guest/session_local-2.json").exists())
        root.deleteRecursively()
    }

    private fun sampleSession(id: String, title: String, updatedAt: Long = 200): ChatHistorySessionDto {
        return ChatHistorySessionDto(
            localSessionId = id,
            title = title,
            createdAt = 100,
            updatedAt = updatedAt,
            items = emptyList(),
        )
    }
}

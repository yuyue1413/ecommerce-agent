package com.qranger.ecommerceagent.data.api.stream

import com.qranger.ecommerceagent.data.api.dto.chat.ChatStreamEventDto
import kotlinx.coroutines.runBlocking
import kotlinx.serialization.json.Json
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class ChatStreamClientTest {
    private val json = Json { ignoreUnknownKeys = true }

    @Test
    fun parsesClarificationEvent() {
        val event = parseChatStreamEvent(
            eventName = "clarification",
            data = """{"type":"clarification","data":{"question":"你更看重什么？","options":["拍照","续航"]}}""",
            json = json,
        )

        assertTrue(event is ChatStreamEventDto.Clarification)
        val clarification = (event as ChatStreamEventDto.Clarification).data
        assertEquals("你更看重什么？", clarification.question)
        assertEquals(listOf("拍照", "续航"), clarification.options)
    }

    @Test
    fun parsesCompareTableEvent() {
        val event = parseChatStreamEvent(
            eventName = "compare_table",
            data = """{"type":"compare_table","data":{"columns":["维度","商品A","商品B"],"rows":[["价格","199 元","249 元"]],"conclusion":"选商品A。"}}""",
            json = json,
        )

        assertTrue(event is ChatStreamEventDto.CompareTable)
        val table = (event as ChatStreamEventDto.CompareTable).data
        assertEquals(listOf("维度", "商品A", "商品B"), table.columns)
        assertEquals(listOf(listOf("价格", "199 元", "249 元")), table.rows)
        assertEquals("选商品A。", table.conclusion)
    }

    @Test
    fun parsesCartUpdateEvent() {
        val event = parseChatStreamEvent(
            eventName = "cart_update",
            data = """{"type":"cart_update","data":{"action":"add","message":"已加入购物车","cart":{"items":[],"total_quantity":2,"total_amount":199.0}}}""",
            json = json,
        )

        assertTrue(event is ChatStreamEventDto.CartUpdate)
        val update = (event as ChatStreamEventDto.CartUpdate).data
        assertEquals("add", update.action)
        assertEquals("已加入购物车", update.message)
        assertEquals(2, update.cart.totalQuantity)
        assertEquals(199.0, update.cart.totalAmount, 0.01)
    }

    @Test
    fun dispatchesEventsOnBlankLineBeforeStreamEnds() = runBlocking {
        val lines = mutableListOf(
            "event: start",
            """data: {"type":"start","data":{"message_id":"m1","session_id":"s1"}}""",
            "",
            "event: status",
            """data: {"type":"status","data":{"stage":"analyze","text":"正在理解你的需求..."}}""",
            "",
        )
        val dispatched = mutableListOf<String>()

        readSseEvents(
            readLine = {
                if (dispatched.size == 1) {
                    null
                } else {
                    lines.removeFirstOrNull()
                }
            },
            dispatch = { eventName, _ -> dispatched += eventName },
        )

        assertEquals(listOf("start"), dispatched)
    }
}

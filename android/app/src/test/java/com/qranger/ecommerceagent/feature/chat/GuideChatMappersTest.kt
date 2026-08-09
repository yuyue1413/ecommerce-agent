package com.qranger.ecommerceagent.feature.chat

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class GuideChatMappersTest {
    @Test
    fun `pending image mapping keeps attachment identity and source`() {
        val attachment = listOf(
            PendingChatImage(
                id = "image-1",
                uri = "content://chat/image-1",
                source = PendingChatImageSource.CAMERA,
            ),
        ).toChatAttachments().single()

        assertEquals("image-1", attachment.id)
        assertEquals("content://chat/image-1", attachment.url)
        assertEquals("camera", attachment.source)
    }

    @Test
    fun `product placeholders are removed without changing surrounding text`() {
        assertEquals(
            "先看这款  还可以继续对比",
            "先看这款 [[PRODUCT_CARD:p-1]] 还可以继续对比".withoutProductCardPlaceholders(),
        )
    }

    @Test
    fun `checkout commands accept natural variants only`() {
        assertTrue("现在去结算".isCheckoutNavigationCommand())
        assertTrue("确认 订单".isCheckoutNavigationCommand())
        assertFalse("继续挑选商品".isCheckoutNavigationCommand())
    }
}

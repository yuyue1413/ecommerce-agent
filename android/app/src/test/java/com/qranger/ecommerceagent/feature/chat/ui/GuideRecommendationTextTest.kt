package com.qranger.ecommerceagent.feature.chat.ui

import com.qranger.ecommerceagent.feature.chat.GuideProductCard
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class GuideRecommendationTextTest {
    @Test
    fun `intro removes product placeholders and recommendation blocks`() {
        val summary = "先根据你的需求筛选出两款。\n推荐 1：轻薄款\n适合日常通勤。\n[[PRODUCT_CARD:p-1]]"

        assertEquals(
            "先根据你的需求筛选出两款。",
            recommendationIntro(summary, hasPerCardLlmReason = true),
        )
    }

    @Test
    fun `marked recommendation uses llm title and reason`() {
        val result = recommendationTextForCard(
            card = productCard(reason = "默认的商品推荐理由足够完整"),
            index = 0,
            llmSummary = "推荐 1：通勤首选\n轻便耐用，适合每天携带。\n[[PRODUCT_CARD:p-1]]",
        )

        assertEquals("推荐 1：通勤首选", result.title)
        assertEquals("轻便耐用，适合每天携带", result.reason)
        assertTrue(result.fromLlm)
    }

    @Test
    fun `missing llm text falls back to card reason`() {
        val result = recommendationTextForCard(
            card = productCard(reason = "防水耐磨，适合高频通勤使用。"),
            index = 0,
            llmSummary = "",
        )

        assertEquals("推荐 1：North Face", result.title)
        assertEquals("防水耐磨，适合高频通勤使用", result.reason)
        assertFalse(result.fromLlm)
    }

    private fun productCard(reason: String): GuideProductCard = GuideProductCard(
        productId = "p-1",
        name = "North Face 通勤双肩包｜黑色",
        price = 399.0,
        imageUrl = null,
        reason = reason,
    )
}

package com.qranger.ecommerceagent.feature.explore

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class ExploreUiStateTest {
    private val products = listOf(
        ExploreProduct(
            id = "beauty-1",
            name = "Hydrating Serum",
            category = "美妆护肤",
            price = 29.9,
            imageUrl = null,
        ),
        ExploreProduct(
            id = "digital-1",
            name = "Wireless Headphones",
            category = "数码电子",
            price = 199.0,
            imageUrl = null,
        ),
        ExploreProduct(
            id = "food-1",
            name = "零食礼盒",
            category = "食品饮料",
            price = 88.0,
            imageUrl = null,
        ),
    )

    @Test
    fun `search filters loaded products by name`() {
        val state = ExploreUiState(
            products = products,
            searchQuery = "serum",
        )

        assertEquals(listOf("beauty-1"), state.filteredProducts.map { it.id })
    }

    @Test
    fun `search filters loaded products by category`() {
        val state = ExploreUiState(
            products = products,
            searchQuery = "数码",
        )

        assertEquals(listOf("digital-1"), state.filteredProducts.map { it.id })
    }

    @Test
    fun `selected category no longer filters locally because repository returns category products`() {
        val state = ExploreUiState(
            products = products,
            selectedCategory = "美妆护肤",
        )

        assertEquals(listOf("beauty-1", "digital-1", "food-1"), state.filteredProducts.map { it.id })
        assertFalse(state.isCategoryHome)
    }

    @Test
    fun `default state starts at category home`() {
        val state = ExploreUiState()

        assertTrue(state.isCategoryHome)
    }

    @Test
    fun `category module count accepts database category aliases`() {
        val state = ExploreUiState(products = products)

        assertEquals(1, state.categoryProductCount("美妆护肤"))
        assertEquals(1, state.categoryProductCount("数码电子"))
        assertEquals(1, state.categoryProductCount("食品生活"))
    }
}

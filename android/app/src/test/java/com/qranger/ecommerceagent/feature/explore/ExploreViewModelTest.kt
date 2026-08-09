package com.qranger.ecommerceagent.feature.explore

import com.qranger.ecommerceagent.domain.model.Cart
import com.qranger.ecommerceagent.domain.model.ProductDetail
import com.qranger.ecommerceagent.domain.model.ProductSummary
import com.qranger.ecommerceagent.domain.repository.CartRepository
import com.qranger.ecommerceagent.domain.repository.ProductRepository
import com.qranger.ecommerceagent.domain.repository.SessionRepository
import kotlinx.coroutines.Dispatchers
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class ExploreViewModelTest {
    @Test
    fun `starts on category home without loading products`() {
        val productRepository = FakeProductRepository(products)
        val viewModel = ExploreViewModel(
            productRepository = productRepository,
            cartRepository = FakeCartRepository(),
            sessionRepository = FakeSessionRepository(isLoggedIn = true),
            dispatcher = Dispatchers.Unconfined,
        )

        val state = viewModel.uiState.value
        assertTrue(state.isCategoryHome)
        assertEquals(0, state.products.size)
        assertEquals(0, productRepository.listCalls)
    }

    @Test
    fun `category selection reloads products through repository then filters by query`() {
        val viewModel = ExploreViewModel(
            productRepository = FakeProductRepository(products),
            cartRepository = FakeCartRepository(),
            sessionRepository = FakeSessionRepository(isLoggedIn = true),
            dispatcher = Dispatchers.Unconfined,
        )

        viewModel.onCategorySelected("美妆护肤")
        viewModel.onSearchQueryChanged("serum")

        val state = viewModel.uiState.value
        assertFalse(state.isCategoryHome)
        assertEquals(1, state.products.size)
        assertEquals(listOf("beauty-1"), state.filteredProducts.map { it.id })
        assertNull(state.errorMessage)
    }

    @Test
    fun `back to categories clears loaded products`() {
        val viewModel = ExploreViewModel(
            productRepository = FakeProductRepository(products),
            cartRepository = FakeCartRepository(),
            sessionRepository = FakeSessionRepository(isLoggedIn = true),
            dispatcher = Dispatchers.Unconfined,
        )

        viewModel.onCategorySelected("美妆护肤")
        viewModel.showCategoryHome()

        val state = viewModel.uiState.value
        assertTrue(state.isCategoryHome)
        assertEquals(0, state.products.size)
    }

    @Test
    fun `add cart while logged out shows login feedback and skips repository`() {
        val cartRepository = FakeCartRepository()
        val viewModel = ExploreViewModel(
            productRepository = FakeProductRepository(products),
            cartRepository = cartRepository,
            sessionRepository = FakeSessionRepository(isLoggedIn = false),
            dispatcher = Dispatchers.Unconfined,
        )

        viewModel.addProductToCart("beauty-1")

        assertEquals("请先登录后再加入购物车。", viewModel.uiState.value.feedbackMessage)
        assertEquals(0, cartRepository.addCalls)
    }

    private companion object {
        val products = listOf(
            ProductSummary(
                id = "beauty-1",
                name = "Hydrating Serum",
                category = "美妆护肤",
                price = 29.9,
                imageUrl = null,
            ),
            ProductSummary(
                id = "digital-1",
                name = "Wireless Headphones",
                category = "数码电子",
                price = 199.0,
                imageUrl = null,
            ),
        )
    }
}

private class FakeProductRepository(
    private val products: List<ProductSummary>,
) : ProductRepository {
    var listCalls = 0

    override suspend fun listProducts(page: Int, pageSize: Int, category: String?): List<ProductSummary> {
        listCalls += 1
        return if (category == null) products else products.filter { it.category == category }
    }

    override suspend fun getProduct(productId: String): ProductDetail =
        throw UnsupportedOperationException("Product detail is not used in this test.")
}

private class FakeCartRepository : CartRepository {
    var addCalls = 0

    override suspend fun getCart(): Cart = Cart()

    override suspend fun addItem(productId: String, skuId: String?, quantity: Int): Cart {
        addCalls += 1
        return Cart(totalQuantity = quantity, totalAmount = 29.9)
    }

    override suspend fun updateItem(itemId: String, quantity: Int): Cart = Cart()

    override suspend fun deleteItem(itemId: String): Cart = Cart()
}

private class FakeSessionRepository(
    override val isLoggedIn: Boolean,
) : SessionRepository {
    override val userId: String? = if (isLoggedIn) "user-1" else null
    override val account: String? = if (isLoggedIn) "android-dev" else null
    override val nickname: String? = if (isLoggedIn) "Android Dev" else null
    override val historyIdentityKey: String = userId ?: "guest"

    override fun save(token: String, user: com.qranger.ecommerceagent.domain.model.UserProfile) = Unit
    override fun updateUser(user: com.qranger.ecommerceagent.domain.model.UserProfile) = Unit
    override fun clear() = Unit
}

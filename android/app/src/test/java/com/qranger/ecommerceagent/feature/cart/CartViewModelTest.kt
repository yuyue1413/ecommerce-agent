package com.qranger.ecommerceagent.feature.cart

import com.qranger.ecommerceagent.domain.model.Cart
import com.qranger.ecommerceagent.domain.model.CartItem
import com.qranger.ecommerceagent.domain.model.UserProfile
import com.qranger.ecommerceagent.domain.repository.CartRepository
import com.qranger.ecommerceagent.domain.repository.SessionRepository
import kotlinx.coroutines.Dispatchers
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Test

class CartViewModelTest {
    @Test
    fun `refresh loads cart through repository`() {
        val viewModel = CartViewModel(
            cartRepository = FakeCartRepository(initialCart),
            sessionRepository = FakeSessionRepository(isLoggedIn = true),
            dispatcher = Dispatchers.Unconfined,
        )

        viewModel.refresh()

        val state = viewModel.uiState.value
        assertEquals(1, state.items.size)
        assertEquals(2, state.totalQuantity)
        assertEquals(99.8, state.totalAmount, 0.01)
    }

    @Test
    fun `update and delete use repository cart results`() {
        val repository = FakeCartRepository(initialCart)
        val viewModel = CartViewModel(
            cartRepository = repository,
            sessionRepository = FakeSessionRepository(isLoggedIn = true),
            dispatcher = Dispatchers.Unconfined,
        )

        viewModel.changeQuantity("cart-1", 3)
        assertEquals(3, viewModel.uiState.value.totalQuantity)
        assertEquals("cart-1" to 3, repository.lastUpdate)

        viewModel.deleteItem("cart-1")
        assertEquals(0, viewModel.uiState.value.totalQuantity)
        assertEquals("cart-1", repository.lastDeleteId)
    }

    @Test
    fun `refresh while logged out does not call cart repository`() {
        val repository = FakeCartRepository(initialCart)
        val viewModel = CartViewModel(
            cartRepository = repository,
            sessionRepository = FakeSessionRepository(isLoggedIn = false),
            dispatcher = Dispatchers.Unconfined,
        )

        viewModel.refresh()

        assertFalse(viewModel.uiState.value.isLoggedIn)
        assertEquals(0, repository.getCalls)
    }

    private companion object {
        val initialItem = CartItem(
            id = "cart-1",
            productId = "product-1",
            skuId = null,
            name = "测试商品",
            price = 49.9,
            imageUrl = null,
            quantity = 2,
        )
        val initialCart = Cart(items = listOf(initialItem), totalQuantity = 2, totalAmount = 99.8)
    }
}

private class FakeCartRepository(
    private var cart: Cart,
) : CartRepository {
    var getCalls = 0
    var lastUpdate: Pair<String, Int>? = null
    var lastDeleteId: String? = null

    override suspend fun getCart(): Cart {
        getCalls += 1
        return cart
    }

    override suspend fun addItem(productId: String, skuId: String?, quantity: Int): Cart = cart

    override suspend fun updateItem(itemId: String, quantity: Int): Cart {
        lastUpdate = itemId to quantity
        cart = cart.copy(
            items = cart.items.map { if (it.id == itemId) it.copy(quantity = quantity) else it },
            totalQuantity = quantity,
            totalAmount = cart.items.first().price * quantity,
        )
        return cart
    }

    override suspend fun deleteItem(itemId: String): Cart {
        lastDeleteId = itemId
        cart = Cart()
        return cart
    }
}

private class FakeSessionRepository(
    override val isLoggedIn: Boolean,
) : SessionRepository {
    override val userId: String? = if (isLoggedIn) "user-1" else null
    override val account: String? = if (isLoggedIn) "android-dev" else null
    override val nickname: String? = if (isLoggedIn) "Android Dev" else null
    override val historyIdentityKey: String = userId ?: "guest"

    override fun save(token: String, user: UserProfile) = Unit
    override fun updateUser(user: UserProfile) = Unit
    override fun clear() = Unit
}

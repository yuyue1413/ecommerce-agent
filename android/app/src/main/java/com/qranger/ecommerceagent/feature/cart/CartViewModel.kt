package com.qranger.ecommerceagent.feature.cart

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.qranger.ecommerceagent.core.di.AppContainer
import com.qranger.ecommerceagent.data.api.apiErrorMessage
import com.qranger.ecommerceagent.domain.model.Cart
import com.qranger.ecommerceagent.domain.repository.CartRepository
import com.qranger.ecommerceagent.domain.repository.SessionRepository
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

class CartViewModel(
    private val cartRepository: CartRepository = AppContainer.cartRepository,
    private val sessionRepository: SessionRepository = AppContainer.sessionRepository,
    private val dispatcher: CoroutineDispatcher = Dispatchers.Main.immediate,
) : ViewModel() {
    private val _uiState = MutableStateFlow(CartUiState(isLoggedIn = sessionRepository.isLoggedIn))
    val uiState: StateFlow<CartUiState> = _uiState

    fun refresh() {
        if (!sessionRepository.isLoggedIn) {
            _uiState.value = CartUiState(isLoading = false, isLoggedIn = false)
            return
        }
        _uiState.update { it.copy(isLoading = true, isLoggedIn = true, errorMessage = null) }
        viewModelScope.launch(dispatcher) {
            runCatching { cartRepository.getCart() }
                .onSuccess { applyCart(it) }
                .onFailure { throwable ->
                    _uiState.update {
                        it.copy(
                            isLoading = false,
                            errorMessage = throwable.apiErrorMessage("购物车加载失败：${throwable.message.orEmpty()}"),
                        )
                    }
                }
        }
    }

    fun changeQuantity(itemId: String, quantity: Int) {
        if (quantity <= 0) {
            deleteItem(itemId)
            return
        }
        _uiState.update { it.copy(updatingId = itemId, errorMessage = null) }
        viewModelScope.launch(dispatcher) {
            runCatching { cartRepository.updateItem(itemId, quantity) }
                .onSuccess { applyCart(it) }
                .onFailure { throwable ->
                    _uiState.update {
                        it.copy(
                            updatingId = null,
                            errorMessage = throwable.apiErrorMessage("修改数量失败：${throwable.message.orEmpty()}"),
                        )
                    }
                }
        }
    }

    fun deleteItem(itemId: String) {
        _uiState.update { it.copy(deletingId = itemId, errorMessage = null) }
        viewModelScope.launch(dispatcher) {
            runCatching { cartRepository.deleteItem(itemId) }
                .onSuccess { applyCart(it) }
                .onFailure { throwable ->
                    _uiState.update {
                        it.copy(
                            deletingId = null,
                            errorMessage = throwable.apiErrorMessage("删除失败：${throwable.message.orEmpty()}"),
                        )
                    }
                }
        }
    }

    private fun applyCart(cart: Cart) {
        _uiState.value = CartUiState(
            items = cart.items,
            totalQuantity = cart.totalQuantity,
            totalAmount = cart.totalAmount,
            isLoading = false,
            isLoggedIn = true,
        )
    }
}

package com.qranger.ecommerceagent.feature.cart

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.qranger.ecommerceagent.core.di.AppContainer
import com.qranger.ecommerceagent.data.api.apiErrorMessage
import com.qranger.ecommerceagent.domain.model.OrderDetail
import com.qranger.ecommerceagent.domain.repository.AddressRepository
import com.qranger.ecommerceagent.domain.repository.CartRepository
import com.qranger.ecommerceagent.domain.repository.OrderRepository
import com.qranger.ecommerceagent.domain.repository.SessionRepository
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

class CheckoutViewModel(
    private val cartRepository: CartRepository = AppContainer.cartRepository,
    private val addressRepository: AddressRepository = AppContainer.addressRepository,
    private val orderRepository: OrderRepository = AppContainer.orderRepository,
    private val sessionRepository: SessionRepository = AppContainer.sessionRepository,
    private val dispatcher: CoroutineDispatcher = Dispatchers.Main.immediate,
) : ViewModel() {
    private val _uiState = MutableStateFlow(CheckoutUiState(isLoggedIn = sessionRepository.isLoggedIn))
    val uiState: StateFlow<CheckoutUiState> = _uiState

    fun refresh() {
        if (!sessionRepository.isLoggedIn) {
            _uiState.value = CheckoutUiState(isLoading = false, isLoggedIn = false)
            return
        }
        _uiState.update { it.copy(isLoading = true, isLoggedIn = true, errorMessage = null) }
        viewModelScope.launch(dispatcher) {
            runCatching {
                val cart = cartRepository.getCart()
                val addresses = addressRepository.listAddresses()
                cart to addresses
            }.onSuccess { (cart, addresses) ->
                _uiState.update {
                    it.copy(
                        cart = cart,
                        addresses = addresses,
                        selectedAddressId = addresses.firstOrNull { address -> address.isDefault }?.id
                            ?: addresses.firstOrNull()?.id,
                        isLoading = false,
                    )
                }
            }.onFailure { throwable ->
                _uiState.update {
                    it.copy(
                        isLoading = false,
                        errorMessage = throwable.apiErrorMessage("结算信息加载失败"),
                    )
                }
            }
        }
    }

    fun selectAddress(addressId: String) {
        _uiState.update { it.copy(selectedAddressId = addressId) }
    }

    fun submit(onCreated: (OrderDetail) -> Unit) {
        val addressId = _uiState.value.selectedAddressId
        if (addressId.isNullOrBlank()) {
            _uiState.update { it.copy(errorMessage = "请选择收货地址") }
            return
        }
        if (_uiState.value.cart.items.isEmpty()) {
            _uiState.update { it.copy(errorMessage = "购物车为空") }
            return
        }
        _uiState.update { it.copy(isSubmitting = true, errorMessage = null) }
        viewModelScope.launch(dispatcher) {
            runCatching { orderRepository.createOrder(addressId = addressId, clearCart = true) }
                .onSuccess { order ->
                    _uiState.update { it.copy(createdOrder = order, isSubmitting = false) }
                    onCreated(order)
                }
                .onFailure { throwable ->
                    _uiState.update {
                        it.copy(
                            isSubmitting = false,
                            errorMessage = throwable.apiErrorMessage("订单创建失败"),
                        )
                    }
                }
        }
    }
}

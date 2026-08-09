package com.qranger.ecommerceagent.feature.account

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.qranger.ecommerceagent.core.di.AppContainer
import com.qranger.ecommerceagent.data.api.apiErrorMessage
import com.qranger.ecommerceagent.domain.repository.OrderRepository
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

class OrdersViewModel(
    private val orderRepository: OrderRepository = AppContainer.orderRepository,
    private val dispatcher: CoroutineDispatcher = Dispatchers.Main.immediate,
) : ViewModel() {
    private val _uiState = MutableStateFlow(OrdersUiState())
    val uiState: StateFlow<OrdersUiState> = _uiState

    fun refresh() {
        _uiState.update { it.copy(isLoading = true, errorMessage = null) }
        viewModelScope.launch(dispatcher) {
            runCatching { orderRepository.listOrders() }
                .onSuccess { orders ->
                    _uiState.update { it.copy(orders = orders, isLoading = false) }
                }
                .onFailure { throwable ->
                    _uiState.update {
                        it.copy(
                            isLoading = false,
                            errorMessage = throwable.apiErrorMessage("订单加载失败"),
                        )
                    }
                }
        }
    }

    fun loadDetail(orderId: String) {
        _uiState.update { it.copy(isDetailLoading = true, errorMessage = null) }
        viewModelScope.launch(dispatcher) {
            runCatching { orderRepository.getOrder(orderId) }
                .onSuccess { order ->
                    _uiState.update { it.copy(selectedOrder = order, isDetailLoading = false) }
                }
                .onFailure { throwable ->
                    _uiState.update {
                        it.copy(
                            isDetailLoading = false,
                            errorMessage = throwable.apiErrorMessage("订单详情加载失败"),
                        )
                    }
                }
        }
    }
}

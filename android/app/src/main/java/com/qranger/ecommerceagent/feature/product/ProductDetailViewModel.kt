package com.qranger.ecommerceagent.feature.product

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.qranger.ecommerceagent.core.di.AppContainer
import com.qranger.ecommerceagent.domain.repository.CartRepository
import com.qranger.ecommerceagent.domain.repository.ProductRepository
import com.qranger.ecommerceagent.domain.repository.SessionRepository
import java.io.IOException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import retrofit2.HttpException

class ProductDetailViewModel(
    private val productRepository: ProductRepository = AppContainer.productRepository,
    private val cartRepository: CartRepository = AppContainer.cartRepository,
    private val sessionRepository: SessionRepository = AppContainer.sessionRepository,
) : ViewModel() {
    private val _uiState = MutableStateFlow(ProductDetailUiState())
    val uiState: StateFlow<ProductDetailUiState> = _uiState

    fun loadProduct(productId: String) {
        _uiState.update {
            it.copy(
                isLoading = true,
                errorMessage = null,
                expandedFaqIndex = null,
                descriptionExpanded = false,
            )
        }
        viewModelScope.launch {
            runCatching { productRepository.getProduct(productId) }
                .onSuccess { domainProduct ->
                    val product = domainProduct.toUiModel()
                    _uiState.value = ProductDetailUiState(
                        product = product,
                        selectedSkuId = defaultSelectedSkuId(product),
                    )
                }
                .onFailure { throwable ->
                    _uiState.value = ProductDetailUiState(errorMessage = throwable.toUserMessage())
                }
        }
    }

    fun selectSku(skuId: String) {
        _uiState.update { it.copy(selectedSkuId = skuId) }
    }

    fun toggleFaq(index: Int) {
        _uiState.update { state ->
            val next = if (state.expandedFaqIndex == index) null else index
            state.copy(expandedFaqIndex = next)
        }
    }

    fun toggleDescriptionExpanded() {
        _uiState.update { it.copy(descriptionExpanded = !it.descriptionExpanded) }
    }

    fun addToCart() {
        val state = _uiState.value
        val product = state.product ?: return
        if (!sessionRepository.isLoggedIn) {
            _uiState.update { it.copy(cartMessage = MESSAGE_LOGIN_REQUIRED) }
            return
        }
        _uiState.update { it.copy(isAddingToCart = true, cartMessage = null) }
        viewModelScope.launch {
            runCatching {
                cartRepository.addItem(
                    productId = product.id,
                    skuId = state.selectedSkuId,
                    quantity = 1,
                )
            }.onSuccess {
                _uiState.update { it.copy(isAddingToCart = false, cartMessage = MESSAGE_CART_ADDED) }
            }.onFailure { throwable ->
                _uiState.update { it.copy(isAddingToCart = false, cartMessage = throwable.toCartMessage()) }
            }
        }
    }

    private fun Throwable.toUserMessage(): String {
        return when (this) {
            is HttpException -> if (code() == 404) MESSAGE_PRODUCT_NOT_FOUND else MESSAGE_PRODUCT_REQUEST_FAILED
            is IOException -> MESSAGE_NETWORK_FAILED
            else -> MESSAGE_PRODUCT_LOAD_FAILED
        }
    }

    private fun Throwable.toCartMessage(): String {
        return when (this) {
            is HttpException -> if (code() == 401) MESSAGE_LOGIN_EXPIRED else MESSAGE_ADD_CART_FAILED
            is IOException -> MESSAGE_NETWORK_FAILED
            else -> MESSAGE_ADD_CART_FAILED
        }
    }

    private companion object {
        private const val MESSAGE_LOGIN_REQUIRED = "\u8bf7\u5148\u767b\u5f55\u540e\u518d\u52a0\u5165\u8d2d\u7269\u8f66"
        private const val MESSAGE_CART_ADDED = "\u5df2\u52a0\u5165\u8d2d\u7269\u8f66"
        private const val MESSAGE_PRODUCT_NOT_FOUND = "\u5546\u54c1\u4e0d\u5b58\u5728"
        private const val MESSAGE_PRODUCT_REQUEST_FAILED = "\u5546\u54c1\u8bf7\u6c42\u5931\u8d25\uff0c\u8bf7\u7a0d\u540e\u91cd\u8bd5"
        private const val MESSAGE_NETWORK_FAILED = "\u7f51\u7edc\u8fde\u63a5\u5931\u8d25\uff0c\u8bf7\u68c0\u67e5\u540e\u7aef\u670d\u52a1\u662f\u5426\u5df2\u542f\u52a8"
        private const val MESSAGE_PRODUCT_LOAD_FAILED = "\u5546\u54c1\u52a0\u8f7d\u5931\u8d25\uff0c\u8bf7\u7a0d\u540e\u91cd\u8bd5"
        private const val MESSAGE_LOGIN_EXPIRED = "\u767b\u5f55\u5df2\u5931\u6548\uff0c\u8bf7\u91cd\u65b0\u767b\u5f55"
        private const val MESSAGE_ADD_CART_FAILED = "\u52a0\u5165\u8d2d\u7269\u8f66\u5931\u8d25"
    }
}

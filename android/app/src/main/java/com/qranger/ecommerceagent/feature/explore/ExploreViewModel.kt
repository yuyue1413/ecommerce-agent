package com.qranger.ecommerceagent.feature.explore

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.qranger.ecommerceagent.core.di.AppContainer
import com.qranger.ecommerceagent.domain.model.ProductSummary
import com.qranger.ecommerceagent.domain.repository.CartRepository
import com.qranger.ecommerceagent.domain.repository.ProductRepository
import com.qranger.ecommerceagent.domain.repository.SessionRepository
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

class ExploreViewModel(
    private val productRepository: ProductRepository = AppContainer.productRepository,
    private val cartRepository: CartRepository = AppContainer.cartRepository,
    private val sessionRepository: SessionRepository = AppContainer.sessionRepository,
    private val dispatcher: CoroutineDispatcher = Dispatchers.Main.immediate,
) : ViewModel() {
    private val _uiState = MutableStateFlow(ExploreUiState())
    val uiState: StateFlow<ExploreUiState> = _uiState

    fun loadProducts() {
        val category = _uiState.value.selectedCategory
        if (category == CATEGORY_ALL) {
            _uiState.update { it.copy(isLoading = false, errorMessage = null, products = emptyList()) }
            return
        }
        loadProductsForCategory(category)
    }

    private fun loadProductsForCategory(category: String) {
        _uiState.update { it.copy(isLoading = true, errorMessage = null) }
        viewModelScope.launch(dispatcher) {
            runCatching {
                productRepository.listProducts(
                    page = 1,
                    pageSize = 100,
                    category = category.takeUnless { it == CATEGORY_ALL },
                )
            }
                .onSuccess { products ->
                    _uiState.update {
                        it.copy(
                            products = products.map { item -> item.toExploreProduct() },
                            isLoading = false,
                            errorMessage = null,
                        )
                    }
                }
                .onFailure { throwable ->
                    _uiState.update {
                        it.copy(
                            isLoading = false,
                            errorMessage = throwable.exploreErrorMessage("商品加载失败"),
                        )
                    }
                }
        }
    }

    fun onSearchQueryChanged(value: String) {
        _uiState.update { it.copy(searchQuery = value) }
    }

    fun onCategorySelected(category: String) {
        _uiState.update {
            it.copy(
                selectedCategory = category,
                searchQuery = "",
                products = emptyList(),
                feedbackMessage = null,
            )
        }
        loadProductsForCategory(category)
    }

    fun showCategoryHome() {
        _uiState.update {
            it.copy(
                products = emptyList(),
                searchQuery = "",
                selectedCategory = CATEGORY_ALL,
                isLoading = false,
                errorMessage = null,
                feedbackMessage = null,
            )
        }
    }

    fun dismissFeedback() {
        _uiState.update { it.copy(feedbackMessage = null) }
    }

    fun addProductToCart(productId: String) {
        if (_uiState.value.addingProductId != null) return
        if (!sessionRepository.isLoggedIn) {
            _uiState.update { it.copy(feedbackMessage = "请先登录后再加入购物车。") }
            return
        }
        _uiState.update { it.copy(addingProductId = productId, feedbackMessage = null) }
        viewModelScope.launch(dispatcher) {
            runCatching {
                cartRepository.addItem(productId = productId, quantity = 1)
            }.onSuccess {
                _uiState.update { state ->
                    state.copy(addingProductId = null, feedbackMessage = "已加入购物车")
                }
            }.onFailure { throwable ->
                _uiState.update { state ->
                    state.copy(
                        addingProductId = null,
                        feedbackMessage = throwable.exploreErrorMessage("加入购物车失败"),
                    )
                }
            }
        }
    }
}

private fun ProductSummary.toExploreProduct(): ExploreProduct =
    ExploreProduct(
        id = id,
        name = name,
        category = category,
        price = price,
        imageUrl = imageUrl,
        averageRating = averageRating,
        reviewCount = reviewCount,
    )

private fun Throwable.exploreErrorMessage(defaultMessage: String): String {
    val detail = message?.takeIf { it.isNotBlank() }
    return if (detail == null) defaultMessage else "$defaultMessage：$detail"
}

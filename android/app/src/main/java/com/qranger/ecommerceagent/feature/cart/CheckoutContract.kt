package com.qranger.ecommerceagent.feature.cart

import com.qranger.ecommerceagent.domain.model.Cart
import com.qranger.ecommerceagent.domain.model.OrderDetail
import com.qranger.ecommerceagent.domain.model.UserAddress

data class CheckoutUiState(
    val cart: Cart = Cart(),
    val addresses: List<UserAddress> = emptyList(),
    val selectedAddressId: String? = null,
    val createdOrder: OrderDetail? = null,
    val isLoading: Boolean = true,
    val isSubmitting: Boolean = false,
    val isLoggedIn: Boolean = false,
    val errorMessage: String? = null,
) {
    val selectedAddress: UserAddress?
        get() = addresses.firstOrNull { it.id == selectedAddressId }

    val canSubmit: Boolean
        get() = isLoggedIn && cart.items.isNotEmpty() && selectedAddressId != null && !isLoading && !isSubmitting
}

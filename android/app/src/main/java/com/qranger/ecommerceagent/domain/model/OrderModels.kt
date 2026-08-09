package com.qranger.ecommerceagent.domain.model

data class AddressInput(
    val receiverName: String,
    val phone: String,
    val provinceCode: String,
    val cityCode: String,
    val districtCode: String,
    val streetCode: String,
    val detail: String,
    val isDefault: Boolean = false,
)

data class AddressRegion(
    val code: String,
    val parentCode: String?,
    val level: String,
    val name: String,
)

data class UserAddress(
    val id: String,
    val receiverName: String,
    val phone: String,
    val provinceCode: String,
    val province: String,
    val cityCode: String,
    val city: String,
    val districtCode: String,
    val district: String,
    val streetCode: String,
    val street: String,
    val detail: String,
    val isDefault: Boolean,
) {
    val fullAddress: String
        get() = listOf(province, city, district, street, detail)
            .filter { it.isNotBlank() }
            .joinToString(" ")
}

data class OrderAddressSnapshot(
    val receiverName: String? = null,
    val phone: String? = null,
    val provinceCode: String? = null,
    val province: String? = null,
    val cityCode: String? = null,
    val city: String? = null,
    val districtCode: String? = null,
    val district: String? = null,
    val streetCode: String? = null,
    val street: String? = null,
    val detail: String? = null,
) {
    val fullAddress: String
        get() = listOf(province, city, district, street, detail)
            .mapNotNull { it?.takeIf(String::isNotBlank) }
            .joinToString(" ")
}

data class OrderItem(
    val id: String,
    val productId: String,
    val productName: String,
    val imageUrl: String?,
    val unitPrice: Double,
    val quantity: Int,
    val lineAmount: Double,
)

data class OrderDetail(
    val id: String,
    val status: String,
    val totalQuantity: Int,
    val totalAmount: Double,
    val address: OrderAddressSnapshot,
    val items: List<OrderItem> = emptyList(),
    val createdAt: String? = null,
    val updatedAt: String? = null,
) {
    val itemSummary: String
        get() = items.take(2).joinToString("、") { it.productName }.ifBlank { "未提供" }
}

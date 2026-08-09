package com.qranger.ecommerceagent.feature.product

data class ProductDetailUiState(
    val isLoading: Boolean = false,
    val product: ProductDetailUiModel? = null,
    val selectedSkuId: String? = null,
    val expandedFaqIndex: Int? = null,
    val descriptionExpanded: Boolean = false,
    val errorMessage: String? = null,
    val cartMessage: String? = null,
    val isAddingToCart: Boolean = false,
) {
    val displayPrice: Double?
        get() {
            val product = product ?: return null
            val sku = product.skus.find { it.skuId == selectedSkuId }
            return sku?.price ?: product.price
        }
}

data class ProductDetailUiModel(
    val id: String,
    val name: String,
    val brand: String?,
    val category: String,
    val subCategory: String?,
    val price: Double,
    val imageUrl: String?,
    val description: String,
    val skus: List<SkuUiModel>,
    val faqs: List<FaqUiModel>,
    val reviews: List<ReviewUiModel>,
    val reviewSummary: ReviewSummaryUiModel?,
)

data class SkuUiModel(
    val skuId: String,
    val label: String,
    val price: Double,
)

data class FaqUiModel(
    val question: String,
    val answer: String,
)

data class ReviewUiModel(
    val nickname: String,
    val rating: Int,
    val content: String,
)

data class ReviewSummaryUiModel(
    val averageRating: Double,
    val count: Int,
)

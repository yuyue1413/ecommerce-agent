package com.qranger.ecommerceagent.domain.model

data class ProductSummary(
    val id: String,
    val name: String,
    val category: String,
    val price: Double,
    val imageUrl: String?,
    val averageRating: Double? = null,
    val reviewCount: Int = 0,
    val myRating: Int? = null,
)

data class ProductDetail(
    val id: String,
    val name: String,
    val brand: String?,
    val category: String,
    val subCategory: String?,
    val price: Double,
    val imageUrl: String?,
    val description: String,
    val skus: List<ProductSku>,
    val faqs: List<ProductFaq>,
    val reviews: List<ProductReview>,
    val reviewSummary: ProductReviewSummary?,
    val myRating: Int? = null,
)

data class ProductSku(
    val skuId: String,
    val label: String,
    val price: Double,
)

data class ProductFaq(
    val question: String,
    val answer: String,
)

data class ProductReview(
    val nickname: String,
    val rating: Int,
    val content: String,
)

data class ProductReviewSummary(
    val averageRating: Double,
    val count: Int,
)

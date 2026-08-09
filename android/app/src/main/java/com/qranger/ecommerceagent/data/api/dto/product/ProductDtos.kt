package com.qranger.ecommerceagent.data.api.dto.product

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonObject

@Serializable
data class ProductSummaryDto(
    val id: String,
    val name: String,
    val category: String,
    val price: Double,
    @SerialName("image_url")
    val imageUrl: String? = null,
    @SerialName("average_rating")
    val averageRating: Double? = null,
    @SerialName("review_count")
    val reviewCount: Int = 0,
    @SerialName("my_rating")
    val myRating: Int? = null,
)

@Serializable
data class ProductListResponseDto(
    val items: List<ProductSummaryDto> = emptyList(),
    val total: Int = 0,
    val page: Int = 1,
    @SerialName("page_size")
    val pageSize: Int = 20,
)

@Serializable
data class ProductDetailResponseDto(
    val id: String,
    val name: String,
    val category: String,
    val price: Double,
    @SerialName("image_url")
    val imageUrl: String? = null,
    @SerialName("average_rating")
    val averageRating: Double? = null,
    @SerialName("review_count")
    val reviewCount: Int = 0,
    @SerialName("my_rating")
    val myRating: Int? = null,
    val description: String? = null,
    val faqs: List<ProductFaqDto> = emptyList(),
    val reviews: List<ProductReviewDto> = emptyList(),
    val attributes: JsonObject? = null,
)

@Serializable
data class ProductFaqDto(
    val question: String,
    val answer: String,
)

@Serializable
data class ProductReviewDto(
    val nickname: String = "匿名用户",
    val rating: Int,
    val content: String? = null,
)

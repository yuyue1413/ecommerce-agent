package com.qranger.ecommerceagent.data.repository

import com.qranger.ecommerceagent.data.api.EcommerceApi
import com.qranger.ecommerceagent.data.api.dto.product.ProductFaqDto
import com.qranger.ecommerceagent.data.api.dto.product.ProductDetailResponseDto
import com.qranger.ecommerceagent.data.api.dto.product.ProductReviewDto
import com.qranger.ecommerceagent.data.api.dto.product.ProductSummaryDto
import com.qranger.ecommerceagent.domain.model.ProductDetail
import com.qranger.ecommerceagent.domain.model.ProductFaq
import com.qranger.ecommerceagent.domain.model.ProductReview
import com.qranger.ecommerceagent.domain.model.ProductReviewSummary
import com.qranger.ecommerceagent.domain.model.ProductSku
import com.qranger.ecommerceagent.domain.model.ProductSummary
import com.qranger.ecommerceagent.domain.repository.ProductRepository
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.doubleOrNull
import kotlinx.serialization.json.intOrNull

class ProductRepositoryImpl(
    private val api: EcommerceApi,
) : ProductRepository {
    override suspend fun listProducts(page: Int, pageSize: Int, category: String?): List<ProductSummary> =
        api.products(page = page, pageSize = pageSize, category = category).items.map { it.toDomain() }

    override suspend fun getProduct(productId: String): ProductDetail =
        api.productDetail(productId).toDomain()
}

private fun ProductSummaryDto.toDomain(): ProductSummary =
    ProductSummary(
        id = id,
        name = name,
        category = category,
        price = price,
        imageUrl = imageUrl,
        averageRating = averageRating,
        reviewCount = reviewCount,
        myRating = myRating,
    )

private fun ProductDetailResponseDto.toDomain(): ProductDetail {
    val attrs = attributes
    val brand = attrs.stringOrNull("brand")
    val subCategory = attrs.stringOrNull("sub_category")
    val skus = attrs.parseSkus()
    val rag = attrs?.get("rag_knowledge").jsonObjectOrNull
    val faqs = this.faqs.map { it.toDomain() }.takeIf { it.isNotEmpty() } ?: rag.parseFaqs()
    val reviews = this.reviews.map { it.toDomain() }.takeIf { it.isNotEmpty() } ?: rag.parseReviews()
    val reviewSummary = averageRating?.let {
        ProductReviewSummary(averageRating = it, count = reviewCount)
    } ?: reviews.toReviewSummary()

    return ProductDetail(
        id = id,
        name = name,
        brand = brand,
        category = category,
        subCategory = subCategory,
        price = price,
        imageUrl = imageUrl,
        description = description.orEmpty(),
        skus = skus,
        faqs = faqs,
        reviews = reviews,
        reviewSummary = reviewSummary,
        myRating = myRating,
    )
}

private fun ProductFaqDto.toDomain(): ProductFaq =
    ProductFaq(
        question = question,
        answer = answer,
    )

private fun ProductReviewDto.toDomain(): ProductReview =
    ProductReview(
        nickname = nickname.ifBlank { LABEL_USER },
        rating = rating.coerceIn(1, 5),
        content = content.orEmpty(),
    )

private fun JsonObject?.stringOrNull(key: String): String? {
    return this?.get(key)
        .jsonPrimitiveOrNull
        ?.contentOrNull
        ?.takeIf { it.isNotBlank() }
}

private fun JsonObject?.parseSkus(): List<ProductSku> {
    val array = this?.get("skus").jsonArrayOrNull ?: return emptyList()
    return array.mapNotNull { element ->
        val obj = element.jsonObjectOrNull ?: return@mapNotNull null
        val skuId = obj["sku_id"].jsonPrimitiveOrNull?.contentOrNull ?: return@mapNotNull null
        val price = obj["price"].jsonPrimitiveOrNull?.doubleOrNull ?: return@mapNotNull null
        val label = obj["properties"]
            .jsonObjectOrNull
            ?.values
            ?.firstOrNull()
            .jsonPrimitiveOrNull
            ?.contentOrNull
            ?: skuId
        ProductSku(skuId = skuId, label = label, price = price)
    }
}

private fun JsonObject?.parseFaqs(): List<ProductFaq> {
    val array = this?.get("official_faq").jsonArrayOrNull ?: return emptyList()
    return array.mapIndexedNotNull { index, element ->
        val obj = element.jsonObjectOrNull
        if (obj != null) {
            val question = obj["question"].jsonPrimitiveOrNull?.contentOrNull ?: return@mapIndexedNotNull null
            val answer = obj["answer"].jsonPrimitiveOrNull?.contentOrNull ?: return@mapIndexedNotNull null
            return@mapIndexedNotNull ProductFaq(question = question, answer = answer)
        }

        val text = element.jsonPrimitiveOrNull
            ?.contentOrNull
            ?.takeIf { it.isNotBlank() }
            ?: return@mapIndexedNotNull null
        val question = text.valueAfterLabel(LABEL_QUESTION)
            ?.lineSequence()
            ?.firstOrNull()
            ?.trim()
        val answer = text.valueAfterLabel(LABEL_ANSWER)

        ProductFaq(
            question = question ?: "$LABEL_FAQ ${index + 1}",
            answer = answer ?: text,
        )
    }
}

private fun JsonObject?.parseReviews(): List<ProductReview> {
    val array = this?.get("user_reviews").jsonArrayOrNull ?: return emptyList()
    return array.mapNotNull { element ->
        val obj = element.jsonObjectOrNull
        if (obj != null) {
            val nickname = obj["nickname"].jsonPrimitiveOrNull?.contentOrNull ?: return@mapNotNull null
            val rating = obj["rating"].jsonPrimitiveOrNull?.intOrNull ?: return@mapNotNull null
            val content = obj["content"].jsonPrimitiveOrNull?.contentOrNull ?: return@mapNotNull null
            return@mapNotNull ProductReview(
                nickname = nickname,
                rating = rating.coerceIn(1, 5),
                content = content,
            )
        }

        val text = element.jsonPrimitiveOrNull
            ?.contentOrNull
            ?.takeIf { it.isNotBlank() }
            ?: return@mapNotNull null
        val content = text.valueAfterLabel(LABEL_USER_REVIEW) ?: text
        val rating = Regex("(\\d)\\s*$LABEL_SCORE")
            .find(text)
            ?.groupValues
            ?.getOrNull(1)
            ?.toIntOrNull()
            ?.coerceIn(1, 5)
            ?: return@mapNotNull null

        ProductReview(
            nickname = LABEL_USER,
            rating = rating,
            content = content,
        )
    }
}

private fun List<ProductReview>.toReviewSummary(): ProductReviewSummary? {
    if (isEmpty()) return null
    val average = sumOf { it.rating }.toDouble() / size
    return ProductReviewSummary(averageRating = average, count = size)
}

private fun String.valueAfterLabel(label: String): String? {
    val prefixes = listOf("$label:", "$label\uff1a")
    val lines = lineSequence().toList()
    val index = lines.indexOfFirst { line ->
        val trimmed = line.trimStart()
        prefixes.any { trimmed.startsWith(it) }
    }
    if (index < 0) return null

    val firstLine = lines[index].trimStart()
    val firstValue = prefixes.fold(firstLine) { value, prefix ->
        if (value.startsWith(prefix)) value.removePrefix(prefix).trim() else value
    }
    val nextLabelIndex = lines
        .drop(index + 1)
        .indexOfFirst { it.trimStart().contains('\uff1a') || it.trimStart().contains(':') }
        .takeIf { it >= 0 }
        ?.plus(index + 1)
        ?: lines.size
    val continuation = lines.subList(index + 1, nextLabelIndex).joinToString("\n").trim()

    return listOf(firstValue, continuation)
        .filter { it.isNotBlank() }
        .joinToString("\n")
        .trim()
        .takeIf { it.isNotBlank() }
}

private val JsonElement?.jsonObjectOrNull: JsonObject?
    get() = this as? JsonObject

private val JsonElement?.jsonArrayOrNull: JsonArray?
    get() = this as? JsonArray

private val JsonElement?.jsonPrimitiveOrNull: JsonPrimitive?
    get() = this as? JsonPrimitive

private const val LABEL_QUESTION = "\u95ee\u9898"
private const val LABEL_ANSWER = "\u56de\u7b54"
private const val LABEL_FAQ = "\u5e38\u89c1\u95ee\u9898"
private const val LABEL_USER_REVIEW = "\u7528\u6237\u8bc4\u4ef7"
private const val LABEL_USER = "\u7528\u6237"
private const val LABEL_SCORE = "\u5206"

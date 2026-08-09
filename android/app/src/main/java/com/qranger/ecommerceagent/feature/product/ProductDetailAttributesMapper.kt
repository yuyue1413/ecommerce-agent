package com.qranger.ecommerceagent.feature.product

import com.qranger.ecommerceagent.domain.model.ProductDetail

fun ProductDetail.toUiModel(): ProductDetailUiModel =
    ProductDetailUiModel(
        id = id,
        name = name,
        brand = brand,
        category = category,
        subCategory = subCategory,
        price = price,
        imageUrl = imageUrl,
        description = description,
        skus = skus.map {
            SkuUiModel(
                skuId = it.skuId,
                label = it.label,
                price = it.price,
            )
        },
        faqs = faqs.map {
            FaqUiModel(
                question = it.question,
                answer = it.answer,
            )
        },
        reviews = reviews.map {
            ReviewUiModel(
                nickname = it.nickname,
                rating = it.rating,
                content = it.content,
            )
        },
        reviewSummary = reviewSummary?.let {
            ReviewSummaryUiModel(
                averageRating = it.averageRating,
                count = it.count,
            )
        },
    )

fun defaultSelectedSkuId(product: ProductDetailUiModel): String? =
    product.skus.firstOrNull()?.skuId

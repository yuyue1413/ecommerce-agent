package com.qranger.ecommerceagent.core.network

import java.net.URLEncoder

fun productImageProxyUrl(productId: String?): String? {
    val cleanProductId = productId?.trim()?.takeIf { it.isNotEmpty() } ?: return null
    val baseUrl = ApiConfig.BASE_URL.trim().trimEnd('/')
    if (baseUrl.isEmpty()) return null
    val encodedProductId = URLEncoder.encode(cleanProductId, Charsets.UTF_8.name())
    return "$baseUrl/api/products/$encodedProductId/image"
}

package com.qranger.ecommerceagent.domain.repository

import com.qranger.ecommerceagent.domain.model.ProductDetail
import com.qranger.ecommerceagent.domain.model.ProductSummary

interface ProductRepository {
    suspend fun listProducts(page: Int = 1, pageSize: Int = 100, category: String? = null): List<ProductSummary>
    suspend fun getProduct(productId: String): ProductDetail
}

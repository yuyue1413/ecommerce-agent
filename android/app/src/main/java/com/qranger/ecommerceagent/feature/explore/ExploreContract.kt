package com.qranger.ecommerceagent.feature.explore

const val CATEGORY_ALL = "全部"

data class ExploreUiState(
    val products: List<ExploreProduct> = emptyList(),
    val searchQuery: String = "",
    val selectedCategory: String = CATEGORY_ALL,
    val isLoading: Boolean = false,
    val errorMessage: String? = null,
    val addingProductId: String? = null,
    val feedbackMessage: String? = null,
) {
    val filteredProducts: List<ExploreProduct>
        get() {
            val query = searchQuery.trim()
            return products.filter { product ->
                val matchesQuery = query.isBlank() ||
                    product.name.contains(query, ignoreCase = true) ||
                    product.category.contains(query, ignoreCase = true)
                matchesQuery
            }
        }

    val isCategoryHome: Boolean
        get() = selectedCategory == CATEGORY_ALL

    fun categoryProductCount(category: String): Int =
        products.count { it.matchesCategory(category) }
}

data class ExploreProduct(
    val id: String,
    val name: String,
    val category: String,
    val price: Double,
    val imageUrl: String?,
    val averageRating: Double? = null,
    val reviewCount: Int = 0,
)

val ExplorePrimaryCategories = listOf(
    "美妆护肤",
    "数码电子",
    "服饰运动",
    "食品生活",
)

val ExploreCategories = listOf(CATEGORY_ALL) + ExplorePrimaryCategories

private val CategoryAliases = mapOf(
    "美妆护肤" to listOf("美妆护肤", "美妆", "护肤", "个护美妆"),
    "数码电子" to listOf("数码电子", "数码", "电子", "手机电脑"),
    "服饰运动" to listOf("服饰运动", "服饰", "运动", "鞋服"),
    "食品生活" to listOf("食品生活", "食品", "生活", "食品饮料", "休闲食品", "生活日用", "生活用品", "家居生活", "日用百货"),
)

private fun ExploreProduct.matchesCategory(category: String): Boolean {
    val normalizedCategory = this.category.trim()
    val aliases = CategoryAliases[category].orEmpty()
    return normalizedCategory == category || aliases.any { alias ->
        normalizedCategory == alias ||
            normalizedCategory.contains(alias, ignoreCase = true) ||
            alias.contains(normalizedCategory, ignoreCase = true)
    }
}

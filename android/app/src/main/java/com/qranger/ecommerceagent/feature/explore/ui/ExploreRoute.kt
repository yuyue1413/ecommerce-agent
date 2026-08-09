package com.qranger.ecommerceagent.feature.explore.ui

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.KeyboardArrowRight
import androidx.compose.material.icons.filled.Checkroom
import androidx.compose.material.icons.filled.Devices
import androidx.compose.material.icons.filled.KeyboardArrowLeft
import androidx.compose.material.icons.filled.LocalDining
import androidx.compose.material.icons.filled.Spa
import androidx.compose.material3.AssistChip
import androidx.compose.material3.AssistChipDefaults
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.lifecycle.viewmodel.compose.viewModel
import com.qranger.ecommerceagent.feature.explore.ExplorePrimaryCategories
import com.qranger.ecommerceagent.feature.explore.ExploreProduct
import com.qranger.ecommerceagent.feature.explore.ExploreUiState
import com.qranger.ecommerceagent.feature.explore.ExploreViewModel
import com.qranger.ecommerceagent.core.designsystem.component.NectarCenteredTopBar
import com.qranger.ecommerceagent.core.designsystem.component.NectarEmptyState
import com.qranger.ecommerceagent.core.designsystem.component.NectarPalette
import com.qranger.ecommerceagent.core.designsystem.component.NectarProductGridSkeleton
import com.qranger.ecommerceagent.core.designsystem.component.NectarProductTile
import com.qranger.ecommerceagent.core.designsystem.component.NectarSearchField
import com.qranger.ecommerceagent.core.designsystem.component.NectarSectionHeader

@Composable
fun ExploreRoute(
    onBack: () -> Unit,
    onOpenProduct: (String) -> Unit,
    viewModel: ExploreViewModel = viewModel(),
) {
    val uiState by viewModel.uiState.collectAsState()
    ExploreScreen(
        uiState = uiState,
        products = uiState.filteredProducts,
        onSearchQueryChanged = viewModel::onSearchQueryChanged,
        onCategorySelected = viewModel::onCategorySelected,
        onBack = onBack,
        onBackToCategories = viewModel::showCategoryHome,
        onRetry = viewModel::loadProducts,
        onFeedbackDismissed = viewModel::dismissFeedback,
        onOpenProduct = onOpenProduct,
        onAddToCart = viewModel::addProductToCart,
    )
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun ExploreScreen(
    uiState: ExploreUiState,
    products: List<ExploreProduct>,
    onSearchQueryChanged: (String) -> Unit,
    onCategorySelected: (String) -> Unit,
    onBack: () -> Unit,
    onBackToCategories: () -> Unit,
    onRetry: () -> Unit,
    onFeedbackDismissed: () -> Unit,
    onOpenProduct: (String) -> Unit,
    onAddToCart: (String) -> Unit,
) {
    Scaffold(
        containerColor = NectarPalette.Background,
        topBar = {
            NectarCenteredTopBar(
                title = if (uiState.isCategoryHome) "分类" else uiState.selectedCategory,
                titleStartPadding = 52.dp,
                navigationIcon = {
                    IconButton(onClick = if (uiState.isCategoryHome) onBack else onBackToCategories) {
                        Icon(
                            imageVector = Icons.Filled.KeyboardArrowLeft,
                            contentDescription = "返回",
                            tint = NectarPalette.Ink,
                            modifier = Modifier.size(30.dp),
                        )
                    }
                },
            )
        },
    ) { padding ->
        if (uiState.isCategoryHome) {
            CategoryHomeContent(
                modifier = Modifier
                    .fillMaxSize()
                    .padding(padding)
                    .padding(horizontal = 16.dp),
                onCategorySelected = onCategorySelected,
            )
        } else {
            CategoryProductContent(
                uiState = uiState,
                products = products,
                onSearchQueryChanged = onSearchQueryChanged,
                onRetry = onRetry,
                onFeedbackDismissed = onFeedbackDismissed,
                onOpenProduct = onOpenProduct,
                onAddToCart = onAddToCart,
                modifier = Modifier
                    .fillMaxSize()
                    .padding(padding)
                    .padding(horizontal = 16.dp),
            )
        }
    }
}

@Composable
private fun CategoryHomeContent(
    modifier: Modifier = Modifier,
    onCategorySelected: (String) -> Unit,
) {
    Column(
        modifier = modifier,
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        Text(
            text = "选择你想逛的类目",
            color = NectarPalette.Ink,
            style = MaterialTheme.typography.titleMedium,
            fontWeight = FontWeight.SemiBold,
        )
        ExplorePrimaryCategories.chunked(2).forEach { rowCategories ->
            Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                rowCategories.forEach { category ->
                    CategoryModuleCard(
                        category = category,
                        modifier = Modifier.weight(1f),
                        onClick = { onCategorySelected(category) },
                    )
                }
                if (rowCategories.size == 1) {
                    Box(modifier = Modifier.weight(1f))
                }
            }
        }
    }
}

@Composable
private fun CategoryModuleCard(
    category: String,
    modifier: Modifier = Modifier,
    onClick: () -> Unit,
) {
    val tone = categoryTone(category)
    Surface(
        modifier = modifier
            .height(132.dp)
            .clickable(onClick = onClick),
        shape = RoundedCornerShape(8.dp),
        color = tone.background,
        border = BorderStroke(1.dp, tone.border),
        shadowElevation = 1.dp,
    ) {
        Column(
            modifier = Modifier.padding(12.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Box(
                    modifier = Modifier
                        .size(46.dp)
                        .background(tone.badge, RoundedCornerShape(18.dp)),
                    contentAlignment = Alignment.Center,
                ) {
                    Icon(categoryIcon(category), contentDescription = null, tint = tone.icon)
                }
                Icon(Icons.AutoMirrored.Filled.KeyboardArrowRight, contentDescription = null, tint = NectarPalette.Muted)
            }
            Text(
                text = category,
                maxLines = 1,
                overflow = TextOverflow.Ellipsis,
                color = NectarPalette.Ink,
                style = MaterialTheme.typography.titleMedium,
                fontWeight = FontWeight.Bold,
            )
            Text(
                text = categoryDescription(category),
                color = NectarPalette.Muted,
                style = MaterialTheme.typography.bodySmall,
                maxLines = 2,
                overflow = TextOverflow.Ellipsis,
            )
        }
    }
}

@Composable
private fun CategoryProductContent(
    uiState: ExploreUiState,
    products: List<ExploreProduct>,
    onSearchQueryChanged: (String) -> Unit,
    onRetry: () -> Unit,
    onFeedbackDismissed: () -> Unit,
    onOpenProduct: (String) -> Unit,
    onAddToCart: (String) -> Unit,
    modifier: Modifier = Modifier,
) {
    Column(
        modifier = modifier,
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        NectarSearchField(
            value = uiState.searchQuery,
            onValueChange = onSearchQueryChanged,
            placeholder = "搜索${uiState.selectedCategory}商品",
        )
        uiState.feedbackMessage?.let {
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .background(NectarPalette.GreenSoft, RoundedCornerShape(8.dp))
                    .padding(horizontal = 12.dp, vertical = 8.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.SpaceBetween,
            ) {
                Text(
                    text = it,
                    color = NectarPalette.Green,
                    modifier = Modifier.weight(1f),
                    style = MaterialTheme.typography.bodyMedium,
                )
                AssistChip(
                    onClick = onFeedbackDismissed,
                    label = { Text("知道了") },
                    colors = AssistChipDefaults.assistChipColors(labelColor = NectarPalette.Green),
                )
            }
        }
        NectarSectionHeader(
            title = "商品列表",
            trailing = if (!uiState.isLoading && uiState.errorMessage == null) "${products.size} 件" else null,
        )
        Box(
            modifier = Modifier
                .fillMaxWidth()
                .weight(1f),
        ) {
            when {
                uiState.isLoading -> NectarProductGridSkeleton(
                    modifier = Modifier
                        .align(Alignment.TopCenter)
                        .padding(top = 4.dp),
                )
                uiState.errorMessage != null -> Column(
                    modifier = Modifier.align(Alignment.Center),
                    horizontalAlignment = Alignment.CenterHorizontally,
                    verticalArrangement = Arrangement.spacedBy(12.dp),
                ) {
                    Text(uiState.errorMessage, color = NectarPalette.Warning)
                    Button(onClick = onRetry) { Text("重试") }
                }
                products.isEmpty() -> NectarEmptyState(
                    title = "没有找到商品",
                    message = "换个关键词试试",
                    modifier = Modifier.align(Alignment.Center),
                )
                else -> LazyVerticalGrid(
                    columns = GridCells.Fixed(2),
                    modifier = Modifier.fillMaxSize(),
                    contentPadding = PaddingValues(bottom = 20.dp),
                    horizontalArrangement = Arrangement.spacedBy(12.dp),
                    verticalArrangement = Arrangement.spacedBy(12.dp),
                ) {
                    items(products, key = { it.id }) { product ->
                        NectarProductTile(
                            name = product.name,
                            category = product.category,
                            price = product.price,
                            imageUrl = product.imageUrl,
                            averageRating = product.averageRating,
                            reviewCount = product.reviewCount,
                            isAdding = uiState.addingProductId == product.id,
                            onClick = { onOpenProduct(product.id) },
                            onAddToCart = { onAddToCart(product.id) },
                        )
                    }
                }
            }
        }
    }
}

private data class CategoryTone(
    val background: Color,
    val border: Color,
    val badge: Color,
    val icon: Color,
)

private fun categoryTone(category: String): CategoryTone =
    when (category) {
        "美妆护肤" -> CategoryTone(
            background = NectarPalette.GreenSoft,
            border = Color(0x6600B878),
            badge = Color(0xFFD6F2E8),
            icon = NectarPalette.Green,
        )
        "数码电子" -> CategoryTone(
            background = NectarPalette.BlueSoft,
            border = Color(0x667DB9DE),
            badge = Color(0xFFD7EBF7),
            icon = Color(0xFF2563EB),
        )
        "服饰运动" -> CategoryTone(
            background = NectarPalette.PurpleSoft,
            border = Color(0x66D3B0E0),
            badge = Color(0xFFEEDDF5),
            icon = Color(0xFF7C3AED),
        )
        else -> CategoryTone(
            background = NectarPalette.AmberSoft,
            border = Color(0x66F8C85C),
            badge = Color(0xFFFFEDB6),
            icon = Color(0xFFD97706),
        )
    }

private fun categoryIcon(category: String): ImageVector =
    when (category) {
        "美妆护肤" -> Icons.Filled.Spa
        "数码电子" -> Icons.Filled.Devices
        "服饰运动" -> Icons.Filled.Checkroom
        else -> Icons.Filled.LocalDining
    }

private fun categoryDescription(category: String): String =
    when (category) {
        "美妆护肤" -> "护肤、彩妆与个护精选"
        "数码电子" -> "手机、耳机与智能设备"
        "服饰运动" -> "穿搭、鞋服与运动装备"
        else -> "食品饮料与生活好物"
    }

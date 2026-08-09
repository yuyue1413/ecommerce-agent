package com.qranger.ecommerceagent.feature.product.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.viewmodel.compose.viewModel
import coil.compose.SubcomposeAsyncImage
import com.qranger.ecommerceagent.feature.product.ProductDetailUiModel
import com.qranger.ecommerceagent.feature.product.ProductDetailViewModel
import com.qranger.ecommerceagent.core.designsystem.component.NectarCenteredTopBar
import com.qranger.ecommerceagent.core.designsystem.component.NectarSkeletonBlock

@Composable
fun ProductDetailRoute(
    productId: String,
    onBack: () -> Unit,
    viewModel: ProductDetailViewModel = viewModel(),
) {
    LaunchedEffect(productId) {
        viewModel.loadProduct(productId)
    }

    val uiState by viewModel.uiState.collectAsState()
    ProductDetailScreen(
        product = uiState.product,
        displayPrice = uiState.displayPrice,
        selectedSkuId = uiState.selectedSkuId,
        expandedFaqIndex = uiState.expandedFaqIndex,
        descriptionExpanded = uiState.descriptionExpanded,
        isLoading = uiState.isLoading,
        errorMessage = uiState.errorMessage,
        cartMessage = uiState.cartMessage,
        isAddingToCart = uiState.isAddingToCart,
        onBack = onBack,
        onRetry = { viewModel.loadProduct(productId) },
        onAddToCart = viewModel::addToCart,
        onSelectSku = viewModel::selectSku,
        onToggleFaq = viewModel::toggleFaq,
        onToggleDescription = viewModel::toggleDescriptionExpanded,
    )
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun ProductDetailScreen(
    product: ProductDetailUiModel?,
    displayPrice: Double?,
    selectedSkuId: String?,
    expandedFaqIndex: Int?,
    descriptionExpanded: Boolean,
    isLoading: Boolean,
    errorMessage: String?,
    cartMessage: String?,
    isAddingToCart: Boolean,
    onBack: () -> Unit,
    onRetry: () -> Unit,
    onAddToCart: () -> Unit,
    onSelectSku: (String) -> Unit,
    onToggleFaq: (Int) -> Unit,
    onToggleDescription: () -> Unit,
) {
    Scaffold(
        containerColor = ProductDetailColors.Background,
        topBar = {
            NectarCenteredTopBar(
                title = "商品详情",
                modifier = Modifier.statusBarsPadding(),
                titleStartPadding = 52.dp,
                navigationIcon = {
                    IconButton(onClick = onBack) {
                        Icon(
                            imageVector = Icons.AutoMirrored.Filled.ArrowBack,
                            contentDescription = "返回",
                            tint = ProductDetailColors.Accent,
                        )
                    }
                },
            )
        },
        bottomBar = {
            if (product != null && displayPrice != null) {
                ProductStickyBottomBar(
                    price = displayPrice,
                    enabled = !isAddingToCart,
                    loading = isAddingToCart,
                    onAddToCart = onAddToCart,
                )
            }
        },
    ) { innerPadding ->
        Box(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding),
        ) {
            when {
                isLoading -> CircularProgressIndicator(
                    modifier = Modifier.align(Alignment.Center),
                    color = ProductDetailColors.Accent,
                )
                errorMessage != null -> ProductError(message = errorMessage, onRetry = onRetry)
                product != null -> ProductDetailContent(
                    product = product,
                    displayPrice = displayPrice ?: product.price,
                    selectedSkuId = selectedSkuId,
                    expandedFaqIndex = expandedFaqIndex,
                    descriptionExpanded = descriptionExpanded,
                    onSelectSku = onSelectSku,
                    onToggleFaq = onToggleFaq,
                    onToggleDescription = onToggleDescription,
                    cartMessage = cartMessage,
                )
            }
        }
    }
}

@Composable
private fun ProductDetailContent(
    product: ProductDetailUiModel,
    displayPrice: Double,
    selectedSkuId: String?,
    expandedFaqIndex: Int?,
    descriptionExpanded: Boolean,
    onSelectSku: (String) -> Unit,
    onToggleFaq: (Int) -> Unit,
    onToggleDescription: () -> Unit,
    cartMessage: String?,
) {
    LazyColumn(
        modifier = Modifier.fillMaxSize(),
        verticalArrangement = Arrangement.spacedBy(16.dp),
        contentPadding = androidx.compose.foundation.layout.PaddingValues(bottom = 24.dp),
    ) {
        item {
            ProductHeroImage(
                imageUrl = product.imageUrl,
            )
        }
        if (!cartMessage.isNullOrBlank()) {
            item {
                Text(
                    text = cartMessage,
                    modifier = Modifier.padding(horizontal = 16.dp),
                    color = ProductDetailColors.Accent,
                    fontSize = 15.sp,
                )
            }
        }
        item {
            ProductMetaHeader(
                brand = product.brand,
                subCategory = product.subCategory,
                category = product.category,
                name = product.name,
                price = displayPrice,
            )
        }
        if (product.skus.isNotEmpty()) {
            item {
                SkuChipRow(
                    skus = product.skus,
                    selectedSkuId = selectedSkuId,
                    onSelect = onSelectSku,
                )
            }
        }
        item {
            AboutSection(
                description = product.description,
                expanded = descriptionExpanded,
                onToggleExpand = onToggleDescription,
            )
        }
        if (product.faqs.isNotEmpty()) {
            item {
                FaqSection(
                    faqs = product.faqs,
                    expandedIndex = expandedFaqIndex,
                    onToggle = onToggleFaq,
                )
            }
        }
        val reviewSummary = product.reviewSummary
        if (reviewSummary != null && product.reviews.isNotEmpty()) {
            item {
                ReviewSection(
                    summary = reviewSummary,
                    reviews = product.reviews,
                )
            }
        }
        item {
            Spacer(modifier = Modifier.height(72.dp))
        }
    }
}

@Composable
private fun ProductHeroImage(
    imageUrl: String?,
) {
    Box(
        modifier = Modifier
            .fillMaxWidth()
            .height(300.dp)
            .padding(horizontal = 16.dp)
            .clip(androidx.compose.foundation.shape.RoundedCornerShape(8.dp))
            .background(ProductDetailColors.Card),
        contentAlignment = Alignment.Center,
    ) {
        if (imageUrl.isNullOrBlank()) {
            Text(text = "暂无图片", color = ProductDetailColors.SecondaryText)
        } else {
            SubcomposeAsyncImage(
                model = imageUrl,
                contentDescription = "商品图片",
                contentScale = ContentScale.Fit,
                loading = {
                    Box(
                        modifier = Modifier.fillMaxSize(),
                        contentAlignment = Alignment.Center,
                    ) {
                        NectarSkeletonBlock(modifier = Modifier.fillMaxSize())
                    }
                },
                error = {
                    Box(
                        modifier = Modifier.fillMaxSize(),
                        contentAlignment = Alignment.Center,
                    ) {
                        Text(text = "图片加载失败", color = ProductDetailColors.SecondaryText)
                    }
                },
                modifier = Modifier
                    .fillMaxSize()
                    .padding(24.dp)
                    .clip(androidx.compose.foundation.shape.RoundedCornerShape(8.dp)),
            )
        }
    }
}

@Composable
private fun ProductError(message: String, onRetry: () -> Unit) {
    Column(
        modifier = Modifier
            .fillMaxSize()
            .padding(24.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.Center,
    ) {
        Text(text = message, color = ProductDetailColors.PrimaryText, fontSize = 17.sp)
        Spacer(modifier = Modifier.height(12.dp))
        Button(onClick = onRetry) {
            Text(text = "重试")
        }
    }
}

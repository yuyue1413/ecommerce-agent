package com.qranger.ecommerceagent.feature.product.ui

import androidx.compose.animation.animateContentSize
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Star
import androidx.compose.material.icons.outlined.Star
import androidx.compose.material.icons.filled.KeyboardArrowDown
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.rotate
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.qranger.ecommerceagent.feature.product.FaqUiModel
import com.qranger.ecommerceagent.feature.product.ReviewSummaryUiModel
import com.qranger.ecommerceagent.feature.product.ReviewUiModel
import com.qranger.ecommerceagent.feature.product.SkuUiModel
import java.util.Locale

@Composable
fun GroupedCard(
    modifier: Modifier = Modifier,
    content: @Composable () -> Unit,
) {
    Surface(
        modifier = modifier
            .fillMaxWidth()
            .padding(horizontal = 16.dp),
        shape = RoundedCornerShape(8.dp),
        color = ProductDetailColors.Card,
        border = BorderStroke(1.dp, ProductDetailColors.Divider.copy(alpha = 0.75f)),
        shadowElevation = 0.dp,
    ) {
        Column(modifier = Modifier.padding(14.dp)) {
            content()
        }
    }
}

@Composable
fun SectionTitle(text: String, trailing: String? = null) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Text(
            text = text,
            color = ProductDetailColors.PrimaryText,
            fontSize = 17.sp,
            fontWeight = FontWeight.SemiBold,
        )
        if (trailing != null) {
            Text(
                text = trailing,
                color = ProductDetailColors.SecondaryText,
                fontSize = 13.sp,
            )
        }
    }
}

@Composable
fun SkuChipRow(
    skus: List<SkuUiModel>,
    selectedSkuId: String?,
    onSelect: (String) -> Unit,
) {
    if (skus.isEmpty()) return

    Column(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 16.dp),
        verticalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        Text(
            text = "规格",
            color = ProductDetailColors.PrimaryText,
            fontSize = 15.sp,
            fontWeight = FontWeight.SemiBold,
        )
        Row(
            modifier = Modifier.horizontalScroll(rememberScrollState()),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            skus.forEach { sku ->
                val selected = sku.skuId == selectedSkuId
                val borderColor = if (selected) ProductDetailColors.Accent else ProductDetailColors.Divider
                val background = if (selected) ProductDetailColors.AccentSurface else ProductDetailColors.Card
                Text(
                    text = sku.label,
                    modifier = Modifier
                    .clip(RoundedCornerShape(20.dp))
                    .background(background)
                        .border(1.dp, borderColor, RoundedCornerShape(20.dp))
                        .clickable { onSelect(sku.skuId) }
                        .padding(horizontal = 13.dp, vertical = 8.dp),
                    color = if (selected) ProductDetailColors.Accent else ProductDetailColors.PrimaryText,
                    fontSize = 14.sp,
                )
            }
        }
    }
}

@Composable
fun AboutSection(
    description: String,
    expanded: Boolean,
    onToggleExpand: () -> Unit,
) {
    GroupedCard {
        SectionTitle(text = "关于此商品")
        Spacer(modifier = Modifier.height(10.dp))
        val displayText = description.ifBlank { "暂无商品描述" }
        val shouldCollapse = displayText.length > 120
        Text(
            text = displayText,
            color = ProductDetailColors.PrimaryText,
            fontSize = 14.sp,
            lineHeight = 21.sp,
            maxLines = if (shouldCollapse && !expanded) 4 else Int.MAX_VALUE,
            overflow = TextOverflow.Ellipsis,
        )
        if (shouldCollapse) {
            Spacer(modifier = Modifier.height(8.dp))
            Text(
                text = if (expanded) "收起" else "更多",
                color = ProductDetailColors.Accent,
                fontSize = 14.sp,
                fontWeight = FontWeight.Medium,
                modifier = Modifier.clickable(onClick = onToggleExpand),
            )
        }
    }
}

@Composable
fun FaqSection(
    faqs: List<FaqUiModel>,
    expandedIndex: Int?,
    onToggle: (Int) -> Unit,
) {
    if (faqs.isEmpty()) return

    GroupedCard {
        SectionTitle(text = "常见问题", trailing = "${faqs.size} 个问题")
        Spacer(modifier = Modifier.height(6.dp))
        faqs.forEachIndexed { index, faq ->
            FaqItem(
                faq = faq,
                expanded = expandedIndex == index,
                onClick = { onToggle(index) },
            )
            if (index < faqs.lastIndex) {
                HorizontalDivider(
                    modifier = Modifier.padding(vertical = 4.dp),
                    color = ProductDetailColors.Divider,
                )
            }
        }
    }
}

@Composable
private fun FaqItem(
    faq: FaqUiModel,
    expanded: Boolean,
    onClick: () -> Unit,
) {
    val rotation by animateFloatAsState(targetValue = if (expanded) 180f else 0f, label = "faq_chevron")
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .animateContentSize()
            .clickable(onClick = onClick)
            .padding(vertical = 8.dp),
    ) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text(
                text = faq.question,
                modifier = Modifier.weight(1f),
                color = ProductDetailColors.PrimaryText,
                fontSize = 15.sp,
                fontWeight = FontWeight.Medium,
            )
            Icon(
                imageVector = Icons.Filled.KeyboardArrowDown,
                contentDescription = null,
                tint = ProductDetailColors.SecondaryText,
                modifier = Modifier.rotate(rotation),
            )
        }
        if (expanded) {
            Spacer(modifier = Modifier.height(8.dp))
            Text(
                text = faq.answer,
                color = ProductDetailColors.SecondaryText,
                fontSize = 14.sp,
                lineHeight = 21.sp,
            )
        }
    }
}

@Composable
fun ReviewSection(
    summary: ReviewSummaryUiModel,
    reviews: List<ReviewUiModel>,
) {
    if (reviews.isEmpty()) return

    GroupedCard {
        SectionTitle(
            text = "用户评价",
            trailing = "★ ${String.format(Locale.CHINA, "%.1f", summary.averageRating)} · ${summary.count} 条",
        )
        Spacer(modifier = Modifier.height(10.dp))
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .background(ProductDetailColors.AccentSurface, RoundedCornerShape(8.dp))
                .padding(horizontal = 12.dp, vertical = 10.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.SpaceBetween,
        ) {
            Text(
                text = "${String.format(Locale.CHINA, "%.1f", summary.averageRating)} 分",
                color = ProductDetailColors.Accent,
                fontSize = 18.sp,
                fontWeight = FontWeight.Bold,
            )
            Text(
                text = "${summary.count} 条用户反馈",
                color = ProductDetailColors.SecondaryText,
                fontSize = 13.sp,
            )
        }
        Spacer(modifier = Modifier.height(10.dp))
        reviews.take(5).forEachIndexed { index, review ->
            ReviewCard(review = review)
            if (index < reviews.lastIndex && index < 4) {
                Spacer(modifier = Modifier.height(12.dp))
                HorizontalDivider(color = ProductDetailColors.Divider)
                Spacer(modifier = Modifier.height(12.dp))
            }
        }
    }
}

@Composable
private fun ReviewCard(review: ReviewUiModel) {
    Column(verticalArrangement = Arrangement.spacedBy(6.dp)) {
        Row(verticalAlignment = Alignment.CenterVertically) {
            Text(
                text = review.nickname,
                color = ProductDetailColors.PrimaryText,
                fontSize = 15.sp,
                fontWeight = FontWeight.SemiBold,
            )
            Spacer(modifier = Modifier.width(8.dp))
            StarRating(rating = review.rating)
        }
        Text(
            text = review.content,
            color = ProductDetailColors.PrimaryText,
            fontSize = 14.sp,
            lineHeight = 21.sp,
        )
    }
}

@Composable
fun StarRating(rating: Int, modifier: Modifier = Modifier) {
    Row(modifier = modifier, horizontalArrangement = Arrangement.spacedBy(2.dp)) {
        repeat(5) { index ->
            val filled = index < rating
            Icon(
                imageVector = if (filled) Icons.Filled.Star else Icons.Outlined.Star,
                contentDescription = null,
                tint = if (filled) ProductDetailColors.StarFilled else ProductDetailColors.StarEmpty,
                modifier = Modifier.size(14.dp),
            )
        }
    }
}

@Composable
fun ProductStickyBottomBar(
    price: Double,
    enabled: Boolean,
    loading: Boolean = false,
    onAddToCart: () -> Unit,
) {
    Surface(
        modifier = Modifier.fillMaxWidth(),
        color = ProductDetailColors.Card,
        shadowElevation = 4.dp,
    ) {
        Row(
            modifier = Modifier
                .navigationBarsPadding()
                .padding(horizontal = 16.dp, vertical = 12.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(16.dp),
        ) {
            Column(modifier = Modifier.weight(1f)) {
                Text(
                    text = "价格",
                    color = ProductDetailColors.SecondaryText,
                    fontSize = 12.sp,
                )
                Text(
                    text = "¥${String.format(Locale.CHINA, "%.2f", price)}",
                    color = ProductDetailColors.Accent,
                    fontSize = 20.sp,
                    fontWeight = FontWeight.Bold,
                )
            }
            Button(
                onClick = onAddToCart,
                enabled = enabled && !loading,
                modifier = Modifier.weight(1.2f),
                shape = RoundedCornerShape(24.dp),
                colors = ButtonDefaults.buttonColors(
                    containerColor = ProductDetailColors.Accent,
                    disabledContainerColor = ProductDetailColors.Accent.copy(alpha = 0.4f),
                    disabledContentColor = ProductDetailColors.Card,
                ),
            ) {
                if (loading) {
                    CircularProgressIndicator(
                        modifier = Modifier.size(18.dp),
                        strokeWidth = 2.dp,
                        color = ProductDetailColors.Card,
                    )
                    Spacer(modifier = Modifier.width(8.dp))
                    Text(text = "正在加入", fontSize = 17.sp)
                } else {
                    Text(text = "加入购物车", fontSize = 17.sp)
                }
            }
        }
    }
}

@Composable
fun ProductMetaHeader(
    brand: String?,
    subCategory: String?,
    category: String,
    name: String,
    price: Double,
) {
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 16.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        val meta = listOfNotNull(brand, subCategory ?: category)
            .filter { it.isNotBlank() }
            .joinToString(" · ")
        if (meta.isNotBlank()) {
            Text(
                text = meta,
                color = ProductDetailColors.SecondaryText,
                fontSize = 13.sp,
            )
        }
        Text(
            text = name,
            color = ProductDetailColors.PrimaryText,
            fontSize = 22.sp,
            fontWeight = FontWeight.SemiBold,
            lineHeight = 28.sp,
        )
        Text(
            text = "¥${String.format(Locale.CHINA, "%.2f", price)}",
            color = ProductDetailColors.Accent,
            fontSize = 22.sp,
            fontWeight = FontWeight.Bold,
        )
    }
}

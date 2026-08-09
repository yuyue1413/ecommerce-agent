package com.qranger.ecommerceagent.core.designsystem.component

import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.background
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.Search
import androidx.compose.material3.Button
import androidx.compose.material3.ButtonDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import coil.compose.AsyncImage
import java.util.Locale

object NectarPalette {
    val Green = Color(0xFF00B878)
    val GreenDark = Color(0xFF009F68)
    val GreenSoft = Color(0xFFE7FFF4)
    val GreenSubtle = Color(0xFFF2FBF6)
    val Ink = Color(0xFF111827)
    val InkSoft = Color(0xFF374151)
    val Muted = Color(0xFF6B7280)
    val Divider = Color(0xFFE5E7EB)
    val Background = Color(0xFFF7F8F5)
    val Surface = Color(0xFFFFFFFF)
    val Search = Color(0xFFF0F3EE)
    val Warning = Color(0xFFE85D3F)
    val WarningSoft = Color(0xFFFFEFEA)
    val BlueSoft = Color(0xFFEAF4FF)
    val Blue = Color(0xFF2563EB)
    val PurpleSoft = Color(0xFFF2ECFF)
    val AmberSoft = Color(0xFFFFF4D8)
    val Amber = Color(0xFFD97706)
    val UserBubble = Color(0xFFE7FFF4)
    val AssistantBubble = Color(0xFFF7F8F5)
}

@Composable
fun NectarCenteredTopBar(
    title: String,
    modifier: Modifier = Modifier,
    titleStartPadding: Dp = 16.dp,
    navigationIcon: @Composable () -> Unit = {},
    actions: @Composable RowScope.() -> Unit = {},
) {
    Box(
        modifier = modifier
            .fillMaxWidth()
            .background(NectarPalette.Background)
            .height(64.dp)
            .padding(horizontal = 12.dp, vertical = 8.dp),
        contentAlignment = Alignment.CenterStart,
    ) {
        Box(
            modifier = Modifier.align(Alignment.CenterStart),
            contentAlignment = Alignment.Center,
        ) {
            navigationIcon()
        }
        Text(
            text = title,
            modifier = Modifier
                .fillMaxWidth()
                .padding(start = titleStartPadding, end = 56.dp),
            textAlign = TextAlign.Start,
            color = NectarPalette.Ink,
            style = MaterialTheme.typography.titleLarge,
            fontWeight = FontWeight.SemiBold,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
        )
        Row(
            modifier = Modifier.align(Alignment.CenterEnd),
            verticalAlignment = Alignment.CenterVertically,
            content = actions,
        )
    }
}

@Composable
fun NectarCard(
    modifier: Modifier = Modifier,
    content: @Composable ColumnScope.() -> Unit,
) {
    Surface(
        modifier = modifier.fillMaxWidth(),
        color = NectarPalette.Surface,
        shape = RoundedCornerShape(8.dp),
        tonalElevation = 0.dp,
        shadowElevation = 0.dp,
        border = BorderStroke(1.dp, NectarPalette.Divider.copy(alpha = 0.75f)),
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
            content = content,
        )
    }
}

@Composable
fun NectarPressableCard(
    modifier: Modifier = Modifier,
    onClick: (() -> Unit)? = null,
    content: @Composable ColumnScope.() -> Unit,
) {
    Surface(
        modifier = modifier
            .fillMaxWidth()
            .then(if (onClick != null) Modifier.clickable(onClick = onClick) else Modifier),
        color = NectarPalette.Surface,
        shape = RoundedCornerShape(8.dp),
        tonalElevation = 0.dp,
        shadowElevation = 1.dp,
        border = BorderStroke(1.dp, NectarPalette.Divider.copy(alpha = 0.72f)),
    ) {
        Column(
            modifier = Modifier.padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
            content = content,
        )
    }
}

@Composable
fun NectarSearchField(
    value: String,
    onValueChange: (String) -> Unit,
    placeholder: String,
    modifier: Modifier = Modifier,
) {
    OutlinedTextField(
        value = value,
        onValueChange = onValueChange,
        modifier = modifier.fillMaxWidth(),
        singleLine = true,
        leadingIcon = {
            Icon(Icons.Filled.Search, contentDescription = null, tint = NectarPalette.Ink)
        },
        placeholder = { Text(placeholder, color = NectarPalette.Muted) },
        shape = RoundedCornerShape(24.dp),
        colors = OutlinedTextFieldDefaults.colors(
            focusedContainerColor = NectarPalette.Search,
            unfocusedContainerColor = NectarPalette.Search,
            disabledContainerColor = NectarPalette.Search,
            focusedBorderColor = Color.Transparent,
            unfocusedBorderColor = Color.Transparent,
            cursorColor = NectarPalette.Green,
        ),
    )
}

@Composable
fun NectarPrimaryButton(
    text: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
    enabled: Boolean = true,
    loading: Boolean = false,
) {
    Button(
        onClick = onClick,
        enabled = enabled && !loading,
        modifier = modifier
            .fillMaxWidth()
            .height(56.dp),
        shape = RoundedCornerShape(24.dp),
        colors = ButtonDefaults.buttonColors(
            containerColor = NectarPalette.Green,
            disabledContainerColor = NectarPalette.Green.copy(alpha = 0.35f),
        ),
        contentPadding = PaddingValues(horizontal = 18.dp),
    ) {
        if (loading) {
            CircularProgressIndicator(
                modifier = Modifier.size(20.dp),
                strokeWidth = 2.dp,
                color = Color.White,
            )
        } else {
            Text(text = text, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
        }
    }
}

@Composable
fun NectarStatusPill(
    text: String,
    modifier: Modifier = Modifier,
    tone: NectarStatusTone = NectarStatusTone.Neutral,
) {
    val colors = when (tone) {
        NectarStatusTone.Neutral -> NectarPalette.Search to NectarPalette.InkSoft
        NectarStatusTone.Success -> NectarPalette.GreenSoft to NectarPalette.GreenDark
        NectarStatusTone.Info -> NectarPalette.BlueSoft to NectarPalette.Blue
        NectarStatusTone.Warning -> NectarPalette.AmberSoft to NectarPalette.Amber
        NectarStatusTone.Danger -> NectarPalette.WarningSoft to NectarPalette.Warning
    }
    Surface(
        modifier = modifier,
        shape = RoundedCornerShape(18.dp),
        color = colors.first,
    ) {
        Text(
            text = text,
            color = colors.second,
            style = MaterialTheme.typography.labelMedium,
            fontWeight = FontWeight.SemiBold,
            modifier = Modifier.padding(horizontal = 10.dp, vertical = 5.dp),
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
        )
    }
}

enum class NectarStatusTone {
    Neutral,
    Success,
    Info,
    Warning,
    Danger,
}

@Composable
fun NectarSkeletonBlock(
    modifier: Modifier = Modifier,
    shape: RoundedCornerShape = RoundedCornerShape(8.dp),
) {
    val transition = rememberInfiniteTransition(label = "nectar_skeleton")
    val alpha = transition.animateFloat(
        initialValue = 0.34f,
        targetValue = 0.72f,
        animationSpec = infiniteRepeatable(
            animation = tween(durationMillis = 920, easing = FastOutSlowInEasing),
            repeatMode = RepeatMode.Reverse,
        ),
        label = "skeleton_alpha",
    ).value
    Box(
        modifier = modifier
            .clip(shape)
            .background(NectarPalette.Divider.copy(alpha = alpha)),
    )
}

@Composable
fun NectarProductGridSkeleton(
    modifier: Modifier = Modifier,
    columns: Int = 2,
    rows: Int = 3,
) {
    Column(
        modifier = modifier.fillMaxWidth(),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        repeat(rows) {
            Row(horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                repeat(columns) {
                    NectarProductCardSkeleton(modifier = Modifier.weight(1f))
                }
            }
        }
    }
}

@Composable
fun NectarProductCardSkeleton(modifier: Modifier = Modifier) {
    Surface(
        modifier = modifier,
        shape = RoundedCornerShape(8.dp),
        color = NectarPalette.Surface,
        border = BorderStroke(1.dp, NectarPalette.Divider.copy(alpha = 0.7f)),
    ) {
        Column(
            modifier = Modifier.padding(12.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            NectarSkeletonBlock(
                modifier = Modifier
                    .fillMaxWidth()
                    .aspectRatio(1.05f),
            )
            NectarSkeletonBlock(modifier = Modifier.fillMaxWidth().height(16.dp))
            NectarSkeletonBlock(modifier = Modifier.fillMaxWidth(0.72f).height(14.dp))
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                NectarSkeletonBlock(modifier = Modifier.width(72.dp).height(18.dp))
                NectarSkeletonBlock(modifier = Modifier.size(34.dp), shape = RoundedCornerShape(17.dp))
            }
        }
    }
}

@Composable
fun NectarProductTile(
    name: String,
    category: String,
    price: Double,
    imageUrl: String?,
    modifier: Modifier = Modifier,
    reason: String? = null,
    averageRating: Double? = null,
    reviewCount: Int = 0,
    isAdding: Boolean = false,
    onClick: () -> Unit,
    onAddToCart: () -> Unit,
) {
    val addScale by animateFloatAsState(
        targetValue = if (isAdding) 0.94f else 1f,
        animationSpec = tween(durationMillis = 160, easing = FastOutSlowInEasing),
        label = "product_add_scale",
    )
    Surface(
        modifier = modifier.clickable(onClick = onClick),
        shape = RoundedCornerShape(8.dp),
        color = NectarPalette.Surface,
        shadowElevation = 1.dp,
        border = BorderStroke(1.dp, NectarPalette.Divider.copy(alpha = 0.72f)),
    ) {
        Column(
            modifier = Modifier.padding(12.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .aspectRatio(1.05f)
                    .clip(RoundedCornerShape(8.dp))
                    .background(NectarPalette.Search),
                contentAlignment = Alignment.Center,
            ) {
                if (imageUrl.isNullOrBlank()) {
                    Text("暂无图片", color = NectarPalette.Muted, style = MaterialTheme.typography.bodySmall)
                } else {
                    AsyncImage(
                        model = imageUrl,
                        contentDescription = name,
                        modifier = Modifier.fillMaxSize(),
                        contentScale = ContentScale.Fit,
                    )
                }
            }
            Text(
                text = name,
                maxLines = 2,
                overflow = TextOverflow.Ellipsis,
                color = NectarPalette.Ink,
                style = MaterialTheme.typography.titleSmall,
                fontWeight = FontWeight.Bold,
            )
            Text(
                text = reason?.takeIf { it.isNotBlank() } ?: category,
                maxLines = 2,
                overflow = TextOverflow.Ellipsis,
                color = NectarPalette.Muted,
                style = MaterialTheme.typography.bodySmall,
            )
            if (averageRating != null || reviewCount > 0) {
                Text(
                    text = averageRating?.let {
                        val score = String.format(Locale.CHINA, "%.1f", it)
                        if (reviewCount > 0) "$score 分 · $reviewCount 条评价" else "$score 分"
                    } ?: "$reviewCount 条评价",
                    color = NectarPalette.Muted,
                    style = MaterialTheme.typography.labelMedium,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                )
            }
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Text(
                    text = String.format(Locale.CHINA, "¥%.2f", price),
                    color = NectarPalette.Ink,
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.Bold,
                )
                IconButton(
                    onClick = onAddToCart,
                    enabled = !isAdding,
                    modifier = Modifier
                        .size(42.dp)
                        .graphicsLayer {
                            scaleX = addScale
                            scaleY = addScale
                        }
                        .clip(RoundedCornerShape(21.dp))
                        .background(NectarPalette.Green),
                ) {
                    if (isAdding) {
                        CircularProgressIndicator(modifier = Modifier.size(18.dp), strokeWidth = 2.dp, color = Color.White)
                    } else {
                        Icon(Icons.Filled.Add, contentDescription = "加入购物车", tint = Color.White)
                    }
                }
            }
        }
    }
}

@Composable
fun NectarEmptyState(
    title: String,
    message: String,
    modifier: Modifier = Modifier,
) {
    Column(
        modifier = modifier
            .fillMaxWidth()
            .padding(24.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Box(
            modifier = Modifier
                .size(54.dp)
                .clip(CircleShape)
                .background(NectarPalette.GreenSoft),
            contentAlignment = Alignment.Center,
        ) {
            Icon(Icons.Filled.Search, contentDescription = null, tint = NectarPalette.Green)
        }
        Text(title, color = NectarPalette.Ink, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
        Text(message, color = NectarPalette.Muted, style = MaterialTheme.typography.bodyMedium)
    }
}

@Composable
fun NectarSectionHeader(
    title: String,
    modifier: Modifier = Modifier,
    trailing: String? = null,
) {
    Row(
        modifier = modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Text(title, color = NectarPalette.Ink, style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
        if (!trailing.isNullOrBlank()) {
            Text(trailing, color = NectarPalette.Green, style = MaterialTheme.typography.bodyMedium, fontWeight = FontWeight.SemiBold)
        }
    }
}

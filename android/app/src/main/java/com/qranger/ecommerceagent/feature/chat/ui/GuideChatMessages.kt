package com.qranger.ecommerceagent.feature.chat.ui

import android.app.Activity
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.speech.RecognizerIntent
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.expandHorizontally
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.shrinkHorizontally
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.Spring
import androidx.compose.animation.core.animateDpAsState
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.spring
import androidx.compose.animation.core.tween
import androidx.compose.foundation.background
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.combinedClickable
import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.foundation.relocation.BringIntoViewRequester
import androidx.compose.foundation.relocation.bringIntoViewRequester
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyListState
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.Send
import androidx.compose.material.icons.filled.AccountCircle
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.AutoAwesome
import androidx.compose.material.icons.filled.Category
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material.icons.filled.Keyboard
import androidx.compose.material.icons.filled.KeyboardArrowDown
import androidx.compose.material.icons.filled.KeyboardVoice
import androidx.compose.material.icons.filled.Menu
import androidx.compose.material.icons.filled.PhotoCamera
import androidx.compose.material.icons.filled.ShoppingBag
import androidx.compose.material.icons.filled.Star
import androidx.compose.material3.AssistChip
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.DrawerValue
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalDrawerSheet
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.ModalNavigationDrawer
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.rememberDrawerState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.derivedStateOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.snapshotFlow
import androidx.compose.runtime.withFrameNanos
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.input.pointer.PointerEventPass
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.content.FileProvider
import androidx.lifecycle.viewmodel.compose.viewModel
import coil.compose.AsyncImage
import coil.compose.SubcomposeAsyncImage
import com.qranger.ecommerceagent.core.history.ChatHistorySessionSummaryDto
import com.qranger.ecommerceagent.domain.model.ChatClarificationAnswer
import com.qranger.ecommerceagent.domain.model.ChatClarificationGroup
import com.qranger.ecommerceagent.domain.model.ChatClarificationOption
import com.qranger.ecommerceagent.domain.model.Cart
import com.qranger.ecommerceagent.domain.model.CartItem
import com.qranger.ecommerceagent.domain.model.TraceTimeline
import com.qranger.ecommerceagent.feature.chat.ChatInputMode
import com.qranger.ecommerceagent.feature.chat.GuideChatIntent
import com.qranger.ecommerceagent.feature.chat.GuideChatItem
import com.qranger.ecommerceagent.feature.chat.GuideChatViewModel
import com.qranger.ecommerceagent.feature.chat.GuideMessage
import com.qranger.ecommerceagent.feature.chat.GuideMessageAttachment
import com.qranger.ecommerceagent.feature.chat.GuideMessageRole
import com.qranger.ecommerceagent.feature.chat.GuideProductCard
import com.qranger.ecommerceagent.feature.chat.PendingChatImage
import com.qranger.ecommerceagent.feature.chat.PendingChatImageSource
import com.qranger.ecommerceagent.core.designsystem.component.NectarPalette
import com.qranger.ecommerceagent.core.designsystem.component.NectarSkeletonBlock
import com.qranger.ecommerceagent.core.designsystem.component.NectarStatusPill
import com.qranger.ecommerceagent.core.designsystem.component.NectarStatusTone
import java.io.File
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

internal sealed interface GuideChatDisplayItem {
    val id: String

    data class Single(
        val item: GuideChatItem,
    ) : GuideChatDisplayItem {
        override val id: String = item.id
    }

    data class Recommendation(
        val message: GuideMessage,
        val cardsItemId: String,
        val cards: List<GuideProductCard>,
    ) : GuideChatDisplayItem {
        override val id: String = "${message.id}-$cardsItemId"
    }
}

internal fun buildGuideChatDisplayItems(items: List<GuideChatItem>): List<GuideChatDisplayItem> {
    val result = mutableListOf<GuideChatDisplayItem>()
    var index = 0
    while (index < items.size) {
        val item = items[index]
        val next = items.getOrNull(index + 1)
        if (
            item is GuideChatItem.Message &&
            item.message.role == GuideMessageRole.ASSISTANT &&
            next is GuideChatItem.ProductCards &&
            next.cards.isNotEmpty()
        ) {
            result += GuideChatDisplayItem.Recommendation(
                message = item.message,
                cardsItemId = next.id,
                cards = next.cards,
            )
            index += 2
        } else {
            if (item !is GuideChatItem.ProductCards || item.cards.isNotEmpty()) {
                result += GuideChatDisplayItem.Single(item)
            }
            index += 1
        }
    }
    return result
}

@Composable
internal fun GuideChatDisplayItemBlock(
    item: GuideChatDisplayItem,
    addingProductId: String?,
    canShowTrace: Boolean,
    onClarificationOptionClicked: (String) -> Unit,
    onClarificationSubmitted: (List<ChatClarificationAnswer>, String) -> Unit,
    onOpenProduct: (String) -> Unit,
    onAddProductToCart: (String) -> Unit,
    onCompareFirstTwoProducts: () -> Unit,
    onOpenTrace: (String) -> Unit,
    onClearFocus: () -> Unit,
    typingMessageId: String?,
    followBottom: Boolean,
) {
    when (item) {
        is GuideChatDisplayItem.Single -> GuideChatItemBlock(
            item = item.item,
            addingProductId = addingProductId,
            canShowTrace = canShowTrace,
            onClarificationOptionClicked = onClarificationOptionClicked,
            onClarificationSubmitted = onClarificationSubmitted,
            onOpenProduct = onOpenProduct,
            onAddProductToCart = onAddProductToCart,
            onCompareFirstTwoProducts = onCompareFirstTwoProducts,
            onOpenTrace = onOpenTrace,
            onClearFocus = onClearFocus,
            typingMessageId = typingMessageId,
            followBottom = followBottom,
        )
        is GuideChatDisplayItem.Recommendation -> GuideRecommendationBubble(
            message = item.message,
            cards = item.cards,
            addingProductId = addingProductId,
            canShowTrace = canShowTrace,
            onOpenProduct = onOpenProduct,
            onAddProductToCart = onAddProductToCart,
            onCompareFirstTwoProducts = onCompareFirstTwoProducts,
            onOpenTrace = onOpenTrace,
            onClearFocus = onClearFocus,
            isTyping = item.message.id == typingMessageId,
            followBottom = followBottom,
        )
    }
}

@Composable
private fun GuideChatItemBlock(
    item: GuideChatItem,
    addingProductId: String?,
    canShowTrace: Boolean,
    onClarificationOptionClicked: (String) -> Unit,
    onClarificationSubmitted: (List<ChatClarificationAnswer>, String) -> Unit,
    onOpenProduct: (String) -> Unit,
    onAddProductToCart: (String) -> Unit,
    onCompareFirstTwoProducts: () -> Unit,
    onOpenTrace: (String) -> Unit,
    onClearFocus: () -> Unit,
    typingMessageId: String?,
    followBottom: Boolean,
) {
    when (item) {
        is GuideChatItem.Message -> GuideMessageBubble(
            message = item.message,
            canShowTrace = canShowTrace,
            onOpenTrace = onOpenTrace,
            onClearFocus = onClearFocus,
            isTyping = item.message.role == GuideMessageRole.ASSISTANT && item.message.id == typingMessageId,
            followBottom = followBottom,
        )
        is GuideChatItem.ProductCards -> GuideRecommendationBubble(
            message = null,
            cards = item.cards,
            addingProductId = addingProductId,
            canShowTrace = canShowTrace,
            onOpenProduct = onOpenProduct,
            onAddProductToCart = onAddProductToCart,
            onCompareFirstTwoProducts = onCompareFirstTwoProducts,
            onOpenTrace = onOpenTrace,
            onClearFocus = onClearFocus,
            isTyping = false,
            followBottom = followBottom,
        )
        is GuideChatItem.Clarification -> GuideClarificationOptions(
            question = item.question,
            options = item.options,
            groups = item.groups,
            onOptionClicked = onClarificationOptionClicked,
            onSubmit = onClarificationSubmitted,
        )
        is GuideChatItem.CompareTable -> GuideCompareTable(
            columns = item.columns,
            rows = item.rows,
            conclusion = item.conclusion,
        )
        is GuideChatItem.CartSummary -> GuideCartSummaryBubble(cart = item.cart, onOpenProduct = onOpenProduct)
    }
}

@Composable
private fun GuideCartSummaryBubble(
    cart: Cart,
    onOpenProduct: (String) -> Unit,
) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.Start,
    ) {
        Surface(
            color = NectarPalette.AssistantBubble,
            shape = RoundedCornerShape(12.dp),
            modifier = Modifier
                .widthIn(max = 720.dp)
                .fillMaxWidth(0.98f),
            shadowElevation = 0.dp,
        ) {
            Column(
                modifier = Modifier.padding(horizontal = 16.dp, vertical = 14.dp),
                verticalArrangement = Arrangement.spacedBy(10.dp),
            ) {
                Text(
                    text = "购物车内容",
                    style = MaterialTheme.typography.titleSmall,
                    color = NectarPalette.Ink,
                    fontWeight = FontWeight.SemiBold,
                )
                if (cart.items.isEmpty()) {
                    Text(
                        text = "你的购物车目前是空的。",
                        style = MaterialTheme.typography.bodyMedium,
                        color = NectarPalette.Muted,
                    )
                } else {
                    cart.items.forEach { item ->
                        GuideCartSummaryItemCard(
                            item = item,
                            onOpenProduct = { onOpenProduct(item.productId) },
                        )
                    }
                }
                HorizontalDivider(color = NectarPalette.Divider.copy(alpha = 0.6f))
                Text(
                    text = "共 ${cart.totalQuantity} 件，合计 ¥${"%.2f".format(cart.totalAmount)}",
                    style = MaterialTheme.typography.bodyMedium,
                    color = NectarPalette.Ink,
                    fontWeight = FontWeight.SemiBold,
                )
            }
        }
    }
}

@Composable
private fun GuideCartSummaryItemCard(
    item: CartItem,
    onOpenProduct: () -> Unit,
) {
    Surface(
        modifier = Modifier
            .fillMaxWidth()
            .clickable(onClick = onOpenProduct),
        shape = RoundedCornerShape(12.dp),
        color = Color.White,
        shadowElevation = 0.dp,
        border = BorderStroke(1.dp, NectarPalette.Divider.copy(alpha = 0.58f)),
    ) {
        Row(
            modifier = Modifier.padding(10.dp),
            horizontalArrangement = Arrangement.spacedBy(10.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Box(
                modifier = Modifier
                    .size(72.dp)
                    .clip(RoundedCornerShape(8.dp))
                    .background(NectarPalette.Search),
                contentAlignment = Alignment.Center,
            ) {
                if (item.imageUrl.isNullOrBlank()) {
                    Text("暂无图片", color = NectarPalette.Muted, style = MaterialTheme.typography.labelSmall)
                } else {
                    SubcomposeAsyncImage(
                        model = item.imageUrl,
                        contentDescription = item.name,
                        modifier = Modifier.fillMaxSize(),
                        contentScale = ContentScale.Fit,
                        loading = { NectarSkeletonBlock(modifier = Modifier.fillMaxSize()) },
                        error = {
                            Text("图片加载失败", color = NectarPalette.Muted, style = MaterialTheme.typography.labelSmall)
                        },
                    )
                }
            }
            Column(
                modifier = Modifier.weight(1f),
                verticalArrangement = Arrangement.spacedBy(5.dp),
            ) {
                Text(
                    text = item.name,
                    color = NectarPalette.Ink,
                    style = MaterialTheme.typography.bodyMedium,
                    fontWeight = FontWeight.SemiBold,
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis,
                )
                Text(
                    text = String.format(Locale.CHINA, "单价 ¥%.2f  ×%d", item.price, item.quantity),
                    color = NectarPalette.Muted,
                    style = MaterialTheme.typography.bodySmall,
                )
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Text(
                        text = String.format(Locale.CHINA, "小计 ¥%.2f", item.price * item.quantity),
                        color = NectarPalette.Green,
                        style = MaterialTheme.typography.titleSmall,
                        fontWeight = FontWeight.Bold,
                    )
                    Text(
                        text = "查看商品",
                        color = NectarPalette.Green,
                        style = MaterialTheme.typography.labelMedium,
                        fontWeight = FontWeight.SemiBold,
                    )
                }
            }
        }
    }
}

@OptIn(ExperimentalFoundationApi::class)
@Composable
private fun GuideRecommendationBubble(
    message: GuideMessage?,
    cards: List<GuideProductCard>,
    addingProductId: String?,
    canShowTrace: Boolean,
    onOpenProduct: (String) -> Unit,
    onAddProductToCart: (String) -> Unit,
    onCompareFirstTwoProducts: () -> Unit,
    onOpenTrace: (String) -> Unit,
    onClearFocus: () -> Unit,
    isTyping: Boolean,
    followBottom: Boolean,
) {
    if (cards.isEmpty()) return
    val bubbleRequester = remember { BringIntoViewRequester() }

    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.Start,
    ) {
        Surface(
            color = NectarPalette.AssistantBubble,
            shape = RoundedCornerShape(12.dp),
            modifier = Modifier
                .widthIn(max = 720.dp)
                .fillMaxWidth(0.98f)
                .bringIntoViewRequester(bubbleRequester)
                .clickable(onClick = onClearFocus),
            shadowElevation = 0.dp,
        ) {
            Column(
                modifier = Modifier.padding(horizontal = 16.dp, vertical = 15.dp),
                verticalArrangement = Arrangement.spacedBy(16.dp),
            ) {
                val summary = message?.content?.trim().orEmpty()
                val recommendationTexts = cards.mapIndexed { index, card ->
                    recommendationTextForCard(card = card, index = index, llmSummary = summary)
                }
                val intro = recommendationIntro(
                    summary = summary,
                    hasPerCardLlmReason = recommendationTexts.any { it.fromLlm },
                )
                if (intro.isNotBlank()) {
                    AssistantMarkdownText(
                        messageId = message?.id ?: "recommendation-${cards.firstOrNull()?.productId.orEmpty()}",
                        raw = intro,
                        isTyping = isTyping,
                        followBottom = followBottom,
                        style = MaterialTheme.typography.bodyLarge.copy(lineHeight = 24.sp),
                        color = NectarPalette.Ink,
                        bringIntoViewRequester = bubbleRequester,
                    )
                }
                cards.forEachIndexed { index, card ->
                    val recommendationText = recommendationTexts[index]
                    GuideRecommendationProductBlock(
                        index = index,
                        card = card,
                        title = recommendationText.title,
                        reason = recommendationText.reason,
                        isAdding = addingProductId == card.productId,
                        onClick = {
                            onClearFocus()
                            onOpenProduct(card.productId)
                        },
                        onAddToCart = {
                            onClearFocus()
                            onAddProductToCart(card.productId)
                        },
                    )
                }
                if (cards.size >= 2) {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.End,
                    ) {
                        NectarStatusPill(
                            text = "对比前两款",
                            tone = NectarStatusTone.Info,
                            modifier = Modifier.clickable {
                                onClearFocus()
                                onCompareFirstTwoProducts()
                            },
                        )
                    }
                }
                val trace = message?.traceId
                if (canShowTrace && !trace.isNullOrBlank()) {
                    Text(
                        text = "trace:${trace.takeLast(6)}",
                        style = MaterialTheme.typography.labelSmall,
                        color = NectarPalette.Green,
                        modifier = Modifier
                            .clip(RoundedCornerShape(12.dp))
                            .clickable {
                                onClearFocus()
                                onOpenTrace(trace)
                            }
                            .padding(horizontal = 6.dp, vertical = 2.dp),
                    )
                }
            }
        }
    }
}

@Composable
private fun SentMessageImageStrip(
    attachments: List<GuideMessageAttachment>,
) {
    Row(
        modifier = Modifier
            .widthIn(max = 282.dp)
            .horizontalScroll(rememberScrollState()),
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        attachments.filter { it.type == "image" && it.url.isNotBlank() }.forEach { attachment ->
            AsyncImage(
                model = attachment.url,
                contentDescription = "已发送图片",
                modifier = Modifier
                    .size(112.dp)
                    .clip(RoundedCornerShape(8.dp))
                    .background(Color.White)
                    .border(1.dp, NectarPalette.Divider.copy(alpha = 0.5f), RoundedCornerShape(8.dp)),
                contentScale = ContentScale.Crop,
            )
        }
    }
}

@OptIn(ExperimentalFoundationApi::class)
@Composable
internal fun GuideMessageBubble(
    message: GuideMessage,
    canShowTrace: Boolean = false,
    onOpenTrace: (String) -> Unit = {},
    onClearFocus: () -> Unit = {},
    isTyping: Boolean = false,
    followBottom: Boolean = false,
) {
    val isUser = message.role == GuideMessageRole.USER
    val bubbleRequester = remember { BringIntoViewRequester() }
    val color = if (isUser) {
        NectarPalette.UserBubble
    } else {
        NectarPalette.AssistantBubble
    }
    val bubbleModifier = if (isUser) {
        Modifier.widthIn(max = 314.dp)
    } else {
        Modifier
            .widthIn(max = 720.dp)
            .fillMaxWidth(0.98f)
    }

    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = if (isUser) Arrangement.End else Arrangement.Start,
    ) {
        Surface(
            color = color,
            shape = RoundedCornerShape(12.dp),
            modifier = bubbleModifier
                .bringIntoViewRequester(bubbleRequester)
                .combinedClickable(
                    onClick = onClearFocus,
                    onLongClick = {
                        onClearFocus()
                        val trace = message.traceId
                        if (!isUser && canShowTrace && !trace.isNullOrBlank()) {
                            onOpenTrace(trace)
                        }
                    },
                ),
            shadowElevation = 0.dp,
        ) {
            Column(modifier = Modifier.padding(horizontal = 16.dp, vertical = 14.dp)) {
                if (isUser) {
                    if (message.attachments.isNotEmpty()) {
                        SentMessageImageStrip(attachments = message.attachments)
                    }
                    if (message.content.isNotBlank() || message.attachments.isEmpty()) {
                        Text(
                            text = message.content.ifBlank { "正在发送..." },
                            style = MaterialTheme.typography.bodyLarge.copy(lineHeight = 23.sp),
                            color = NectarPalette.Ink,
                            modifier = if (message.attachments.isNotEmpty()) Modifier.padding(top = 8.dp) else Modifier,
                        )
                    }
                } else {
                    AssistantMarkdownText(
                        messageId = message.id,
                        raw = message.content,
                        isTyping = isTyping,
                        followBottom = followBottom,
                        style = MaterialTheme.typography.bodyLarge.copy(lineHeight = 24.sp),
                        color = NectarPalette.Ink,
                        bringIntoViewRequester = bubbleRequester,
                    )
                }
                val trace = message.traceId
                if (!isUser && canShowTrace && !trace.isNullOrBlank()) {
                    Text(
                        text = "trace:${trace.takeLast(6)}",
                        style = MaterialTheme.typography.labelSmall,
                        color = NectarPalette.Green,
                        modifier = Modifier
                            .padding(top = 6.dp)
                            .clip(RoundedCornerShape(12.dp))
                            .clickable {
                                onClearFocus()
                                onOpenTrace(trace)
                            }
                            .padding(horizontal = 6.dp, vertical = 2.dp),
                    )
                }
            }
        }
    }
}

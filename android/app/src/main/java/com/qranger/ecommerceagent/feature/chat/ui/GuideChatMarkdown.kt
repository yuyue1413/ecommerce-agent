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

@OptIn(ExperimentalFoundationApi::class)
@Composable
internal fun AssistantMarkdownText(
    messageId: String,
    raw: String,
    isTyping: Boolean,
    followBottom: Boolean,
    style: TextStyle,
    color: Color,
    bringIntoViewRequester: BringIntoViewRequester,
    modifier: Modifier = Modifier,
) {
    val fullText = normalizeAssistantMessageText(raw.ifBlank { "正在生成..." })
    val latestFullText by rememberUpdatedState(fullText)
    val latestFollowBottom by rememberUpdatedState(followBottom)
    var visibleCount by remember(messageId) {
        mutableIntStateOf(if (isTyping) 0 else fullText.length)
    }
    val transition = rememberInfiniteTransition(label = "assistant_cursor")
    val cursorAlpha by transition.animateFloat(
        initialValue = 1f,
        targetValue = 0.12f,
        animationSpec = infiniteRepeatable(
            animation = tween(durationMillis = 520),
            repeatMode = RepeatMode.Reverse,
        ),
        label = "assistant_cursor_alpha",
    )

    LaunchedEffect(messageId, fullText, isTyping) {
        if (visibleCount > fullText.length) {
            visibleCount = fullText.length
        }
        while (visibleCount < latestFullText.length) {
            val target = latestFullText
            val nextCount = (visibleCount + typewriterStep(target.length - visibleCount))
                .coerceAtMost(target.length)
            visibleCount = nextCount
            if (latestFollowBottom) {
                runCatching { bringIntoViewRequester.bringIntoView() }
            }
            delay(typewriterDelayMillis(target, nextCount))
        }
    }

    val visibleText = fullText.safePrefix(visibleCount)
    val showCursor = isTyping || visibleCount < fullText.length
    Text(
        text = assistantMarkdownText(
            raw = visibleText,
            showCursor = showCursor,
            cursorAlpha = cursorAlpha,
            cursorColor = color,
        ),
        style = style,
        color = color,
        modifier = modifier,
    )
}

internal fun assistantMessageText(raw: String): AnnotatedString {
    val normalized = normalizeAssistantMessageText(raw.ifBlank { "正在生成..." })
    return buildAnnotatedString {
        var index = 0
        while (index < normalized.length) {
            val boldStart = normalized.indexOf("**", startIndex = index)
            if (boldStart < 0) {
                append(normalized.substring(index))
                break
            }
            val boldEnd = normalized.indexOf("**", startIndex = boldStart + 2)
            if (boldEnd < 0) {
                append(normalized.substring(index))
                break
            }
            append(normalized.substring(index, boldStart))
            val boldText = normalized.substring(boldStart + 2, boldEnd)
            if (boldText.isNotBlank()) {
                withStyle(SpanStyle(fontWeight = FontWeight.SemiBold)) {
                    append(boldText)
                }
            }
            index = boldEnd + 2
        }
    }
}

private fun normalizeAssistantMessageText(raw: String): String {
    val source = raw.trim()
    if (source.isBlank()) return "正在生成..."
    val numberedPattern = Regex("""\s+([1-9]\d?[、.．]\s*)""")
    val normalized = numberedPattern.replace(source) { match ->
        val prefixStart = match.range.first
        if (prefixStart == 0 || source.getOrNull(prefixStart - 1) == '\n') {
            match.value
        } else {
            "\n${match.groupValues[1]}"
        }
    }
    return normalized
        .replace(Regex("""\n{3,}"""), "\n\n")
        .trim()
}

private fun assistantMarkdownText(
    raw: String,
    showCursor: Boolean,
    cursorAlpha: Float,
    cursorColor: Color,
): AnnotatedString {
    return buildAnnotatedString {
        var inCodeBlock = false
        val lines = raw.lines()
        lines.forEachIndexed { index, line ->
            val trimmed = line.trim()
            if (trimmed.startsWith("```")) {
                inCodeBlock = !inCodeBlock
            } else if (inCodeBlock) {
                appendStyledMarkdown(
                    line,
                    SpanStyle(
                        fontFamily = FontFamily.Monospace,
                        background = NectarPalette.Search,
                    ),
                )
            } else {
                appendMarkdownLine(line)
            }
            if (index < lines.lastIndex) {
                append("\n")
            }
        }
        if (showCursor) {
            withStyle(SpanStyle(color = cursorColor.copy(alpha = cursorAlpha))) {
                append("|")
            }
        }
    }
}

private fun AnnotatedString.Builder.appendMarkdownLine(line: String) {
    val heading = Regex("""^\s*(#{1,4})\s+(.+)$""").matchEntire(line)
    if (heading != null) {
        appendInlineMarkdown(
            text = heading.groupValues[2],
            style = SpanStyle(fontWeight = FontWeight.Bold),
        )
        return
    }

    val bullet = Regex("""^(\s*)[-*+]\s+(.+)$""").matchEntire(line)
    if (bullet != null) {
        append(bullet.groupValues[1])
        append("\u2022 ")
        appendInlineMarkdown(bullet.groupValues[2])
        return
    }

    val ordered = Regex("""^(\s*)(\d+)[.)、．]\s+(.+)$""").matchEntire(line)
    if (ordered != null) {
        append(ordered.groupValues[1])
        append("${ordered.groupValues[2]}. ")
        appendInlineMarkdown(ordered.groupValues[3])
        return
    }

    val quote = Regex("""^\s*>\s+(.+)$""").matchEntire(line)
    if (quote != null) {
        appendStyledMarkdown("│ ", SpanStyle(color = NectarPalette.Green))
        appendInlineMarkdown(
            text = quote.groupValues[1],
            style = SpanStyle(color = NectarPalette.Muted),
        )
        return
    }

    appendInlineMarkdown(line)
}

private fun AnnotatedString.Builder.appendInlineMarkdown(
    text: String,
    style: SpanStyle = SpanStyle(),
) {
    var index = 0
    while (index < text.length) {
        when {
            text.startsWith("**", index) -> {
                val end = text.indexOf("**", startIndex = index + 2)
                if (end > index + 2) {
                    appendInlineMarkdown(
                        text = text.substring(index + 2, end),
                        style = style.merge(SpanStyle(fontWeight = FontWeight.SemiBold)),
                    )
                    index = end + 2
                } else {
                    appendStyledMarkdown("**", style)
                    index += 2
                }
            }
            text.startsWith("__", index) -> {
                val end = text.indexOf("__", startIndex = index + 2)
                if (end > index + 2) {
                    appendInlineMarkdown(
                        text = text.substring(index + 2, end),
                        style = style.merge(SpanStyle(fontWeight = FontWeight.SemiBold)),
                    )
                    index = end + 2
                } else {
                    appendStyledMarkdown("__", style)
                    index += 2
                }
            }
            text[index] == '`' -> {
                val end = text.indexOf('`', startIndex = index + 1)
                if (end > index + 1) {
                    appendStyledMarkdown(
                        text = text.substring(index + 1, end),
                        style = style.merge(
                            SpanStyle(
                                fontFamily = FontFamily.Monospace,
                                background = NectarPalette.Search,
                            ),
                        ),
                    )
                    index = end + 1
                } else {
                    appendStyledMarkdown("`", style)
                    index += 1
                }
            }
            text[index] == '*' -> {
                val end = text.indexOf('*', startIndex = index + 1)
                if (end > index + 1) {
                    appendInlineMarkdown(
                        text = text.substring(index + 1, end),
                        style = style.merge(SpanStyle(fontStyle = FontStyle.Italic)),
                    )
                    index = end + 1
                } else {
                    appendStyledMarkdown("*", style)
                    index += 1
                }
            }
            else -> {
                val nextMarker = nextMarkdownMarkerIndex(text, index)
                val end = if (nextMarker >= 0) nextMarker else text.length
                appendStyledMarkdown(text.substring(index, end), style)
                index = end
            }
        }
    }
}

private fun AnnotatedString.Builder.appendStyledMarkdown(text: String, style: SpanStyle) {
    if (style == SpanStyle()) {
        append(text)
    } else {
        withStyle(style) {
            append(text)
        }
    }
}

private fun nextMarkdownMarkerIndex(text: String, start: Int): Int {
    val indexes = listOf(
        text.indexOf("**", startIndex = start),
        text.indexOf("__", startIndex = start),
        text.indexOf('`', startIndex = start),
        text.indexOf('*', startIndex = start),
    ).filter { it >= 0 }
    return indexes.minOrNull() ?: -1
}

private fun typewriterStep(backlog: Int): Int =
    when {
        backlog > 180 -> 10
        backlog > 80 -> 6
        backlog > 32 -> 3
        else -> 1
    }

private fun typewriterDelayMillis(text: String, nextCount: Int): Long {
    val last = text.getOrNull(nextCount - 1)
    return when {
        last == '\n' -> 72L
        last != null && last in "。！？!?；;" -> 86L
        last != null && last in "，,、" -> 42L
        else -> 18L
    }
}

private fun String.safePrefix(length: Int): String {
    val end = length.coerceIn(0, this.length)
    if (end == 0) return ""
    val safeEnd = if (Character.isHighSurrogate(this[end - 1])) end - 1 else end
    return substring(0, safeEnd)
}

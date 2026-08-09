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

@Composable
internal fun NectarCenteredTopBar(
    title: String,
    modifier: Modifier = Modifier,
    titleStartPadding: androidx.compose.ui.unit.Dp = 16.dp,
    navigationIcon: @Composable () -> Unit = {},
) {
    Box(
        modifier = modifier
            .fillMaxWidth()
            .background(Color.White)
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
                .padding(start = titleStartPadding, end = titleStartPadding),
            textAlign = TextAlign.Center,
            color = NectarPalette.Ink,
            style = MaterialTheme.typography.titleLarge,
            fontWeight = FontWeight.SemiBold,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
        )
    }
}

@Composable
internal fun ChatComposer(
    inputText: String,
    inputMode: ChatInputMode,
    pendingImages: List<PendingChatImage>,
    composerMessage: String?,
    isSending: Boolean,
    onInputChanged: (String) -> Unit,
    onToggleInputMode: () -> Unit,
    onSendClicked: () -> Unit,
    onStopClicked: () -> Unit,
    onCameraClicked: () -> Unit,
    onGalleryClicked: () -> Unit,
    onVoiceInputClicked: () -> Unit,
    onPendingImageRemoved: (String) -> Unit,
    collapseRequest: Int,
) {
    val hasText = inputText.isNotBlank()
    val focusManager = LocalFocusManager.current
    val inputFocusRequester = remember { FocusRequester() }
    var composerExpanded by remember { mutableStateOf(false) }
    val isTextMode = inputMode != ChatInputMode.VOICE
    val isFocusExpanded = composerExpanded && isTextMode
    val expandForTextInput: (Boolean) -> Unit = { focused ->
        if (focused) {
            composerExpanded = true
        }
    }
    val sendAndCollapse = {
        // 发送成功由 ViewModel 继续处理；这里先收起焦点和键盘，避免发送后光标悬停闪烁。
        focusManager.clearFocus(force = true)
        composerExpanded = false
        onSendClicked()
    }
    LaunchedEffect(inputMode) {
        if (inputMode == ChatInputMode.VOICE) {
            // 切到语音模式时文字输入框不再是主操作区，主动释放焦点。
            focusManager.clearFocus(force = true)
            composerExpanded = false
        }
    }
    LaunchedEffect(collapseRequest) {
        if (collapseRequest > 0) {
            // 外部列表触摸、抽屉打开等场景会递增 collapseRequest，用它统一关闭光标和键盘。
            focusManager.clearFocus(force = true)
            composerExpanded = false
        }
    }
    LaunchedEffect(isFocusExpanded) {
        if (isFocusExpanded) {
            inputFocusRequester.requestFocus()
        }
    }
    val inputWeight by animateFloatAsState(
        targetValue = if (isFocusExpanded) 1.45f else 1f,
        animationSpec = spring(
            dampingRatio = Spring.DampingRatioMediumBouncy,
            stiffness = Spring.StiffnessLow,
        ),
        label = "composerInputWeight",
    )
    val horizontalInset by animateDpAsState(
        targetValue = if (isFocusExpanded) 0.dp else 10.dp,
        animationSpec = spring(
            dampingRatio = Spring.DampingRatioNoBouncy,
            stiffness = Spring.StiffnessMedium,
        ),
        label = "composerHorizontalInset",
    )
    val maxWidth by animateDpAsState(
        targetValue = if (isFocusExpanded) 840.dp else 676.dp,
        animationSpec = spring(
            dampingRatio = Spring.DampingRatioNoBouncy,
            stiffness = Spring.StiffnessMedium,
        ),
        label = "composerMaxWidth",
    )
    val cornerRadius by animateDpAsState(
        targetValue = if (isFocusExpanded) 12.dp else 16.dp,
        animationSpec = spring(
            dampingRatio = Spring.DampingRatioNoBouncy,
            stiffness = Spring.StiffnessMedium,
        ),
        label = "composerCornerRadius",
    )
    val minComposerHeight by animateDpAsState(
        targetValue = if (isFocusExpanded) 104.dp else 58.dp,
        animationSpec = spring(
            dampingRatio = Spring.DampingRatioNoBouncy,
            stiffness = Spring.StiffnessMedium,
        ),
        label = "composerMinHeight",
    )
    val composerShadow by animateDpAsState(
        targetValue = if (isFocusExpanded) 4.dp else 0.25.dp,
        animationSpec = spring(
            dampingRatio = Spring.DampingRatioNoBouncy,
            stiffness = Spring.StiffnessMedium,
        ),
        label = "composerShadow",
    )
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .navigationBarsPadding()
            .padding(bottom = if (isFocusExpanded) 10.dp else 6.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(6.dp),
    ) {
        if (pendingImages.isNotEmpty()) {
            PendingImagePreviewStrip(
                images = pendingImages,
                onRemove = onPendingImageRemoved,
            )
        }
        if (!composerMessage.isNullOrBlank()) {
            Text(
                text = composerMessage,
                color = NectarPalette.Muted,
                style = MaterialTheme.typography.bodySmall,
                modifier = Modifier.padding(horizontal = 12.dp),
            )
        }
        Surface(
            modifier = Modifier
                .padding(horizontal = horizontalInset)
                .widthIn(max = maxWidth)
                .fillMaxWidth()
                .heightIn(min = minComposerHeight),
            shape = RoundedCornerShape(cornerRadius),
            color = NectarPalette.Surface,
            border = BorderStroke(1.dp, NectarPalette.Divider.copy(alpha = 0.34f)),
            shadowElevation = composerShadow,
            tonalElevation = 0.dp,
        ) {
            if (isFocusExpanded) {
                Column(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(horizontal = 8.dp, vertical = 8.dp),
                    verticalArrangement = Arrangement.spacedBy(2.dp),
                ) {
                    ComposerTextField(
                        inputText = inputText,
                        onInputChanged = onInputChanged,
                        inputFocusRequester = inputFocusRequester,
                        onFocusedChanged = expandForTextInput,
                        modifier = Modifier
                            .fillMaxWidth()
                            .heightIn(min = 46.dp, max = 128.dp),
                    )
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.spacedBy(6.dp),
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        ComposerActionButton(
                            icon = Icons.Filled.KeyboardVoice,
                            contentDescription = "切换语音输入",
                            onClick = onToggleInputMode,
                            enabled = !isSending,
                        )
                        Spacer(modifier = Modifier.weight(1f))
                        ComposerTrailingActions(
                            hasText = hasText,
                            isSending = isSending,
                            compact = false,
                            showCameraWhenHasText = true,
                            onSendClicked = sendAndCollapse,
                            onStopClicked = onStopClicked,
                            onCameraClicked = onCameraClicked,
                            onGalleryClicked = onGalleryClicked,
                        )
                    }
                }
            } else {
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .padding(horizontal = 8.dp, vertical = 8.dp),
                    horizontalArrangement = Arrangement.spacedBy(6.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    ComposerActionButton(
                        icon = if (inputMode == ChatInputMode.VOICE) Icons.Filled.Keyboard else Icons.Filled.KeyboardVoice,
                        contentDescription = if (inputMode == ChatInputMode.VOICE) "切换文字输入" else "切换语音输入",
                        onClick = onToggleInputMode,
                        enabled = !isSending,
                        active = inputMode == ChatInputMode.VOICE,
                    )

                    if (inputMode == ChatInputMode.VOICE) {
                        Box(
                            modifier = Modifier
                                .weight(1f)
                                .height(46.dp)
                                .clip(RoundedCornerShape(12.dp))
                                .background(NectarPalette.Search)
                                .clickable(enabled = !isSending, onClick = onVoiceInputClicked)
                                .padding(horizontal = 16.dp),
                            contentAlignment = Alignment.CenterStart,
                        ) {
                            Text(
                                text = "点击开始语音转文字",
                                color = NectarPalette.Muted,
                                style = MaterialTheme.typography.bodyMedium,
                                maxLines = 1,
                                overflow = TextOverflow.Ellipsis,
                            )
                        }
                    } else {
                        ComposerTextField(
                            inputText = inputText,
                            onInputChanged = onInputChanged,
                            inputFocusRequester = inputFocusRequester,
                            onFocusedChanged = expandForTextInput,
                            modifier = Modifier
                                .weight(inputWeight)
                                .heightIn(min = 46.dp, max = 128.dp),
                        )
                    }

                    ComposerTrailingActions(
                        hasText = hasText,
                        isSending = isSending,
                        compact = false,
                        onSendClicked = sendAndCollapse,
                        onStopClicked = onStopClicked,
                        onCameraClicked = onCameraClicked,
                        onGalleryClicked = onGalleryClicked,
                    )
                }
            }
        }
    }
}

@Composable
private fun ComposerTextField(
    inputText: String,
    onInputChanged: (String) -> Unit,
    inputFocusRequester: FocusRequester,
    onFocusedChanged: (Boolean) -> Unit,
    modifier: Modifier = Modifier,
) {
    OutlinedTextField(
        value = inputText,
        onValueChange = onInputChanged,
        modifier = modifier
            .focusRequester(inputFocusRequester)
            .onFocusChanged { focusState ->
                onFocusedChanged(focusState.isFocused)
            },
        enabled = true,
        singleLine = false,
        minLines = 1,
        maxLines = 4,
        placeholder = { Text(text = "发消息或描述图片...") },
        shape = RoundedCornerShape(12.dp),
        colors = OutlinedTextFieldDefaults.colors(
            focusedContainerColor = Color.Transparent,
            unfocusedContainerColor = Color.Transparent,
            disabledContainerColor = Color.Transparent,
            focusedBorderColor = Color.Transparent,
            unfocusedBorderColor = Color.Transparent,
            cursorColor = NectarPalette.Green,
        ),
    )
}

@Composable
private fun ComposerTrailingActions(
    hasText: Boolean,
    isSending: Boolean,
    compact: Boolean,
    showCameraWhenHasText: Boolean = false,
    onSendClicked: () -> Unit,
    onStopClicked: () -> Unit,
    onCameraClicked: () -> Unit,
    onGalleryClicked: () -> Unit,
) {
    if (isSending) {
        ComposerActionButton(
            icon = Icons.Filled.Close,
            contentDescription = "停止回答",
            onClick = onStopClicked,
            enabled = true,
            active = true,
            danger = true,
        )
    } else if (hasText) {
        if (showCameraWhenHasText) {
            ComposerActionButton(
                icon = Icons.Filled.PhotoCamera,
                contentDescription = "拍照",
                onClick = onCameraClicked,
                enabled = true,
            )
        }
        AnimatedVisibility(
            visible = !compact,
            enter = fadeIn(animationSpec = tween(durationMillis = 120)) +
                expandHorizontally(expandFrom = Alignment.End),
            exit = fadeOut(animationSpec = tween(durationMillis = 90)) +
                shrinkHorizontally(shrinkTowards = Alignment.End),
        ) {
            ComposerActionButton(
                icon = Icons.Filled.Add,
                contentDescription = "选择图片",
                onClick = onGalleryClicked,
                enabled = true,
            )
        }
        ComposerActionButton(
            icon = Icons.AutoMirrored.Filled.Send,
            contentDescription = "发送",
            onClick = onSendClicked,
            enabled = true,
            active = true,
        )
    } else {
        AnimatedVisibility(
            visible = !compact,
            enter = fadeIn(animationSpec = tween(durationMillis = 120)) +
                expandHorizontally(expandFrom = Alignment.End),
            exit = fadeOut(animationSpec = tween(durationMillis = 90)) +
                shrinkHorizontally(shrinkTowards = Alignment.End),
        ) {
            Row(
                horizontalArrangement = Arrangement.spacedBy(6.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                ComposerActionButton(
                    icon = Icons.Filled.PhotoCamera,
                    contentDescription = "拍照",
                    onClick = onCameraClicked,
                    enabled = true,
                )
                ComposerActionButton(
                    icon = Icons.Filled.Add,
                    contentDescription = "选择图片",
                    onClick = onGalleryClicked,
                    enabled = true,
                )
            }
        }
    }
}

@Composable
private fun PendingImagePreviewStrip(
    images: List<PendingChatImage>,
    onRemove: (String) -> Unit,
) {
    LazyRow(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        items(images, key = { it.id }) { image ->
            PendingImagePreview(
                image = image,
                onRemove = { onRemove(image.id) },
            )
        }
    }
}

@Composable
private fun PendingImagePreview(
    image: PendingChatImage,
    onRemove: () -> Unit,
) {
    Box(
        modifier = Modifier
            .size(76.dp)
            .clip(RoundedCornerShape(8.dp))
            .background(NectarPalette.Surface)
            .border(1.dp, NectarPalette.Divider.copy(alpha = 0.8f), RoundedCornerShape(8.dp)),
    ) {
        AsyncImage(
            model = image.uri,
            contentDescription = if (image.source == PendingChatImageSource.CAMERA) "拍照图片" else "图库图片",
            modifier = Modifier.fillMaxSize(),
            contentScale = ContentScale.Crop,
        )
        Box(
            modifier = Modifier
                .align(Alignment.TopEnd)
                .padding(4.dp)
                .size(22.dp)
                .clip(RoundedCornerShape(11.dp))
                .background(NectarPalette.Ink.copy(alpha = 0.72f))
                .clickable(onClick = onRemove),
            contentAlignment = Alignment.Center,
        ) {
            Icon(
                imageVector = Icons.Filled.Close,
                contentDescription = "移除图片",
                tint = Color.White,
                modifier = Modifier.size(14.dp),
            )
        }
    }
}

@Composable
private fun ComposerActionButton(
    icon: ImageVector,
    contentDescription: String,
    onClick: () -> Unit,
    enabled: Boolean = true,
    active: Boolean = false,
    danger: Boolean = false,
) {
    val background = when {
        active && danger -> MaterialTheme.colorScheme.error
        active -> NectarPalette.Green
        enabled -> Color.Transparent
        else -> NectarPalette.Search
    }
    val tint = when {
        active -> Color.White
        enabled -> NectarPalette.Ink
        else -> NectarPalette.Muted
    }
    Box(
        modifier = Modifier
            .size(40.dp)
            .clip(RoundedCornerShape(20.dp))
            .background(background)
            .clickable(enabled = enabled, onClick = onClick),
        contentAlignment = Alignment.Center,
    ) {
        Icon(
            imageVector = icon,
            contentDescription = contentDescription,
            tint = tint,
            modifier = Modifier.size(23.dp),
        )
    }
}

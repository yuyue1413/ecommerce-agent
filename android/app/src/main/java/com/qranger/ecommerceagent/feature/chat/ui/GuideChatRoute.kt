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
fun GuideChatRoute(
    onOpenProduct: (String) -> Unit,
    onOpenExplore: () -> Unit,
    onOpenCart: () -> Unit,
    onOpenCheckout: () -> Unit,
    onOpenAccount: () -> Unit,
    viewModel: GuideChatViewModel = viewModel(),
) {
    val uiState by viewModel.uiState.collectAsState()
    val listState = rememberLazyListState()
    val drawerState = rememberDrawerState(initialValue = DrawerValue.Closed)
    val scope = rememberCoroutineScope()
    val context = LocalContext.current
    var pendingCameraUri by rememberSaveable { mutableStateOf<String?>(null) }
    var autoFollowBottom by remember { mutableStateOf(true) }
    val displayItems = remember(uiState.chatItems) { buildGuideChatDisplayItems(uiState.chatItems) }

    val cameraLauncher = rememberLauncherForActivityResult(ActivityResultContracts.TakePicture()) { success ->
        val uri = pendingCameraUri
        if (success && !uri.isNullOrBlank()) {
            viewModel.handleIntent(GuideChatIntent.PendingImageAdded(uri, PendingChatImageSource.CAMERA))
        } else if (!success) {
            viewModel.handleIntent(GuideChatIntent.ComposerNoticeShown("未完成拍照。"))
        }
        pendingCameraUri = null
    }
    val galleryLauncher = rememberLauncherForActivityResult(ActivityResultContracts.PickVisualMedia()) { uri ->
        if (uri != null) {
            viewModel.handleIntent(GuideChatIntent.PendingImageAdded(uri.toString(), PendingChatImageSource.GALLERY))
        }
    }
    val speechLauncher = rememberLauncherForActivityResult(ActivityResultContracts.StartActivityForResult()) { result ->
        if (result.resultCode == Activity.RESULT_OK) {
            val spokenText = result.data
                ?.getStringArrayListExtra(RecognizerIntent.EXTRA_RESULTS)
                ?.firstOrNull()
            if (spokenText.isNullOrBlank()) {
                viewModel.handleIntent(GuideChatIntent.ComposerNoticeShown("没有识别到语音内容。"))
            } else {
                viewModel.handleIntent(GuideChatIntent.VoiceInputResult(spokenText))
            }
        } else {
            viewModel.handleIntent(GuideChatIntent.ComposerNoticeShown("语音输入已取消。"))
        }
    }

    LaunchedEffect(Unit) {
        viewModel.handleIntent(GuideChatIntent.RefreshIdentity)
        viewModel.handleIntent(GuideChatIntent.RefreshHistorySessions)
    }

    LaunchedEffect(drawerState.isOpen) {
        if (drawerState.isOpen) {
            viewModel.handleIntent(GuideChatIntent.RefreshHistorySessions)
        }
    }

    LaunchedEffect(uiState.checkoutNavigationTick) {
        if (uiState.checkoutNavigationTick > 0) {
            onOpenCheckout()
            viewModel.handleIntent(GuideChatIntent.CheckoutNavigationHandled)
        }
    }

    LaunchedEffect(uiState.currentLocalSessionId, uiState.historyRevision) {
        autoFollowBottom = true
        viewModel.handleIntent(GuideChatIntent.RefreshHistorySessions)
    }

    LaunchedEffect(listState) {
        snapshotFlow { listState.isScrollInProgress to listState.isScrolledToBottom() }
            .collect { (isScrolling, atBottom) ->
                if (isScrolling) {
                    autoFollowBottom = atBottom
                } else if (atBottom) {
                    autoFollowBottom = true
                }
            }
    }

    LaunchedEffect(uiState.scrollTick, displayItems.lastOrNull()?.id) {
        if (displayItems.isNotEmpty() && autoFollowBottom) {
            val targetIndex = displayItems.lastIndex
            withFrameNanos { }
            runCatching {
                if (uiState.isSending) {
                    listState.scrollToActualBottom(targetIndex, animated = false)
                } else {
                    listState.scrollToActualBottom(targetIndex, animated = true)
                }
            }.onFailure {
                listState.scrollToItem(targetIndex)
            }
        }
    }

    GuideChatScreen(
        displayItems = displayItems,
        sessions = uiState.historySessions,
        currentLocalSessionId = uiState.currentLocalSessionId,
        listState = listState,
        drawerState = drawerState,
        typingMessageId = uiState.activeAssistantMessageId,
        followBottom = autoFollowBottom,
        inputText = uiState.inputText,
        inputMode = uiState.inputMode,
        pendingImages = uiState.pendingImages,
        composerMessage = uiState.composerMessage,
        isSending = uiState.isSending,
        addingProductId = uiState.addingProductId,
        cartFeedbackMessage = uiState.cartFeedbackMessage,
        streamStatusText = uiState.streamStatusText,
        traceId = uiState.traceId,
        canShowTrace = uiState.canShowTrace,
        showTraceTimeline = uiState.showTraceTimeline,
        isTraceLoading = uiState.isTraceLoading,
        traceTimeline = uiState.traceTimeline,
        traceErrorMessage = uiState.traceErrorMessage,
        errorMessage = uiState.errorMessage,
        pendingClarification = uiState.pendingClarification,
        onInputChanged = { viewModel.handleIntent(GuideChatIntent.InputChanged(it)) },
        onToggleInputMode = { viewModel.handleIntent(GuideChatIntent.ToggleInputMode) },
        onSendClicked = { viewModel.handleIntent(GuideChatIntent.SendClicked) },
        onStopClicked = { viewModel.handleIntent(GuideChatIntent.StopGenerationClicked) },
        onCameraClicked = {
            runCatching {
                val uri = createChatCameraImageUri(context)
                pendingCameraUri = uri.toString()
                cameraLauncher.launch(uri)
            }.onFailure {
                pendingCameraUri = null
                viewModel.handleIntent(GuideChatIntent.ComposerNoticeShown("无法打开相机。"))
            }
        },
        onGalleryClicked = {
            runCatching {
                galleryLauncher.launch(
                    PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageOnly),
                )
            }.onFailure {
                viewModel.handleIntent(GuideChatIntent.ComposerNoticeShown("无法打开图库。"))
            }
        },
        onVoiceInputClicked = {
            val intent = Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH).apply {
                putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM)
                putExtra(RecognizerIntent.EXTRA_LANGUAGE, Locale.CHINESE.toLanguageTag())
                putExtra(RecognizerIntent.EXTRA_PROMPT, "说出你的购物需求")
            }
            runCatching {
                speechLauncher.launch(intent)
            }.onFailure {
                viewModel.handleIntent(GuideChatIntent.ComposerNoticeShown("当前设备暂不支持语音输入。"))
            }
        },
        onPendingImageRemoved = { viewModel.handleIntent(GuideChatIntent.PendingImageRemoved(it)) },
        onRetryClicked = { viewModel.handleIntent(GuideChatIntent.RetryClicked) },
        onAddProductToCart = { viewModel.handleIntent(GuideChatIntent.AddProductToCartClicked(it)) },
        onCompareFirstTwoProducts = { viewModel.handleIntent(GuideChatIntent.CompareFirstTwoProductsClicked) },
        onCartFeedbackDismissed = { viewModel.handleIntent(GuideChatIntent.CartFeedbackDismissed) },
        onClarificationOptionClicked = { viewModel.handleIntent(GuideChatIntent.ClarificationOptionClicked(it)) },
        onClarificationSubmitted = { answers, summary ->
            viewModel.handleIntent(GuideChatIntent.ClarificationSubmitted(answers, summary))
        },
        onOpenDrawer = { scope.launch { drawerState.open() } },
        onNewChatClicked = {
            viewModel.handleIntent(GuideChatIntent.NewChatClicked)
            scope.launch {
                drawerState.close()
            }
        },
        onHistorySessionClicked = { localSessionId ->
            viewModel.handleIntent(GuideChatIntent.OpenHistorySession(localSessionId))
            scope.launch {
                drawerState.close()
            }
        },
        onDeleteHistorySessionClicked = { localSessionId ->
            viewModel.handleIntent(GuideChatIntent.DeleteHistorySession(localSessionId))
        },
        onOpenTrace = { viewModel.handleIntent(GuideChatIntent.OpenTraceTimeline(it)) },
        onDismissTrace = { viewModel.handleIntent(GuideChatIntent.DismissTraceTimeline) },
        onOpenProduct = onOpenProduct,
        onOpenExplore = {
            onOpenExplore()
            scope.launch { drawerState.close() }
        },
        onOpenCart = {
            onOpenCart()
            scope.launch { drawerState.close() }
        },
        onOpenAccount = {
            onOpenAccount()
            scope.launch { drawerState.close() }
        },
    )
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun GuideChatScreen(
    displayItems: List<GuideChatDisplayItem>,
    sessions: List<ChatHistorySessionSummaryDto>,
    currentLocalSessionId: String,
    listState: LazyListState,
    drawerState: androidx.compose.material3.DrawerState,
    typingMessageId: String?,
    followBottom: Boolean,
    inputText: String,
    inputMode: ChatInputMode,
    pendingImages: List<PendingChatImage>,
    composerMessage: String?,
    isSending: Boolean,
    addingProductId: String?,
    cartFeedbackMessage: String?,
    streamStatusText: String?,
    traceId: String?,
    canShowTrace: Boolean,
    showTraceTimeline: Boolean,
    isTraceLoading: Boolean,
    traceTimeline: TraceTimeline?,
    traceErrorMessage: String?,
    errorMessage: String?,
    pendingClarification: com.qranger.ecommerceagent.feature.chat.GuidePendingClarification?,
    onInputChanged: (String) -> Unit,
    onToggleInputMode: () -> Unit,
    onSendClicked: () -> Unit,
    onStopClicked: () -> Unit,
    onCameraClicked: () -> Unit,
    onGalleryClicked: () -> Unit,
    onVoiceInputClicked: () -> Unit,
    onPendingImageRemoved: (String) -> Unit,
    onRetryClicked: () -> Unit,
    onAddProductToCart: (String) -> Unit,
    onCompareFirstTwoProducts: () -> Unit,
    onCartFeedbackDismissed: () -> Unit,
    onClarificationOptionClicked: (String) -> Unit,
    onClarificationSubmitted: (List<ChatClarificationAnswer>, String) -> Unit,
    onOpenDrawer: () -> Unit,
    onNewChatClicked: () -> Unit,
    onHistorySessionClicked: (String) -> Unit,
    onDeleteHistorySessionClicked: (String) -> Unit,
    onOpenTrace: (String) -> Unit,
    onDismissTrace: () -> Unit,
    onOpenProduct: (String) -> Unit,
    onOpenExplore: () -> Unit,
    onOpenCart: () -> Unit,
    onOpenAccount: () -> Unit,
) {
    val focusManager = LocalFocusManager.current
    val scrollScope = rememberCoroutineScope()
    var composerDismissRequest by remember { mutableStateOf(0) }
    val density = LocalDensity.current
    val scrollToBottomThresholdPx = remember(density) { with(density) { 160.dp.roundToPx() } }
    val showScrollToBottom by remember(listState, displayItems.size, scrollToBottomThresholdPx) {
        derivedStateOf {
            displayItems.isNotEmpty() && listState.distanceFromBottomPx() > scrollToBottomThresholdPx
        }
    }
    val clearChatFocus = remember(focusManager) {
        {
            focusManager.clearFocus(force = true)
            composerDismissRequest += 1
        }
    }

    ModalNavigationDrawer(
        drawerState = drawerState,
        drawerContent = {
            ChatSessionDrawer(
                sessions = sessions,
                currentLocalSessionId = currentLocalSessionId,
                onNewChatClicked = onNewChatClicked,
                onHistorySessionClicked = onHistorySessionClicked,
                onDeleteHistorySessionClicked = onDeleteHistorySessionClicked,
                onOpenExplore = onOpenExplore,
                onOpenCart = onOpenCart,
                onOpenAccount = onOpenAccount,
            )
        },
    ) {
        Scaffold(
            modifier = Modifier
                .fillMaxSize(),
            containerColor = Color.White,
            topBar = {
                NectarCenteredTopBar(
                    title = "会寻",
                    titleStartPadding = 52.dp,
                    navigationIcon = {
                        IconButton(
                            onClick = {
                                clearChatFocus()
                                onOpenDrawer()
                            },
                        ) {
                            Icon(imageVector = Icons.Filled.Menu, contentDescription = "会话", tint = NectarPalette.Ink)
                        }
                    },
                )
            },
        ) { innerPadding ->
            Column(
                modifier = Modifier
                    .fillMaxSize()
                    .padding(innerPadding)
                    // imePadding 底层使用 WindowInsets.ime，让输入栏跟随软键盘上浮且不被遮挡。
                    .imePadding()
                    .background(Color.White)
                    .padding(horizontal = 14.dp),
                verticalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                Box(
                    modifier = Modifier
                        .weight(1f)
                        .fillMaxWidth()
                        .clearFocusOnChatSurface(clearChatFocus),
                ) {
                    LazyColumn(
                        modifier = Modifier.fillMaxSize(),
                        state = listState,
                        verticalArrangement = Arrangement.spacedBy(10.dp),
                        contentPadding = androidx.compose.foundation.layout.PaddingValues(top = 8.dp, bottom = 2.dp),
                    ) {
                        itemsIndexed(displayItems, key = { index, item -> "$index-${item.id}" }) { _, item ->
                            GuideChatDisplayItemBlock(
                                item = item,
                                addingProductId = addingProductId,
                                canShowTrace = canShowTrace,
                                onClarificationOptionClicked = onClarificationOptionClicked,
                                onClarificationSubmitted = onClarificationSubmitted,
                                onOpenProduct = onOpenProduct,
                                onAddProductToCart = onAddProductToCart,
                                onCompareFirstTwoProducts = onCompareFirstTwoProducts,
                                onOpenTrace = onOpenTrace,
                                onClearFocus = clearChatFocus,
                                typingMessageId = typingMessageId,
                                followBottom = followBottom,
                            )
                        }
                    }

                    if (showScrollToBottom) {
                        Surface(
                            modifier = Modifier
                                .align(Alignment.BottomEnd)
                                .padding(end = 8.dp, bottom = 10.dp)
                                .size(36.dp)
                                .clip(CircleShape)
                                .clickable {
                                    clearChatFocus()
                                    scrollScope.launch {
                                        listState.scrollToActualBottom(displayItems.lastIndex, animated = true)
                                    }
                                },
                            shape = CircleShape,
                            color = Color.White,
                            border = BorderStroke(1.dp, NectarPalette.Divider.copy(alpha = 0.7f)),
                            shadowElevation = 2.dp,
                        ) {
                            Box(
                                modifier = Modifier.fillMaxSize(),
                                contentAlignment = Alignment.Center,
                            ) {
                                Icon(
                                    imageVector = Icons.Filled.KeyboardArrowDown,
                                    contentDescription = "滑动到底部",
                                    tint = NectarPalette.Ink.copy(alpha = 0.72f),
                                    modifier = Modifier.size(20.dp),
                                )
                            }
                        }
                    }
                }

                if (!streamStatusText.isNullOrBlank()) {
                    Text(
                        text = streamStatusText,
                        color = NectarPalette.Muted,
                        style = MaterialTheme.typography.bodySmall,
                        modifier = Modifier.fillMaxWidth(),
                    )
                }

                if (cartFeedbackMessage != null) {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Text(
                            text = cartFeedbackMessage,
                            color = NectarPalette.Green,
                            style = MaterialTheme.typography.bodyMedium,
                            modifier = Modifier.weight(1f),
                        )
                        AssistChip(onClick = onCartFeedbackDismissed, label = { Text("知道了") })
                    }
                }

                if (errorMessage != null) {
                    Row(
                        modifier = Modifier.fillMaxWidth(),
                        horizontalArrangement = Arrangement.SpaceBetween,
                        verticalAlignment = Alignment.CenterVertically,
                    ) {
                        Text(
                            text = errorMessage,
                            color = MaterialTheme.colorScheme.error,
                            style = MaterialTheme.typography.bodyMedium,
                            modifier = Modifier.weight(1f),
                        )
                        AssistChip(onClick = onRetryClicked, label = { Text("重试") })
                    }
                }

                Box {
                    ChatComposer(
                        inputText = inputText,
                        inputMode = inputMode,
                        pendingImages = pendingImages,
                        composerMessage = composerMessage,
                        isSending = isSending,
                        collapseRequest = composerDismissRequest,
                        onInputChanged = onInputChanged,
                        onToggleInputMode = onToggleInputMode,
                        onSendClicked = onSendClicked,
                        onStopClicked = onStopClicked,
                        onCameraClicked = onCameraClicked,
                        onGalleryClicked = onGalleryClicked,
                        onVoiceInputClicked = onVoiceInputClicked,
                        onPendingImageRemoved = onPendingImageRemoved,
                    )
                }
            }
        }
    }

    pendingClarification?.let { clarification ->
        ModalBottomSheet(onDismissRequest = {}) {
            GuideClarificationSheet(
                question = clarification.question,
                options = clarification.options,
                groups = clarification.groups,
                onOptionClicked = onClarificationOptionClicked,
                onSubmit = onClarificationSubmitted,
            )
        }
    }

    if (showTraceTimeline) {
        ModalBottomSheet(onDismissRequest = onDismissTrace) {
            TraceTimelineSheet(
                isLoading = isTraceLoading,
                timeline = traceTimeline,
                errorMessage = traceErrorMessage,
            )
        }
    }
}

private fun Modifier.clearFocusOnChatSurface(onClearFocus: () -> Unit): Modifier =
    pointerInput(onClearFocus) {
        awaitEachGesture {
            // 只要用户手指落在消息列表区域，就认为他正在看历史或点击空白处；
            // 这里不 consume 手势，LazyColumn 的滚动和消息卡片点击仍然照常响应。
            awaitFirstDown(requireUnconsumed = false, pass = PointerEventPass.Initial)
            onClearFocus()
        }
    }

private fun LazyListState.isScrolledToBottom(): Boolean {
    return distanceFromBottomPx() <= 2
}

private fun LazyListState.distanceFromBottomPx(): Int {
    val layoutInfo = layoutInfo
    val totalItems = layoutInfo.totalItemsCount
    if (totalItems == 0) return 0
    val lastVisible = layoutInfo.visibleItemsInfo.lastOrNull() ?: return Int.MAX_VALUE
    if (lastVisible.index < totalItems - 1) return Int.MAX_VALUE
    return (lastVisible.offset + lastVisible.size - layoutInfo.viewportEndOffset).coerceAtLeast(0)
}

private suspend fun LazyListState.scrollToActualBottom(lastIndex: Int, animated: Boolean) {
    if (lastIndex < 0) return
    if (animated) {
        animateScrollToItem(lastIndex)
    } else {
        scrollToItem(lastIndex)
    }
    withFrameNanos { }
    val remainingDistance = distanceFromBottomPx()
    if (remainingDistance > 2 && remainingDistance != Int.MAX_VALUE) {
        scrollToItem(lastIndex, scrollOffset = remainingDistance)
        withFrameNanos { }
    }
    if (!isScrolledToBottom()) {
        scrollToItem(lastIndex, scrollOffset = distanceFromBottomPx().takeIf { it != Int.MAX_VALUE } ?: 0)
        withFrameNanos { }
    }
}

internal fun translateTraceIntent(value: String): String =
    when (value) {
        "identity" -> "身份说明"
        "help" -> "功能帮助"
        "chitchat" -> "闲聊"
        "shopping_intent" -> "商品推荐"
        "compare" -> "商品对比"
        "cart_action" -> "购物车操作"
        "memory_action" -> "记忆管理"
        "out_of_scope" -> "范围外请求"
        else -> value
    }

internal fun translateTraceTool(value: String): String =
    when (value) {
        "search_products" -> "检索商品"
        "compare_products" -> "商品对比"
        "add_to_cart" -> "加入购物车"
        "update_cart_item" -> "修改购物车"
        "delete_cart_item" -> "删除购物车商品"
        "get_cart" -> "读取购物车"
        "get_user_memory" -> "读取偏好"
        "save_user_memory" -> "保存偏好"
        "delete_user_memory" -> "删除偏好"
        "get_time" -> "读取时间"
        "get_location" -> "读取位置"
        "get_weather" -> "读取天气"
        else -> value
    }

internal fun formatHistoryTime(value: Long): String {
    return SimpleDateFormat("yyyy-MM-dd HH:mm", Locale.CHINA).format(Date(value))
}

private fun createChatCameraImageUri(context: Context): Uri {
    val directory = File(context.cacheDir, "chat_images").apply { mkdirs() }
    val imageFile = File(directory, "chat_${System.currentTimeMillis()}.jpg").apply {
        if (!exists()) createNewFile()
    }
    return FileProvider.getUriForFile(
        context,
        "${context.packageName}.fileprovider",
        imageFile,
    )
}
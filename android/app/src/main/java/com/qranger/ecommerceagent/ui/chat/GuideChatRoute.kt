package com.qranger.ecommerceagent.ui.chat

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
import com.qranger.ecommerceagent.ui.nectar.NectarPalette
import com.qranger.ecommerceagent.ui.nectar.NectarSkeletonBlock
import com.qranger.ecommerceagent.ui.nectar.NectarStatusPill
import com.qranger.ecommerceagent.ui.nectar.NectarStatusTone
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

@Composable
private fun NectarCenteredTopBar(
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
private fun ChatComposer(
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

@Composable
private fun ChatSessionDrawer(
    sessions: List<ChatHistorySessionSummaryDto>,
    currentLocalSessionId: String,
    onNewChatClicked: () -> Unit,
    onHistorySessionClicked: (String) -> Unit,
    onDeleteHistorySessionClicked: (String) -> Unit,
    onOpenExplore: () -> Unit,
    onOpenCart: () -> Unit,
    onOpenAccount: () -> Unit,
) {
    ModalDrawerSheet(
        modifier = Modifier
            .width(320.dp)
            .fillMaxHeight(),
        drawerContainerColor = Color.White,
    ) {
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(start = 16.dp, top = 18.dp, end = 16.dp, bottom = 12.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Text(
                text = "会寻",
                color = NectarPalette.Ink,
                style = MaterialTheme.typography.headlineSmall,
                fontWeight = FontWeight.SemiBold,
                modifier = Modifier.padding(horizontal = 2.dp),
            )
            Surface(
                modifier = Modifier.fillMaxWidth(),
                shape = RoundedCornerShape(8.dp),
                color = NectarPalette.Search,
            ) {
                Row(
                    modifier = Modifier
                        .fillMaxWidth()
                        .clickable(onClick = onNewChatClicked)
                        .padding(horizontal = 14.dp, vertical = 13.dp),
                    horizontalArrangement = Arrangement.Center,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Icon(Icons.Filled.Add, contentDescription = null, tint = NectarPalette.Ink, modifier = Modifier.size(20.dp))
                    Spacer(modifier = Modifier.width(8.dp))
                    Text("新建对话", color = NectarPalette.Ink, fontWeight = FontWeight.SemiBold)
                }
            }

            Column(
                modifier = Modifier.weight(1f),
                verticalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                if (sessions.isEmpty()) {
                    Surface(
                        modifier = Modifier.fillMaxWidth(),
                        shape = RoundedCornerShape(8.dp),
                        color = NectarPalette.Surface,
                        border = BorderStroke(1.dp, NectarPalette.Divider.copy(alpha = 0.7f)),
                    ) {
                        Text(
                            text = "还没有聊天记录",
                            color = MaterialTheme.colorScheme.onSurfaceVariant,
                            style = MaterialTheme.typography.bodyMedium,
                            modifier = Modifier.padding(16.dp),
                        )
                    }
                } else {
                    Text("最近一周", color = NectarPalette.Muted, style = MaterialTheme.typography.labelMedium, modifier = Modifier.padding(start = 4.dp))
                    LazyColumn(
                        modifier = Modifier
                            .weight(1f)
                            .fillMaxWidth(),
                        verticalArrangement = Arrangement.spacedBy(8.dp),
                    ) {
                        items(sessions, key = { it.localSessionId }) { session ->
                            ChatSessionCard(
                                session = session,
                                selected = session.localSessionId == currentLocalSessionId,
                                onClick = { onHistorySessionClicked(session.localSessionId) },
                                onDelete = { onDeleteHistorySessionClicked(session.localSessionId) },
                            )
                        }
                    }
                }
            }

            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .navigationBarsPadding(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                DrawerBottomAction(
                    icon = Icons.Filled.AccountCircle,
                    label = "我的",
                    onClick = onOpenAccount,
                )
                Spacer(modifier = Modifier.weight(1f))
                Row(
                    horizontalArrangement = Arrangement.spacedBy(12.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    DrawerIconAction(icon = Icons.Filled.Category, label = "分类", onClick = onOpenExplore)
                    DrawerIconAction(icon = Icons.Filled.ShoppingBag, label = "购物车", onClick = onOpenCart)
                }
            }
        }
    }
}

@Composable
private fun DrawerBottomAction(
    icon: ImageVector,
    label: String,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
) {
    Row(
        modifier = modifier
            .clip(RoundedCornerShape(18.dp))
            .clickable(onClick = onClick)
            .padding(horizontal = 8.dp, vertical = 8.dp),
        horizontalArrangement = Arrangement.spacedBy(10.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Box(
            modifier = Modifier
                .size(42.dp)
                .clip(RoundedCornerShape(21.dp))
                .background(NectarPalette.GreenSoft),
            contentAlignment = Alignment.Center,
        ) {
            Icon(
                imageVector = icon,
                contentDescription = label,
                tint = NectarPalette.Green,
                modifier = Modifier.size(23.dp),
            )
        }
        Text(
            text = label,
            color = NectarPalette.Ink,
            style = MaterialTheme.typography.bodyMedium,
            fontWeight = FontWeight.SemiBold,
            maxLines = 1,
        )
    }
}

@Composable
private fun DrawerIconAction(
    icon: ImageVector,
    label: String,
    onClick: () -> Unit,
) {
    Box(
        modifier = Modifier
            .size(46.dp)
            .clip(RoundedCornerShape(23.dp))
            .clickable(onClick = onClick),
        contentAlignment = Alignment.Center,
    ) {
        Icon(
            imageVector = icon,
            contentDescription = label,
            tint = NectarPalette.Ink,
            modifier = Modifier.size(26.dp),
        )
    }
}

@Composable
private fun ChatSessionCard(
    session: ChatHistorySessionSummaryDto,
    selected: Boolean,
    onClick: () -> Unit,
    onDelete: () -> Unit,
) {
    Surface(
        modifier = Modifier
            .fillMaxWidth()
            .clickable(onClick = onClick),
        shape = RoundedCornerShape(8.dp),
        color = if (selected) NectarPalette.GreenSoft else NectarPalette.Surface,
        border = BorderStroke(1.dp, if (selected) NectarPalette.Green else NectarPalette.Divider.copy(alpha = 0.75f)),
    ) {
        Row(
            modifier = Modifier.padding(start = 12.dp, top = 10.dp, end = 6.dp, bottom = 10.dp),
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            Box(
                modifier = Modifier
                    .size(width = 4.dp, height = 40.dp)
                    .clip(RoundedCornerShape(2.dp))
                    .background(if (selected) NectarPalette.Green else NectarPalette.Divider),
            )
            Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(3.dp)) {
                Text(
                    text = session.title.ifBlank { "会寻会话" },
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                    color = NectarPalette.Ink,
                    style = MaterialTheme.typography.bodyMedium,
                    fontWeight = FontWeight.SemiBold,
                )
                Text(
                    text = formatHistoryTime(session.updatedAt),
                    style = MaterialTheme.typography.bodySmall,
                    color = NectarPalette.Muted,
                    maxLines = 1,
                )
            }
            IconButton(onClick = onDelete, modifier = Modifier.size(30.dp)) {
                Icon(Icons.Filled.Delete, contentDescription = "删除会话", tint = NectarPalette.Muted, modifier = Modifier.size(18.dp))
            }
        }
    }
}

private sealed interface GuideChatDisplayItem {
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

private fun buildGuideChatDisplayItems(items: List<GuideChatItem>): List<GuideChatDisplayItem> {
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
private fun GuideChatDisplayItemBlock(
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

private fun recommendationIntro(summary: String, hasPerCardLlmReason: Boolean): String {
    val withoutPlaceholders = stripProductCardPlaceholders(summary)
    val firstRecommendation = recommendationTitleLinePattern().find(withoutPlaceholders)?.range?.first
    val introSource = if (hasPerCardLlmReason && firstRecommendation != null) {
        withoutPlaceholders.substring(0, firstRecommendation)
    } else {
        withoutPlaceholders
    }
    val clean = introSource
        .replace(Regex("[ \\t\\x0B\\f\\r]+"), " ")
        .replace(Regex("\\n\\s*"), "\n")
        .trim()
    if (clean.isBlank()) return ""
    return clean.take(220).trimEnd()
}

private fun mainProductName(name: String): String {
    val clean = name.replace(Regex("\\s+"), " ").trim()
    if (clean.isBlank()) return "商品"
    val separators = listOf("｜", "|", "，", ",", "（", "(", "【", "[", "/", " - ", "—")
    val primary = separators.fold(clean) { current, separator ->
        current.substringBefore(separator).trim().ifBlank { current }
    }
    val words = primary.split(" ").filter { it.isNotBlank() }
    val compact = if (words.size >= 2 && words.first().any { it.isLetter() }) {
        words.take(2).joinToString(" ")
    } else {
        primary
    }
    return compact.take(18).ifBlank { clean.take(18) }
}

private data class GuideRecommendationText(
    val title: String,
    val reason: String,
    val fromLlm: Boolean,
)

private fun recommendationTextForCard(
    card: GuideProductCard,
    index: Int,
    llmSummary: String,
): GuideRecommendationText {
    val marked = extractMarkedRecommendationText(llmSummary, card, index)
    if (marked != null) return marked

    val fromLlm = extractLlmReasonForProduct(llmSummary, card.name, index)
    if (fromLlm.isNotBlank()) {
        return GuideRecommendationText(
            title = defaultRecommendationTitle(index, card),
            reason = fromLlm,
            fromLlm = true,
        )
    }

    return GuideRecommendationText(
        title = defaultRecommendationTitle(index, card),
        reason = cleanCardReason(card.reason, card.name),
        fromLlm = false,
    )
}

private fun defaultRecommendationTitle(index: Int, card: GuideProductCard): String {
    return "推荐 ${index + 1}：${mainProductName(card.name)}"
}

private fun extractMarkedRecommendationText(
    summary: String,
    card: GuideProductCard,
    index: Int,
): GuideRecommendationText? {
    val cleanSummary = summary.trim()
    if (cleanSummary.isBlank()) return null

    val placeholder = productCardPlaceholderPattern(card.productId).find(cleanSummary)
    val titleMatches = recommendationTitleLinePattern(index + 1).findAll(cleanSummary).toList()
    val titleMatch = if (placeholder != null) {
        titleMatches.lastOrNull { it.range.first < placeholder.range.first }
    } else {
        titleMatches.firstOrNull()
    } ?: return null

    val start = titleMatch.range.first
    val end = placeholder?.range?.first
        ?: recommendationTitleLinePattern(index + 2).find(cleanSummary, titleMatch.range.last + 1)?.range?.first
        ?: cleanSummary.length
    val block = cleanSummary.substring(start, end).trim()
    val lines = block
        .lines()
        .map { it.trim() }
        .filter { it.isNotBlank() }
    val title = lines.firstOrNull()
        ?.replace(Regex("^\\s*推荐\\s*${index + 1}\\s*[:：]\\s*"), "推荐 ${index + 1}：")
        ?.take(42)
        ?: defaultRecommendationTitle(index, card)
    val reason = cleanCardReason(lines.drop(1).joinToString(" "), card.name)
    if (reason.isBlank()) return null
    return GuideRecommendationText(
        title = title,
        reason = reason,
        fromLlm = true,
    )
}

private fun extractLlmReasonForProduct(summary: String, productName: String, index: Int): String {
    val cleanSummary = summary.trim()
    if (cleanSummary.isBlank()) return ""
    val ordinalReason = extractOrdinalRecommendationReason(cleanSummary, productName, index)
    if (ordinalReason.isNotBlank()) return ordinalReason

    val mainName = mainProductName(productName)
    val names = listOf(productName, mainName)
        .map { it.trim() }
        .filter { it.length >= 2 }
        .distinct()
    if (names.isEmpty()) return ""

    val segments = cleanSummary
        .split(Regex("[\\n\\r]+|(?<=[。！？!?])\\s*"))
        .map { it.trim() }
        .filter { it.isNotBlank() }

    val matchedIndex = segments.indexOfFirst { segment ->
        names.any { name -> segment.contains(name, ignoreCase = true) }
    }
    val matched = if (matchedIndex >= 0) {
        listOfNotNull(
            segments.getOrNull(matchedIndex),
            segments.getOrNull(matchedIndex + 1),
        ).joinToString(" ")
    } else {
        names.firstNotNullOfOrNull { name ->
            val start = cleanSummary.indexOf(name, ignoreCase = true)
            if (start >= 0) cleanSummary.substring(start).take(150) else null
        }.orEmpty()
    }

    return cleanCardReason(matched, productName)
}

private fun extractOrdinalRecommendationReason(summary: String, productName: String, index: Int): String {
    val current = recommendationTitleLinePattern(index + 1).find(summary) ?: return ""
    val next = recommendationTitleLinePattern(index + 2).find(summary, current.range.last + 1)
    val end = next?.range?.first ?: summary.length
    val block = summary.substring(current.range.first, end)
    val reason = block
        .lines()
        .drop(1)
        .joinToString(" ")
    return cleanCardReason(reason, productName)
}

private fun stripProductCardPlaceholders(value: String): String {
    return value.replace(Regex("\\[\\[\\s*(?:PRODUCT_CARD|product_card|product|card)\\s*[:=][^\\]]+\\]\\]"), "")
}

private fun productCardPlaceholderPattern(productId: String): Regex {
    return Regex(
        "\\[\\[\\s*(?:PRODUCT_CARD|product_card|product|card)\\s*[:=]\\s*${Regex.escape(productId)}\\s*\\]\\]",
        RegexOption.IGNORE_CASE,
    )
}

private fun recommendationTitleLinePattern(number: Int? = null): Regex {
    val numberPart = number?.toString() ?: "\\d+"
    return Regex("(^|[\\n\\r])\\s*推荐\\s*$numberPart\\s*[:：][^\\n\\r]*")
}

private fun cleanCardReason(value: String, productName: String): String {
    var text = value.replace(Regex("\\s+"), " ").trim()
    if (text.isBlank()) return ""
    val mainName = mainProductName(productName)
    text = stripProductCardPlaceholders(text)
        .replace(Regex("商品标题[:：]\\s*[^。！？!?；;]+"), "")
        .replace(Regex("标题[:：]\\s*[^。！？!?；;]+"), "")
        .trim()
    val titleOnly = text
        .removePrefix("商品标题：")
        .removePrefix("商品标题:")
        .removePrefix("标题：")
        .removePrefix("标题:")
        .trim(' ', '：', ':', '，', ',', '。')
    if (titleOnly == productName || titleOnly == mainName) return ""

    listOf(productName, mainName).filter { it.isNotBlank() }.forEach { name ->
        text = text.replace(name, "").trim()
    }
    text = text
        .replace(Regex("^[\\s✨🔥🌿💡⭐🌟📱👕🧴]*"), "")
        .replace(Regex("^(推荐\\s*\\d+|第[一二三四五六七八九十]+款)?\\s*[|｜:：、.．-]*\\s*"), "")
        .trim(' ', '：', ':', '，', ',', '。')

    if (text.length < 8) return ""
    if (text.startsWith("商品标题") || text.startsWith("类目") || text.startsWith("价格")) return ""
    return text.take(150)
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
private fun GuideMessageBubble(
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

@OptIn(ExperimentalFoundationApi::class)
@Composable
private fun AssistantMarkdownText(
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

private fun assistantMessageText(raw: String): AnnotatedString {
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

@Composable
private fun GuideClarificationSheet(
    question: String,
    options: List<String>,
    groups: List<ChatClarificationGroup>,
    onOptionClicked: (String) -> Unit,
    onSubmit: (List<ChatClarificationAnswer>, String) -> Unit,
) {
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 20.dp, vertical = 12.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(10.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Box(
                modifier = Modifier
                    .size(34.dp)
                    .clip(RoundedCornerShape(17.dp))
                    .background(NectarPalette.GreenSoft),
                contentAlignment = Alignment.Center,
            ) {
                Icon(Icons.Filled.AutoAwesome, contentDescription = null, tint = NectarPalette.Green, modifier = Modifier.size(18.dp))
            }
            Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                Text(
                    text = "再确认一下",
                    color = NectarPalette.Ink,
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.SemiBold,
                )
                if (question.isNotBlank()) {
                    Text(
                        text = question,
                        color = NectarPalette.Muted,
                        style = MaterialTheme.typography.bodyMedium,
                    )
                }
            }
        }
        if (groups.isNotEmpty()) {
            GuidePagedClarificationOptions(
                question = "",
                groups = groups,
                onSubmit = onSubmit,
            )
        } else {
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .horizontalScroll(rememberScrollState()),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                options.forEach { option ->
                    AssistChip(
                        onClick = { onOptionClicked(option) },
                        label = { Text(text = option, maxLines = 1) },
                        colors = androidx.compose.material3.AssistChipDefaults.assistChipColors(
                            containerColor = NectarPalette.GreenSoft,
                            labelColor = NectarPalette.Green,
                        ),
                    )
                }
            }
        }
        Spacer(modifier = Modifier.height(8.dp))
    }
}

@Composable
private fun GuidePagedClarificationOptions(
    question: String,
    groups: List<ChatClarificationGroup>,
    onSubmit: (List<ChatClarificationAnswer>, String) -> Unit,
) {
    var answers by remember(question) { mutableStateOf<Map<String, String>>(emptyMap()) }
    var customInputs by remember(question) { mutableStateOf<Map<String, String>>(emptyMap()) }
    var currentIndex by rememberSaveable(question) { mutableStateOf(0) }
    val safeIndex = currentIndex.coerceIn(0, groups.lastIndex)
    val group = groups[safeIndex]
    val selectedAnswer = answers[group.id]
    val customSelected = selectedAnswer == "__custom__"
    val canContinue = if (customSelected) customInputs[group.id].orEmpty().trim().isNotBlank() else selectedAnswer != null
    val isLast = safeIndex == groups.lastIndex

    Column(
        modifier = Modifier.fillMaxWidth(),
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        if (question.isNotBlank()) {
            GuideMessageBubble(
                message = GuideMessage(
                    id = "clarification-question",
                    role = GuideMessageRole.ASSISTANT,
                    content = question,
                ),
            )
        }
        ClarificationQuestionCard(
            group = group,
            currentIndex = safeIndex,
            totalCount = groups.size,
            selectedAnswer = selectedAnswer,
            customInput = customInputs[group.id].orEmpty(),
            canContinue = canContinue,
            isLast = isLast,
            onOptionSelected = { value -> answers = answers + (group.id to value) },
            onCustomInputChanged = { value -> customInputs = customInputs + (group.id to value) },
            onBack = { currentIndex = safeIndex - 1 },
            onNextOrSubmit = {
                if (!isLast) {
                    currentIndex = safeIndex + 1
                } else {
                    val answerList = buildClarificationAnswers(groups, answers, customInputs)
                    val summary = groups.mapNotNull { item ->
                        answerList.firstOrNull { it.groupId == item.id }?.visibleValue()?.let { "${item.title}: $it" }
                    }.joinToString("; ")
                    onSubmit(answerList, summary)
                }
            },
        )
    }
}

@Composable
private fun GuideClarificationOptions(
    question: String,
    options: List<String>,
    groups: List<ChatClarificationGroup>,
    onOptionClicked: (String) -> Unit,
    onSubmit: (List<ChatClarificationAnswer>, String) -> Unit,
) {
    if (groups.isNotEmpty()) {
        GuidePagedClarificationOptions(
            question = question,
            groups = groups,
            onSubmit = onSubmit,
        )
        return
    }

    Column(
        modifier = Modifier.fillMaxWidth(),
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        if (question.isNotBlank()) {
            GuideMessageBubble(
                message = GuideMessage(
                    id = "clarification-question",
                    role = GuideMessageRole.ASSISTANT,
                    content = question,
                ),
            )
        }
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .horizontalScroll(rememberScrollState()),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            options.forEach { option ->
                AssistChip(
                    onClick = { onOptionClicked(option) },
                    label = { Text(text = option, maxLines = 1) },
                    colors = androidx.compose.material3.AssistChipDefaults.assistChipColors(
                        containerColor = NectarPalette.GreenSoft,
                        labelColor = NectarPalette.Green,
                    ),
                )
            }
        }
    }
}

@Composable
private fun ClarificationQuestionCard(
    group: ChatClarificationGroup,
    currentIndex: Int,
    totalCount: Int,
    selectedAnswer: String?,
    customInput: String,
    canContinue: Boolean,
    isLast: Boolean,
    onOptionSelected: (String) -> Unit,
    onCustomInputChanged: (String) -> Unit,
    onBack: () -> Unit,
    onNextOrSubmit: () -> Unit,
) {
    val customSelected = selectedAnswer == "__custom__"
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(8.dp),
        colors = CardDefaults.cardColors(containerColor = NectarPalette.Surface),
        border = BorderStroke(1.dp, NectarPalette.Divider.copy(alpha = 0.75f)),
    ) {
        Column(
            modifier = Modifier.padding(12.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Text(
                text = "问题 ${currentIndex + 1}/$totalCount",
                color = NectarPalette.Muted,
                style = MaterialTheme.typography.labelSmall,
            )
            Text(
                text = group.title,
                color = NectarPalette.Ink,
                style = MaterialTheme.typography.titleSmall,
                fontWeight = FontWeight.SemiBold,
            )
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .horizontalScroll(rememberScrollState()),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                group.options.forEach { option ->
                    val optionKey = option.optionId ?: option.id
                    val selected = selectedAnswer == optionKey || (option.custom && customSelected)
                    val optionLabel = option.candidateCount?.let { count ->
                        if (option.label.contains("款") || option.label.contains("(")) {
                            option.label
                        } else {
                            "${option.label} · ${count}款"
                        }
                    } ?: option.label
                    AssistChip(
                        onClick = { onOptionSelected(if (option.custom) "__custom__" else optionKey) },
                        label = { Text(text = optionLabel, maxLines = 1) },
                        colors = androidx.compose.material3.AssistChipDefaults.assistChipColors(
                            containerColor = if (selected) NectarPalette.Green else NectarPalette.GreenSoft,
                            labelColor = if (selected) Color.White else NectarPalette.Green,
                        ),
                    )
                }
            }
            if (customSelected) {
                OutlinedTextField(
                    value = customInput,
                    onValueChange = onCustomInputChanged,
                    modifier = Modifier.fillMaxWidth(),
                    singleLine = true,
                    placeholder = { Text("输入你的${group.title}") },
                    shape = RoundedCornerShape(18.dp),
                )
            }
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                if (currentIndex > 0) {
                    ClarificationStepButton(
                        text = "上一步",
                        enabled = true,
                        primary = false,
                        modifier = Modifier.weight(1f),
                        onClick = onBack,
                    )
                }
                ClarificationStepButton(
                    text = if (isLast) "提交" else "下一步",
                    enabled = canContinue,
                    primary = true,
                    modifier = Modifier.weight(1f),
                    onClick = onNextOrSubmit,
                )
            }
        }
    }
}

@Composable
private fun ClarificationStepButton(
    text: String,
    enabled: Boolean,
    primary: Boolean,
    modifier: Modifier = Modifier,
    onClick: () -> Unit,
) {
    val color = when {
        primary && enabled -> NectarPalette.Green
        primary -> NectarPalette.Divider
        else -> NectarPalette.GreenSoft
    }
    val textColor = if (primary) Color.White else NectarPalette.Green
    Surface(
        modifier = modifier
            .clip(RoundedCornerShape(22.dp))
            .clickable(enabled = enabled, onClick = onClick),
        color = color,
        shape = RoundedCornerShape(22.dp),
    ) {
        Text(
            text = text,
            color = textColor,
            style = MaterialTheme.typography.bodyMedium,
            fontWeight = FontWeight.Bold,
            modifier = Modifier.padding(vertical = 11.dp),
        )
    }
}

private fun buildClarificationAnswers(
    groups: List<ChatClarificationGroup>,
    answers: Map<String, String>,
    customInputs: Map<String, String>,
): List<ChatClarificationAnswer> {
    return groups.mapNotNull { group ->
        val raw = answers[group.id] ?: return@mapNotNull null
        if (raw == "__custom__") {
            val customValue = customInputs[group.id].orEmpty().trim()
            if (customValue.isBlank()) {
                null
            } else {
                ChatClarificationAnswer(groupId = group.id, customValue = customValue)
            }
        } else {
            val option = group.options.firstOrNull { (it.optionId ?: it.id) == raw } ?: return@mapNotNull null
            ChatClarificationAnswer(
                groupId = group.id,
                optionId = option.optionId ?: option.id,
                value = option.value ?: option.label,
                filter = option.filter,
            )
        }
    }
}

private fun ChatClarificationAnswer.visibleValue(): String? {
    return customValue?.takeIf { it.isNotBlank() } ?: value?.takeIf { it.isNotBlank() }
}

@Composable
private fun GuideCompareTable(
    columns: List<String>,
    rows: List<List<String>>,
    conclusion: String,
) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(8.dp),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.surface),
        elevation = CardDefaults.cardElevation(defaultElevation = 2.dp),
    ) {
        Column(
            modifier = Modifier.padding(12.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            Column(
                modifier = Modifier
                    .fillMaxWidth()
                    .horizontalScroll(rememberScrollState())
                    .border(
                        width = 1.dp,
                        color = MaterialTheme.colorScheme.outlineVariant,
                        shape = RoundedCornerShape(8.dp),
                    )
                    .clip(RoundedCornerShape(8.dp)),
            ) {
                CompareTableRow(cells = columns, isHeader = true)
                rows.forEachIndexed { index, row ->
                    HorizontalDivider(color = MaterialTheme.colorScheme.outlineVariant)
                    CompareTableRow(
                        cells = row,
                        isHeader = false,
                        shaded = index % 2 == 1,
                    )
                }
            }
            Text(
                text = conclusion,
                style = MaterialTheme.typography.bodyMedium,
                color = MaterialTheme.colorScheme.onSurfaceVariant,
            )
        }
    }
}

@Composable
private fun TraceTimelineSheet(
    isLoading: Boolean,
    timeline: TraceTimeline?,
    errorMessage: String?,
) {
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 20.dp, vertical = 10.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Text(
            text = "执行链路",
            style = MaterialTheme.typography.titleLarge,
            fontWeight = FontWeight.SemiBold,
            color = NectarPalette.Ink,
        )
        when {
            isLoading -> Column(
                modifier = Modifier.fillMaxWidth().padding(vertical = 10.dp),
                verticalArrangement = Arrangement.spacedBy(10.dp),
            ) {
                CircularProgressIndicator(modifier = Modifier.size(20.dp), strokeWidth = 2.dp)
                Text("正在读取执行过程...", color = NectarPalette.Muted)
            }
            !errorMessage.isNullOrBlank() -> Text(
                text = errorMessage,
                color = MaterialTheme.colorScheme.error,
                style = MaterialTheme.typography.bodyMedium,
            )
            timeline != null -> {
                Text(
                    text = timeline.summary,
                    style = MaterialTheme.typography.bodyMedium,
                    color = NectarPalette.Muted,
                )
                LazyColumn(
                    modifier = Modifier
                        .fillMaxWidth()
                        .height(420.dp),
                    verticalArrangement = Arrangement.spacedBy(8.dp),
                ) {
                    itemsIndexed(
                        timeline.steps,
                        key = { index, step -> "${index}-${step.stepName}-${step.title}-${step.latencyMs}" },
                    ) { _, step ->
                        TraceTimelineStepCard(step = step)
                    }
                }
            }
        }
        Spacer(modifier = Modifier.height(8.dp))
    }
}

@Composable
private fun TraceTimelineStepCard(step: com.qranger.ecommerceagent.domain.model.TraceTimelineStep) {
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(8.dp),
        colors = CardDefaults.cardColors(containerColor = Color.White),
        elevation = CardDefaults.cardElevation(defaultElevation = 1.dp),
    ) {
        Column(
            modifier = Modifier.padding(12.dp),
            verticalArrangement = Arrangement.spacedBy(6.dp),
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Text(
                    text = step.title,
                    style = MaterialTheme.typography.titleSmall,
                    fontWeight = FontWeight.SemiBold,
                    color = NectarPalette.Ink,
                    modifier = Modifier.weight(1f),
                )
                val latency = step.latencyMs
                if (latency != null) {
                    Text(
                        text = "${latency}ms",
                        style = MaterialTheme.typography.labelSmall,
                        color = NectarPalette.Muted,
                    )
                }
            }
            Text(
                text = step.description,
                style = MaterialTheme.typography.bodySmall,
                color = NectarPalette.Muted,
            )
            val meta = listOfNotNull(
                step.intent?.let { "意图：${translateTraceIntent(it)}" },
                step.toolName?.let { "工具：${translateTraceTool(it)}" },
                step.errorCode?.let { "错误：$it" },
            ).joinToString("  ")
            if (meta.isNotBlank()) {
                Text(
                    text = meta,
                    style = MaterialTheme.typography.labelSmall,
                    color = if (step.errorCode == null) NectarPalette.Green else MaterialTheme.colorScheme.error,
                )
            }
            if (!step.errorMessage.isNullOrBlank()) {
                Text(
                    text = step.errorMessage,
                    style = MaterialTheme.typography.bodySmall,
                    color = MaterialTheme.colorScheme.error,
                )
            }
        }
    }
}

@Composable
private fun CompareTableRow(
    cells: List<String>,
    isHeader: Boolean,
    shaded: Boolean = false,
) {
    val background = when {
        isHeader -> MaterialTheme.colorScheme.secondaryContainer
        shaded -> MaterialTheme.colorScheme.surfaceVariant.copy(alpha = 0.45f)
        else -> MaterialTheme.colorScheme.surface
    }
    Row(
        modifier = Modifier
            .background(background)
            .widthIn(min = 420.dp),
    ) {
        cells.forEachIndexed { index, cell ->
            Text(
                text = cell.ifBlank { "未提供" },
                modifier = Modifier
                    .width(if (index == 0) 96.dp else 162.dp)
                    .padding(horizontal = 10.dp, vertical = 10.dp),
                style = if (isHeader) MaterialTheme.typography.labelLarge else MaterialTheme.typography.bodyMedium,
                fontWeight = if (isHeader || index == 0) FontWeight.SemiBold else FontWeight.Normal,
                color = if (isHeader) {
                    MaterialTheme.colorScheme.onSecondaryContainer
                } else {
                    MaterialTheme.colorScheme.onSurface
                },
            )
        }
    }
}

@Composable
private fun GuideRecommendationProductBlock(
    index: Int,
    card: GuideProductCard,
    title: String,
    reason: String,
    isAdding: Boolean,
    onClick: () -> Unit,
    onAddToCart: () -> Unit,
) {
    Column(
        modifier = Modifier.fillMaxWidth(),
        verticalArrangement = Arrangement.spacedBy(9.dp),
    ) {
        Text(
            text = assistantMessageText(title),
            color = NectarPalette.Ink,
            style = MaterialTheme.typography.titleMedium,
            fontWeight = FontWeight.Bold,
            maxLines = 2,
            overflow = TextOverflow.Ellipsis,
        )
        if (reason.isNotBlank()) {
            Text(
                text = assistantMessageText(reason),
                color = NectarPalette.Ink.copy(alpha = 0.8f),
                style = MaterialTheme.typography.bodyMedium.copy(lineHeight = 21.sp),
            )
        }
        GuideInlineProductCard(
            card = card,
            isAdding = isAdding,
            onClick = onClick,
            onAddToCart = onAddToCart,
        )
    }
}

@Composable
private fun GuideInlineProductCard(
    card: GuideProductCard,
    isAdding: Boolean,
    onClick: () -> Unit,
    onAddToCart: () -> Unit,
) {
    Surface(
        modifier = Modifier
            .fillMaxWidth()
            .clickable(onClick = onClick),
        shape = RoundedCornerShape(12.dp),
        color = Color.White,
        shadowElevation = 0.dp,
        border = BorderStroke(1.dp, NectarPalette.Divider.copy(alpha = 0.58f)),
    ) {
        Box(modifier = Modifier.padding(10.dp)) {
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .padding(end = 74.dp),
                horizontalArrangement = Arrangement.spacedBy(10.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Box(
                    modifier = Modifier
                        .size(68.dp)
                        .clip(RoundedCornerShape(8.dp))
                        .background(NectarPalette.Search),
                    contentAlignment = Alignment.Center,
                ) {
                    if (card.imageUrl.isNullOrBlank()) {
                        Text("暂无图片", color = NectarPalette.Muted, style = MaterialTheme.typography.labelSmall)
                    } else {
                        SubcomposeAsyncImage(
                            model = card.imageUrl,
                            contentDescription = card.name,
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
                        text = card.name,
                        color = NectarPalette.Ink,
                        style = MaterialTheme.typography.bodyMedium,
                        fontWeight = FontWeight.SemiBold,
                        maxLines = 2,
                        overflow = TextOverflow.Ellipsis,
                    )
                    ProductRatingStars(
                        rating = card.averageRating,
                        reviewCount = card.reviewCount,
                        starSize = 12.dp,
                    )
                    Text(
                        text = String.format(Locale.CHINA, "¥%.2f", card.price),
                        color = NectarPalette.Ink,
                        style = MaterialTheme.typography.titleSmall,
                        fontWeight = FontWeight.Bold,
                    )
                }
            }
            ProductAddButton(
                isAdding = isAdding,
                onClick = onAddToCart,
                modifier = Modifier
                    .align(Alignment.BottomEnd)
                    .padding(bottom = 1.dp),
            )
        }
    }
}

@Composable
private fun GuideProductCardItem(
    card: GuideProductCard,
    isAdding: Boolean,
    onClick: () -> Unit,
    onAddToCart: () -> Unit,
) {
    Surface(
        modifier = Modifier
            .width(176.dp)
            .clickable(onClick = onClick),
        shape = RoundedCornerShape(8.dp),
        color = Color.White,
        shadowElevation = 0.dp,
        border = BorderStroke(1.dp, NectarPalette.Divider.copy(alpha = 0.58f)),
    ) {
        Column(
            modifier = Modifier.padding(11.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            Box(
                modifier = Modifier
                    .fillMaxWidth()
                    .height(104.dp)
                    .clip(RoundedCornerShape(8.dp))
                    .background(NectarPalette.Search),
                contentAlignment = Alignment.Center,
            ) {
                if (card.imageUrl.isNullOrBlank()) {
                    Text("暂无图片", color = NectarPalette.Muted, style = MaterialTheme.typography.bodySmall)
                } else {
                    SubcomposeAsyncImage(
                        model = card.imageUrl,
                        contentDescription = card.name,
                        modifier = Modifier.fillMaxSize(),
                        contentScale = ContentScale.Fit,
                        loading = {
                            NectarSkeletonBlock(modifier = Modifier.fillMaxSize())
                        },
                        error = {
                            Text("图片加载失败", color = NectarPalette.Muted, style = MaterialTheme.typography.bodySmall)
                        },
                    )
                }
            }
            Text(
                text = card.name,
                maxLines = 2,
                overflow = TextOverflow.Ellipsis,
                color = NectarPalette.Ink,
                style = MaterialTheme.typography.bodyMedium,
                fontWeight = FontWeight.Bold,
            )
            Text(
                text = card.reason,
                color = NectarPalette.Muted,
                style = MaterialTheme.typography.bodySmall,
                maxLines = 2,
                overflow = TextOverflow.Ellipsis,
            )
            ProductRatingStars(
                rating = card.averageRating,
                reviewCount = card.reviewCount,
                starSize = 12.dp,
            )
            card.myRating?.let { rating ->
                Text(
                    text = "我的评分 $rating",
                    color = NectarPalette.Muted,
                    style = MaterialTheme.typography.labelSmall,
                    maxLines = 1,
                    overflow = TextOverflow.Ellipsis,
                )
            }
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.Bottom,
            ) {
                Text(
                    text = String.format(Locale.CHINA, "¥%.2f", card.price),
                    color = NectarPalette.Ink,
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.Bold,
                )
                ProductAddButton(
                    isAdding = isAdding,
                    onClick = onAddToCart,
                )
            }
        }
    }
}

@Composable
private fun ProductRatingStars(
    rating: Double?,
    reviewCount: Int,
    modifier: Modifier = Modifier,
    starSize: androidx.compose.ui.unit.Dp = 13.dp,
) {
    val filledStars = rating
        ?.coerceIn(0.0, 5.0)
        ?.let { (it + 0.5).toInt().coerceIn(0, 5) }
        ?: 0
    Row(
        modifier = modifier,
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(2.dp),
    ) {
        repeat(5) { index ->
            Icon(
                imageVector = Icons.Filled.Star,
                contentDescription = null,
                tint = if (index < filledStars) Color(0xFFFFC76A) else NectarPalette.Divider.copy(alpha = 0.86f),
                modifier = Modifier.size(starSize),
            )
        }
        Text(
            text = rating?.let {
                val score = String.format(Locale.CHINA, "%.1f", it)
                if (reviewCount > 0) "$score · $reviewCount" else score
            } ?: "暂无评分",
            color = NectarPalette.Muted,
            style = MaterialTheme.typography.labelSmall,
            maxLines = 1,
            overflow = TextOverflow.Ellipsis,
        )
    }
}

@Composable
private fun ProductAddButton(
    isAdding: Boolean,
    onClick: () -> Unit,
    modifier: Modifier = Modifier,
) {
    Surface(
        modifier = modifier
            .clip(RoundedCornerShape(15.dp))
            .clickable(enabled = !isAdding, onClick = onClick),
        shape = RoundedCornerShape(15.dp),
        color = NectarPalette.GreenSoft,
        border = BorderStroke(1.dp, NectarPalette.Green.copy(alpha = 0.16f)),
        shadowElevation = 0.dp,
    ) {
        Row(
            modifier = Modifier.padding(horizontal = 8.dp, vertical = 5.dp),
            horizontalArrangement = Arrangement.spacedBy(3.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            if (isAdding) {
                CircularProgressIndicator(
                    modifier = Modifier.size(12.dp),
                    strokeWidth = 1.6.dp,
                    color = NectarPalette.Green,
                )
            } else {
                Icon(
                    imageVector = Icons.Filled.Add,
                    contentDescription = null,
                    tint = NectarPalette.Green,
                    modifier = Modifier.size(14.dp),
                )
            }
            Text(
                text = if (isAdding) "加入中" else "加购",
                color = NectarPalette.GreenDark,
                style = MaterialTheme.typography.labelSmall,
                fontWeight = FontWeight.SemiBold,
                maxLines = 1,
            )
        }
    }
}

private fun translateTraceIntent(value: String): String =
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

private fun translateTraceTool(value: String): String =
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

private fun formatHistoryTime(value: Long): String {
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

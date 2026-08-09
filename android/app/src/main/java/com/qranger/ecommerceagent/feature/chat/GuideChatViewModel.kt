package com.qranger.ecommerceagent.feature.chat

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.qranger.ecommerceagent.core.di.AppContainer
import com.qranger.ecommerceagent.core.history.ChatHistoryItemDto
import com.qranger.ecommerceagent.core.history.ChatHistoryAttachmentDto
import com.qranger.ecommerceagent.core.history.ChatHistoryProductCardDto
import com.qranger.ecommerceagent.core.history.ChatHistoryProductCardPriceRangeDto
import com.qranger.ecommerceagent.core.history.ChatHistoryProductCardSkuDto
import com.qranger.ecommerceagent.core.history.ChatHistorySessionDto
import com.qranger.ecommerceagent.domain.model.ChatClarificationAnswer
import com.qranger.ecommerceagent.domain.model.ChatAttachment
import com.qranger.ecommerceagent.domain.model.ChatClarificationGroup
import com.qranger.ecommerceagent.domain.model.ChatCompareTable
import com.qranger.ecommerceagent.domain.model.ChatEvent
import com.qranger.ecommerceagent.domain.model.ChatProductCard
import com.qranger.ecommerceagent.domain.model.ChatProductCardPriceRange
import com.qranger.ecommerceagent.domain.model.ChatProductCardSku
import com.qranger.ecommerceagent.domain.model.Cart
import com.qranger.ecommerceagent.domain.model.CartItem
import com.qranger.ecommerceagent.domain.repository.CartRepository
import com.qranger.ecommerceagent.domain.repository.ChatHistoryRepository
import com.qranger.ecommerceagent.domain.repository.ChatRepository
import com.qranger.ecommerceagent.domain.repository.DebugTraceRepository
import com.qranger.ecommerceagent.domain.repository.SessionRepository
import java.io.IOException
import java.util.UUID
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import kotlinx.serialization.Serializable
import kotlinx.serialization.encodeToString
import kotlinx.serialization.json.Json

class GuideChatViewModel(
    private val chatRepository: ChatRepository = AppContainer.chatRepository,
    private val cartRepository: CartRepository = AppContainer.cartRepository,
    private val sessionRepository: SessionRepository = AppContainer.sessionRepository,
    private val historyRepository: ChatHistoryRepository = AppContainer.chatHistoryRepository,
    private val debugTraceRepository: DebugTraceRepository = AppContainer.debugTraceRepository,
    private val dispatcher: CoroutineDispatcher = Dispatchers.Main.immediate,
    private val ioDispatcher: CoroutineDispatcher = Dispatchers.IO,
) : ViewModel() {
    private var sessionId: String? = null
    private var localSessionId: String = newLocalSessionId()
    private var createdAt: Long = System.currentTimeMillis()
    private var currentIdentityKey: String = sessionRepository.historyIdentityKey
    private var lastUserMessage: String? = null
    private var activeAssistantMessageId: String? = null
    private var currentTraceId: String? = null
    private var streamingJob: Job? = null
    private var pendingPersistJob: Job? = null

    private val _uiState = MutableStateFlow(
        GuideChatUiState(
            chatItems = welcomeItems(),
            currentLocalSessionId = localSessionId,
            canShowTrace = debugTraceRepository.isEnabled,
        ),
    )
    val uiState: StateFlow<GuideChatUiState> = _uiState

    init {
        restoreLatestSession()
        refreshCartBadge()
    }

    fun currentIdentityKey(): String = currentIdentityKey

    fun handleIntent(intent: GuideChatIntent) {
        when (intent) {
            is GuideChatIntent.InputChanged -> _uiState.update { it.copy(inputText = intent.value, composerMessage = null) }
            is GuideChatIntent.PendingImageAdded -> addPendingImage(intent.uri, intent.source)
            is GuideChatIntent.PendingImageRemoved -> removePendingImage(intent.imageId)
            is GuideChatIntent.VoiceInputResult -> applyVoiceInput(intent.value)
            is GuideChatIntent.ComposerNoticeShown -> showComposerNotice(intent.message)
            is GuideChatIntent.ClarificationOptionClicked -> sendClarificationOption(intent.value)
            is GuideChatIntent.ClarificationSubmitted -> sendClarificationAnswer(intent.answers, intent.summary)
            is GuideChatIntent.OpenHistorySession -> restoreSession(intent.localSessionId)
            is GuideChatIntent.DeleteHistorySession -> deleteHistorySession(intent.localSessionId)
            is GuideChatIntent.IdentityChanged -> switchIdentity(intent.identityKey)
            is GuideChatIntent.AddProductToCartClicked -> addProductToCart(intent.productId)
            is GuideChatIntent.OpenTraceTimeline -> openTraceTimeline(intent.traceId)
            GuideChatIntent.CartFeedbackDismissed -> _uiState.update { it.copy(cartFeedbackMessage = null) }
            GuideChatIntent.CheckoutNavigationHandled -> _uiState.update { it.copy(checkoutNavigationTick = 0) }
            GuideChatIntent.RefreshIdentity -> refreshIdentity()
            GuideChatIntent.RefreshHistorySessions -> refreshHistorySessions()
            GuideChatIntent.DismissTraceTimeline -> _uiState.update {
                it.copy(showTraceTimeline = false, isTraceLoading = false, traceTimeline = null, traceErrorMessage = null)
            }
            GuideChatIntent.ToggleInputMode -> toggleInputMode()
            GuideChatIntent.CompareFirstTwoProductsClicked -> compareFirstTwoProducts()
            GuideChatIntent.SendClicked -> sendCurrentMessage()
            GuideChatIntent.StopGenerationClicked -> stopStreaming()
            GuideChatIntent.RetryClicked -> retryLastMessage()
            GuideChatIntent.NewChatClicked -> startNewChat()
        }
    }

    private fun sendCurrentMessage() {
        val state = _uiState.value
        val message = state.inputText.trim()
        if (state.isSending) return
        if (message.isBlank()) {
            if (state.pendingImages.isNotEmpty()) {
                _uiState.update { it.copy(composerMessage = "\u5df2\u6dfb\u52a0\u56fe\u7247\uff0c\u8bf7\u8865\u5145\u4e00\u53e5\u63cf\u8ff0\u540e\u53d1\u9001\u3002") }
            }
            return
        }
        if (message.isCheckoutNavigationCommand()) {
            _uiState.update {
                it.copy(
                    inputText = "",
                    composerMessage = "\u6b63\u5728\u524d\u5f80\u786e\u8ba4\u8ba2\u5355\u9875\u3002",
                    checkoutNavigationTick = it.checkoutNavigationTick + 1,
                )
            }
            return
        }
        val pendingImages = state.pendingImages
        startStreaming(
            message = message,
            attachments = pendingImages.toChatAttachments(),
            pendingImagesSnapshot = pendingImages,
        )
    }

    private fun compareFirstTwoProducts() {
        if (_uiState.value.isSending) return
        val hasEnoughProducts = _uiState.value.chatItems
            .filterIsInstance<GuideChatItem.ProductCards>()
            .lastOrNull()
            ?.cards
            ?.size
            ?.let { it >= 2 }
            ?: false
        if (!hasEnoughProducts) return
        startStreaming("\u5bf9\u6bd4\u7b2c\u4e00\u4e2a\u548c\u7b2c\u4e8c\u4e2a")
    }

    private fun retryLastMessage() {
        val message = lastUserMessage?.trim().orEmpty()
        if (message.isBlank() || _uiState.value.isSending) return
        startStreaming(message)
    }

    private fun sendClarificationOption(value: String) {
        val message = value.trim()
        if (message.isBlank() || _uiState.value.isSending) return
        sendClarificationAnswer(
            answers = listOf(ChatClarificationAnswer(groupId = "choice", value = message)),
            summary = message,
        )
    }

    private fun sendClarificationAnswer(answers: List<ChatClarificationAnswer>, summary: String) {
        val cleanAnswers = answers.filter { answer ->
            !answer.value.isNullOrBlank() || !answer.customValue.isNullOrBlank() || answer.filter.isNotEmpty()
        }
        val visibleSummary = summary.trim()
        if (cleanAnswers.isEmpty() || visibleSummary.isBlank() || _uiState.value.isSending) return
        val originalMessage = lastUserMessage?.trim().takeUnless { it.isNullOrBlank() } ?: visibleSummary
        _uiState.update { it.copy(pendingClarification = null) }
        startStreaming(
            message = originalMessage,
            clarificationAnswer = cleanAnswers,
            visibleUserMessage = visibleSummary,
        )
    }

    private fun startStreaming(
        message: String,
        clarificationAnswer: List<ChatClarificationAnswer> = emptyList(),
        visibleUserMessage: String = message,
        attachments: List<ChatAttachment> = emptyList(),
        pendingImagesSnapshot: List<PendingChatImage> = emptyList(),
    ) {
        val now = System.currentTimeMillis()
        val userMessage = GuideMessage(
            id = "user-$now",
            role = GuideMessageRole.USER,
            content = visibleUserMessage,
            attachments = attachments.toGuideMessageAttachments(),
        )
        val assistantId = "assistant-$now"
        val previousLastUserMessage = lastUserMessage
        activeAssistantMessageId = assistantId
        lastUserMessage = message
        currentTraceId = null

        _uiState.update {
            it.copy(
                inputText = "",
                inputMode = ChatInputMode.TEXT,
                pendingImages = emptyList(),
                composerMessage = null,
                activeAssistantMessageId = assistantId,
                chatItems = it.chatItems +
                    GuideChatItem.Message(id = userMessage.id, message = userMessage) +
                    GuideChatItem.Message(
                        id = assistantId,
                        message = GuideMessage(id = assistantId, role = GuideMessageRole.ASSISTANT, content = ""),
                    ),
                scrollTick = it.scrollTick + 1,
                isSending = true,
                traceId = null,
                traceTimeline = null,
                traceErrorMessage = null,
                errorMessage = null,
                pendingClarification = null,
            )
        }
        persistCurrentSession()

        streamingJob?.cancel()
        pendingPersistJob?.cancel()
        pendingPersistJob = null
        streamingJob = viewModelScope.launch(dispatcher) {
            var streamStarted = false
            try {
                val uploadedAttachments = if (attachments.isEmpty()) {
                    emptyList()
                } else {
                    chatRepository.uploadAttachments(attachments)
                }
                if (uploadedAttachments.isNotEmpty()) {
                    updateUserMessageAttachments(userMessage.id, uploadedAttachments)
                }
                streamStarted = true
                chatRepository.streamChat(
                    message = message,
                    sessionId = sessionId,
                    clarificationAnswer = clarificationAnswer,
                    attachments = uploadedAttachments,
                ) { event ->
                    handleStreamEvent(event)
                }
            } catch (exception: CancellationException) {
                // User stopped the stream from the composer.
            } catch (exception: IOException) {
                if (!streamStarted && attachments.isNotEmpty()) {
                    restoreAfterAttachmentUploadFailure(
                        userMessageId = userMessage.id,
                        assistantMessageId = assistantId,
                        inputText = visibleUserMessage,
                        pendingImages = pendingImagesSnapshot,
                        previousLastUserMessage = previousLastUserMessage,
                        message = "\u56fe\u7247\u4e0a\u4f20\u5931\u8d25\uff1a${exception.message.orEmpty()}",
                    )
                } else {
                    showError("\u7f51\u7edc\u8fde\u63a5\u5931\u8d25\uff1a${exception.message.orEmpty()}")
                }
            } catch (exception: Exception) {
                if (!streamStarted && attachments.isNotEmpty()) {
                    restoreAfterAttachmentUploadFailure(
                        userMessageId = userMessage.id,
                        assistantMessageId = assistantId,
                        inputText = visibleUserMessage,
                        pendingImages = pendingImagesSnapshot,
                        previousLastUserMessage = previousLastUserMessage,
                        message = "\u56fe\u7247\u4e0a\u4f20\u5931\u8d25\uff1a${exception.message.orEmpty()}",
                    )
                } else {
                    showError("\u5bfc\u8d2d\u670d\u52a1\u6682\u65f6\u4e0d\u53ef\u7528\uff1a${exception.message.orEmpty()}")
                }
            }
        }
    }

    private fun updateUserMessageAttachments(messageId: String, attachments: List<ChatAttachment>) {
        _uiState.update { state ->
            state.copy(
                chatItems = state.chatItems.map { item ->
                    if (item is GuideChatItem.Message && item.message.id == messageId) {
                        item.copy(message = item.message.copy(attachments = attachments.toGuideMessageAttachments()))
                    } else {
                        item
                    }
                },
                scrollTick = state.scrollTick + 1,
            )
        }
        persistCurrentSession()
    }

    private fun restoreAfterAttachmentUploadFailure(
        userMessageId: String,
        assistantMessageId: String,
        inputText: String,
        pendingImages: List<PendingChatImage>,
        previousLastUserMessage: String?,
        message: String,
    ) {
        streamingJob = null
        activeAssistantMessageId = null
        lastUserMessage = previousLastUserMessage
        _uiState.update { state ->
            state.copy(
                inputText = inputText,
                pendingImages = pendingImages,
                composerMessage = message,
                isSending = false,
                streamStatusText = null,
                activeAssistantMessageId = null,
                chatItems = state.chatItems.filterNot { item ->
                    item.id == userMessageId || item.id == assistantMessageId
                },
                scrollTick = state.scrollTick + 1,
            )
        }
        persistCurrentSession()
    }

    private fun stopStreaming() {
        if (!_uiState.value.isSending) return
        streamingJob?.cancel()
        streamingJob = null
        val targetId = activeAssistantMessageId
        activeAssistantMessageId = null
        _uiState.update { state ->
            state.copy(
                isSending = false,
                streamStatusText = null,
                activeAssistantMessageId = null,
                composerMessage = "\u5df2\u505c\u6b62\u56de\u7b54",
                chatItems = state.chatItems.map { item ->
                    if (
                        item is GuideChatItem.Message &&
                        item.message.id == targetId &&
                        item.message.content.isBlank()
                    ) {
                        item.copy(message = item.message.copy(content = "\u5df2\u505c\u6b62\u56de\u7b54\u3002"))
                    } else {
                        item
                    }
                },
                scrollTick = state.scrollTick + 1,
            )
        }
        persistCurrentSession()
    }

    private fun toggleInputMode() {
        _uiState.update { state ->
            state.copy(
                inputMode = if (state.inputMode == ChatInputMode.TEXT) ChatInputMode.VOICE else ChatInputMode.TEXT,
                composerMessage = null,
            )
        }
    }

    private fun addPendingImage(uri: String, source: PendingChatImageSource) {
        if (uri.isBlank()) return
        _uiState.update { state ->
            if (state.pendingImages.size >= MAX_PENDING_IMAGES) {
                state.copy(composerMessage = "\u6700\u591a\u4e34\u65f6\u6dfb\u52a0 ${MAX_PENDING_IMAGES} \u5f20\u56fe\u7247\u3002")
            } else {
                state.copy(
                    pendingImages = state.pendingImages + PendingChatImage(
                        id = "image-${UUID.randomUUID()}",
                        uri = uri,
                        source = source,
                    ),
                    composerMessage = null,
                )
            }
        }
    }

    private fun removePendingImage(imageId: String) {
        _uiState.update { state ->
            state.copy(
                pendingImages = state.pendingImages.filterNot { it.id == imageId },
                composerMessage = null,
            )
        }
    }

    private fun applyVoiceInput(value: String) {
        val spokenText = value.trim()
        if (spokenText.isBlank()) {
            showComposerNotice("\u6ca1\u6709\u8bc6\u522b\u5230\u8bed\u97f3\u5185\u5bb9\u3002")
            return
        }
        _uiState.update { state ->
            val mergedText = listOf(state.inputText.trim(), spokenText)
                .filter { it.isNotBlank() }
                .joinToString(" ")
            state.copy(inputText = mergedText, inputMode = ChatInputMode.TEXT, composerMessage = null)
        }
    }

    private fun showComposerNotice(message: String) {
        if (message.isBlank()) return
        _uiState.update { it.copy(composerMessage = message) }
    }

    private fun handleStreamEvent(event: ChatEvent) {
        when (event) {
            is ChatEvent.Start -> {
                sessionId = event.sessionId
                if (sessionRepository.isLoggedIn) {
                    localSessionId = event.sessionId
                    _uiState.update { it.copy(currentLocalSessionId = localSessionId) }
                }
                persistCurrentSession()
            }
            is ChatEvent.Status -> _uiState.update { it.copy(streamStatusText = event.text) }
            is ChatEvent.Message -> {
                if (event.mode == "delta" || event.mode == "complete") {
                    appendAssistantText(
                        text = event.content,
                        replace = event.mode == "complete",
                        persistImmediately = event.mode == "complete",
                    )
                }
            }
            is ChatEvent.Delta -> appendAssistantText(event.content)
            is ChatEvent.ProductCards -> appendProductCards(event.items)
            is ChatEvent.Clarification -> appendClarification(event.question, event.options, event.groups)
            is ChatEvent.CompareTable -> appendCompareTable(event.table)
            is ChatEvent.CartUpdate -> {
                _uiState.update {
                    it.copy(
                        cartQuantity = event.cart.totalQuantity,
                        cartFeedbackMessage = event.message,
                        streamStatusText = null,
                        scrollTick = it.scrollTick + 1,
                    )
                }
                appendCartSummary(event.cart)
                persistCurrentSession()
            }
            is ChatEvent.TraceRef -> {
                currentTraceId = event.traceId
                _uiState.update { state ->
                    state.copy(
                        traceId = event.traceId,
                        chatItems = state.chatItems.map { item ->
                            if (item is GuideChatItem.Message && item.message.id == activeAssistantMessageId) {
                                item.copy(message = item.message.copy(traceId = event.traceId))
                            } else {
                                item
                            }
                        },
                    )
                }
                persistCurrentSession()
            }
            ChatEvent.Done -> {
                streamingJob = null
                activeAssistantMessageId = null
                _uiState.update {
                    it.copy(
                        isSending = false,
                        streamStatusText = null,
                        activeAssistantMessageId = null,
                        scrollTick = it.scrollTick + 1,
                    )
                }
                persistCurrentSession()
                refreshHistorySessions()
            }
            is ChatEvent.Error -> showError(event.message)
        }
    }

    private fun appendAssistantText(
        text: String,
        replace: Boolean = false,
        persistImmediately: Boolean = false,
    ) {
        val targetId = activeAssistantMessageId ?: return
        _uiState.update { state ->
            state.copy(
                chatItems = state.chatItems.map { item ->
                    if (item is GuideChatItem.Message && item.message.id == targetId) {
                        val nextContent = if (replace) text else item.message.content + text
                        item.copy(message = item.message.copy(content = nextContent))
                    } else {
                        item
                    }
                },
                scrollTick = state.scrollTick + 1,
            )
        }
        if (persistImmediately) {
            persistCurrentSession()
        } else {
            schedulePersistCurrentSession()
        }
    }

    private fun appendProductCards(items: List<ChatProductCard>) {
        val cards = items.map { it.toUiModel() }.filter { it.productId.isNotBlank() }
        if (cards.isEmpty()) return
        _uiState.update { state ->
            state.copy(
                chatItems = state.chatItems + GuideChatItem.ProductCards(
                    id = "cards-${System.currentTimeMillis()}",
                    cards = cards,
                ),
                scrollTick = state.scrollTick + 1,
            )
        }
        persistCurrentSession()
    }

    private fun appendClarification(
        question: String,
        options: List<String>,
        groups: List<ChatClarificationGroup> = emptyList(),
    ) {
        _uiState.update { state ->
            state.copy(
                pendingClarification = GuidePendingClarification(
                    question = question,
                    options = options,
                    groups = groups,
                ),
                scrollTick = state.scrollTick + 1,
            )
        }
        persistCurrentSession()
    }

    private fun appendCompareTable(table: ChatCompareTable) {
        _uiState.update { state ->
            state.copy(
                chatItems = state.chatItems + GuideChatItem.CompareTable(
                    id = "compare-${System.currentTimeMillis()}",
                    columns = table.columns,
                    rows = table.rows,
                    conclusion = table.conclusion,
                ),
                scrollTick = state.scrollTick + 1,
            )
        }
        persistCurrentSession()
    }

    private fun appendCartSummary(cart: Cart) {
        _uiState.update { state ->
            state.copy(
                chatItems = state.chatItems + GuideChatItem.CartSummary(
                    id = "cart-summary-${System.currentTimeMillis()}",
                    cart = cart,
                ),
                scrollTick = state.scrollTick + 1,
            )
        }
    }

    private fun showError(message: String) {
        streamingJob = null
        val targetId = activeAssistantMessageId
        activeAssistantMessageId = null
        _uiState.update { state ->
            state.copy(
                isSending = false,
                streamStatusText = null,
                activeAssistantMessageId = null,
                errorMessage = message,
                chatItems = state.chatItems.map { item ->
                    if (
                        item is GuideChatItem.Message &&
                        item.message.id == targetId &&
                        item.message.content.isBlank()
                    ) {
                        item.copy(message = item.message.copy(content = "\u62b1\u6b49\uff0c\u6682\u65f6\u65e0\u6cd5\u5b8c\u6210\u63a8\u8350\u3002"))
                    } else {
                        item
                    }
                },
                scrollTick = state.scrollTick + 1,
            )
        }
        persistCurrentSession()
    }

    private fun addProductToCart(productId: String) {
        if (_uiState.value.addingProductId != null) return
        if (!sessionRepository.isLoggedIn) {
            _uiState.update {
                it.copy(cartFeedbackMessage = "\u8bf7\u5148\u767b\u5f55\u540e\u518d\u52a0\u5165\u8d2d\u7269\u8f66\u3002\u4f60\u4ecd\u7136\u53ef\u4ee5\u7ee7\u7eed\u6e38\u5ba2\u804a\u5929\u3002")
            }
            return
        }
        _uiState.update { it.copy(addingProductId = productId, cartFeedbackMessage = null) }
        viewModelScope.launch(dispatcher) {
            runCatching {
                cartRepository.addItem(productId = productId, quantity = 1)
            }.onSuccess { cart ->
                _uiState.update {
                    it.copy(
                        addingProductId = null,
                        cartQuantity = cart.totalQuantity,
                        cartFeedbackMessage = "\u5df2\u52a0\u5165\u8d2d\u7269\u8f66",
                    )
                }
            }.onFailure { throwable ->
                _uiState.update {
                    it.copy(
                        addingProductId = null,
                        cartFeedbackMessage = throwable.chatApiErrorMessage("\u52a0\u5165\u8d2d\u7269\u8f66\u5931\u8d25"),
                    )
                }
            }
        }
    }

    private fun refreshCartBadge() {
        if (!sessionRepository.isLoggedIn) {
            _uiState.update { it.copy(cartQuantity = 0) }
            return
        }
        viewModelScope.launch(dispatcher) {
            runCatching { cartRepository.getCart() }
                .onSuccess { cart -> _uiState.update { it.copy(cartQuantity = cart.totalQuantity) } }
        }
    }

    private fun refreshIdentity() {
        switchIdentity(sessionRepository.historyIdentityKey)
    }

    private fun refreshHistorySessions() {
        viewModelScope.launch(dispatcher) {
            runCatching {
                withContext(ioDispatcher) {
                    historyRepository.loadSessions(currentIdentityKey)
                }
            }.onSuccess { sessions ->
                _uiState.update { it.copy(historySessions = sessions) }
            }
        }
    }

    private fun openTraceTimeline(traceId: String) {
        if (!debugTraceRepository.isEnabled || traceId.isBlank()) return
        _uiState.update {
            it.copy(
                showTraceTimeline = true,
                isTraceLoading = true,
                traceTimeline = null,
                traceErrorMessage = null,
            )
        }
        viewModelScope.launch(dispatcher) {
            runCatching { debugTraceRepository.getTraceTimeline(traceId) }
                .onSuccess { timeline ->
                    _uiState.update {
                        it.copy(isTraceLoading = false, traceTimeline = timeline, traceErrorMessage = null)
                    }
                }
                .onFailure { error ->
                    _uiState.update {
                        it.copy(isTraceLoading = false, traceErrorMessage = error.message ?: "Trace \u67e5\u8be2\u5931\u8d25")
                    }
                }
        }
    }

    private fun restoreLatestSession() {
        viewModelScope.launch(dispatcher) {
            val session = runCatching {
                withContext(ioDispatcher) {
                    historyRepository.loadLatestSession(currentIdentityKey)
                }
            }.getOrNull()
            if (session == null) {
                startNewChat()
            } else {
                applyHistorySession(session)
            }
            refreshHistorySessions()
        }
    }

    private fun restoreSession(sessionLocalId: String) {
        viewModelScope.launch(dispatcher) {
            val session = runCatching {
                withContext(ioDispatcher) {
                    historyRepository.loadSession(currentIdentityKey, sessionLocalId)
                }
            }.getOrNull() ?: return@launch
            applyHistorySession(session)
        }
    }

    private fun switchIdentity(identityKey: String) {
        if (identityKey == currentIdentityKey) return
        streamingJob?.cancel()
        streamingJob = null
        pendingPersistJob?.cancel()
        pendingPersistJob = null
        currentIdentityKey = identityKey
        localSessionId = newLocalSessionId()
        sessionId = null
        createdAt = System.currentTimeMillis()
        activeAssistantMessageId = null
        lastUserMessage = null
        currentTraceId = null
        restoreLatestSession()
        refreshCartBadge()
    }

    private fun applyHistorySession(session: ChatHistorySessionDto) {
        localSessionId = session.localSessionId
        sessionId = session.backendSessionId
        createdAt = session.createdAt
        activeAssistantMessageId = null
        currentTraceId = session.items.lastOrNull { it.type == "message" && it.traceId != null }?.traceId
        lastUserMessage = session.items.lastOrNull { it.type == "message" && it.role == "user" }?.content
        _uiState.update {
            it.copy(
                inputText = "",
                inputMode = ChatInputMode.TEXT,
                pendingImages = emptyList(),
                composerMessage = null,
                chatItems = welcomeItems() + session.items.mapNotNull { item -> item.toUiItem() },
                currentLocalSessionId = localSessionId,
                historyRevision = it.historyRevision + 1,
                isSending = false,
                streamStatusText = null,
                activeAssistantMessageId = null,
                traceId = currentTraceId,
                traceTimeline = null,
                traceErrorMessage = null,
                errorMessage = null,
                pendingClarification = null,
                scrollTick = it.scrollTick + 1,
            )
        }
    }

    private fun startNewChat() {
        streamingJob?.cancel()
        streamingJob = null
        localSessionId = newLocalSessionId()
        sessionId = null
        createdAt = System.currentTimeMillis()
        activeAssistantMessageId = null
        lastUserMessage = null
        currentTraceId = null
        _uiState.update {
            it.copy(
                inputText = "",
                inputMode = ChatInputMode.TEXT,
                pendingImages = emptyList(),
                composerMessage = null,
                chatItems = welcomeItems(),
                currentLocalSessionId = localSessionId,
                historyRevision = it.historyRevision + 1,
                isSending = false,
                streamStatusText = null,
                activeAssistantMessageId = null,
                traceId = null,
                traceTimeline = null,
                traceErrorMessage = null,
                errorMessage = null,
                pendingClarification = null,
                scrollTick = it.scrollTick + 1,
            )
        }
        persistCurrentSession(allowEmpty = true, bumpHistoryRevision = true)
    }

    private fun deleteHistorySession(sessionLocalId: String) {
        viewModelScope.launch(dispatcher) {
            val deletedCurrentSession = sessionLocalId == localSessionId
            withContext(ioDispatcher) {
                historyRepository.deleteSession(currentIdentityKey, sessionLocalId)
            }

            if (deletedCurrentSession) {
                val latest = withContext(ioDispatcher) {
                    historyRepository.loadLatestSession(currentIdentityKey)
                }
                if (latest == null) {
                    startNewChat()
                } else {
                    applyHistorySession(latest)
                }
            } else {
                _uiState.update { it.copy(historyRevision = it.historyRevision + 1) }
            }
            refreshHistorySessions()
        }
    }

    private fun persistCurrentSession(
        allowEmpty: Boolean = false,
        bumpHistoryRevision: Boolean = false,
    ) {
        pendingPersistJob?.cancel()
        pendingPersistJob = null
        persistCurrentSessionNow(allowEmpty = allowEmpty, bumpHistoryRevision = bumpHistoryRevision)
    }

    private fun schedulePersistCurrentSession() {
        pendingPersistJob?.cancel()
        pendingPersistJob = viewModelScope.launch(dispatcher) {
            delay(STREAM_DELTA_PERSIST_DELAY_MS)
            pendingPersistJob = null
            persistCurrentSessionNow()
        }
    }

    private fun persistCurrentSessionNow(
        allowEmpty: Boolean = false,
        bumpHistoryRevision: Boolean = false,
    ) {
        val state = _uiState.value
        val historyItems = state.chatItems.mapNotNull { it.toHistoryItem() }
        if (historyItems.isEmpty() && !allowEmpty) return
        val now = System.currentTimeMillis()
        val session = ChatHistorySessionDto(
            localSessionId = localSessionId,
            backendSessionId = sessionId,
            title = historyItems.firstOrNull { it.role == "user" }?.content?.take(24) ?: "\u65b0\u5bf9\u8bdd",
            createdAt = createdAt,
            updatedAt = now,
            items = historyItems,
        )
        val identityKey = currentIdentityKey
        viewModelScope.launch(ioDispatcher) {
            historyRepository.saveSession(identityKey = identityKey, session = session)
            if (bumpHistoryRevision) {
                _uiState.update { it.copy(historyRevision = it.historyRevision + 1) }
            }
            if (!sessionRepository.isLoggedIn || bumpHistoryRevision) {
                refreshHistorySessions()
            }
        }
    }

    private fun ChatProductCard.toUiModel(): GuideProductCard {
        return GuideProductCard(
            productId = productId,
            name = name,
            price = price,
            imageUrl = imageUrl,
            reason = reason,
            averageRating = averageRating,
            reviewCount = reviewCount,
            myRating = myRating,
            highlights = highlights,
            risks = risks,
            bestSku = bestSku?.toUiSku(),
            priceRange = priceRange?.toUiPriceRange(),
            reviewSummary = reviewSummary,
        )
    }

    private fun GuideChatItem.toHistoryItem(): ChatHistoryItemDto? {
        return when (this) {
            is GuideChatItem.Message -> {
                if (id == WELCOME_ID) return null
                ChatHistoryItemDto(
                    id = id,
                    type = "message",
                    role = message.role.name.lowercase(),
                    content = message.content,
                    traceId = message.traceId,
                    attachments = message.attachments.map { it.toHistoryAttachment() },
                )
            }
            is GuideChatItem.ProductCards -> {
                val cards = cards.filter { it.productId.isNotBlank() }
                if (cards.isEmpty()) {
                    null
                } else {
                    ChatHistoryItemDto(
                        id = id,
                        type = "product_cards",
                        cards = cards.map { it.toHistoryCard() },
                    )
                }
            }
            is GuideChatItem.Clarification -> ChatHistoryItemDto(
                id = id,
                type = "clarification",
                question = question,
                options = options,
            )
            is GuideChatItem.CompareTable -> ChatHistoryItemDto(
                id = id,
                type = "compare_table",
                columns = columns,
                rows = rows,
                conclusion = conclusion,
            )
            is GuideChatItem.CartSummary -> ChatHistoryItemDto(
                id = id,
                type = "cart_summary",
                cart = Json.parseToJsonElement(Json.encodeToString(cart.toHistoryCart())),
            )
        }
    }

    private fun ChatHistoryItemDto.toUiItem(): GuideChatItem? {
        return when (type) {
            "message" -> {
                val restoredRole = if (role == "user") GuideMessageRole.USER else GuideMessageRole.ASSISTANT
                val restoredContent = if (restoredRole == GuideMessageRole.ASSISTANT) {
                    content.orEmpty().withoutProductCardPlaceholders()
                } else {
                    content.orEmpty()
                }
                if (restoredContent.isBlank()) {
                    null
                } else {
                    GuideChatItem.Message(
                        id = id,
                        message = GuideMessage(
                            id = id,
                            role = restoredRole,
                            content = restoredContent,
                            traceId = traceId,
                            attachments = attachments.map { it.toUiAttachment() },
                        ),
                    )
                }
            }
            "product_cards" -> {
                val restoredCards = cards.map { it.toUiCard() }.filter { it.productId.isNotBlank() }
                if (restoredCards.isEmpty()) {
                    null
                } else {
                    GuideChatItem.ProductCards(id = id, cards = restoredCards)
                }
            }
            "clarification" -> GuideChatItem.Clarification(
                id = id,
                question = question.orEmpty(),
                options = options,
            )
            "compare_table" -> GuideChatItem.CompareTable(
                id = id,
                columns = columns,
                rows = rows,
                conclusion = conclusion.orEmpty(),
            )
            "cart_summary" -> {
                val historyCart = runCatching {
                    cart?.let { Json.decodeFromJsonElement(ChatHistoryCartDto.serializer(), it) }
                }.getOrNull()
                historyCart?.let { GuideChatItem.CartSummary(id = id, cart = it.toDomain()) }
            }
            else -> null
        }
    }

    private fun GuideProductCard.toHistoryCard(): ChatHistoryProductCardDto {
        return ChatHistoryProductCardDto(
            productId = productId,
            name = name,
            price = price,
            imageUrl = imageUrl,
            reason = reason,
            averageRating = averageRating,
            reviewCount = reviewCount,
            myRating = myRating,
            highlights = highlights,
            risks = risks,
            bestSku = bestSku?.toHistorySku(),
            priceRange = priceRange?.toHistoryPriceRange(),
            reviewSummary = reviewSummary,
        )
    }

    private fun ChatHistoryProductCardDto.toUiCard(): GuideProductCard {
        return GuideProductCard(
            productId = productId,
            name = name,
            price = price,
            imageUrl = imageUrl,
            reason = reason,
            averageRating = averageRating,
            reviewCount = reviewCount,
            myRating = myRating,
            highlights = highlights,
            risks = risks,
            bestSku = bestSku?.toUiSku(),
            priceRange = priceRange?.toUiPriceRange(),
            reviewSummary = reviewSummary,
        )
    }

    private fun ChatProductCardSku.toUiSku(): GuideProductCardSku =
        GuideProductCardSku(
            skuId = skuId,
            properties = properties,
            price = price,
            capacityValue = capacityValue,
            capacityUnit = capacityUnit,
            unitPrice = unitPrice,
            skuPositioning = skuPositioning,
            suitableScene = suitableScene,
            isBestValue = isBestValue,
        )

    private fun ChatProductCardPriceRange.toUiPriceRange(): GuideProductCardPriceRange =
        GuideProductCardPriceRange(min = min, max = max)

    private fun GuideProductCardSku.toHistorySku(): ChatHistoryProductCardSkuDto =
        ChatHistoryProductCardSkuDto(
            skuId = skuId,
            properties = properties,
            price = price,
            capacityValue = capacityValue,
            capacityUnit = capacityUnit,
            unitPrice = unitPrice,
            skuPositioning = skuPositioning,
            suitableScene = suitableScene,
            isBestValue = isBestValue,
        )

    private fun GuideProductCardPriceRange.toHistoryPriceRange(): ChatHistoryProductCardPriceRangeDto =
        ChatHistoryProductCardPriceRangeDto(min = min, max = max)

    private fun ChatHistoryProductCardSkuDto.toUiSku(): GuideProductCardSku =
        GuideProductCardSku(
            skuId = skuId,
            properties = properties,
            price = price,
            capacityValue = capacityValue,
            capacityUnit = capacityUnit,
            unitPrice = unitPrice,
            skuPositioning = skuPositioning,
            suitableScene = suitableScene,
            isBestValue = isBestValue,
        )

    private fun ChatHistoryProductCardPriceRangeDto.toUiPriceRange(): GuideProductCardPriceRange =
        GuideProductCardPriceRange(min = min, max = max)

    private fun Cart.toHistoryCart(): ChatHistoryCartDto =
        ChatHistoryCartDto(
            totalQuantity = totalQuantity,
            totalAmount = totalAmount,
            items = items.map {
                ChatHistoryCartItemDto(
                    id = it.id,
                    productId = it.productId,
                    skuId = it.skuId,
                    name = it.name,
                    price = it.price,
                    imageUrl = it.imageUrl,
                    quantity = it.quantity,
                )
            },
        )

    private fun ChatHistoryCartDto.toDomain(): Cart =
        Cart(
            items = items.map {
                CartItem(
                    id = it.id,
                    productId = it.productId,
                    skuId = it.skuId,
                    name = it.name,
                    price = it.price,
                    imageUrl = it.imageUrl,
                    quantity = it.quantity,
                )
            },
            totalQuantity = totalQuantity,
            totalAmount = totalAmount,
        )

    private fun GuideMessageAttachment.toHistoryAttachment(): ChatHistoryAttachmentDto {
        return ChatHistoryAttachmentDto(
            id = id,
            type = type,
            url = url,
            mimeType = mimeType,
            source = source,
        )
    }

    private fun ChatHistoryAttachmentDto.toUiAttachment(): GuideMessageAttachment {
        return GuideMessageAttachment(
            id = id,
            type = type,
            url = url,
            mimeType = mimeType,
            source = source,
        )
    }

    private companion object {
        const val WELCOME_ID = "welcome"
        const val MAX_PENDING_IMAGES = 3
        const val STREAM_DELTA_PERSIST_DELAY_MS = 400L

        fun welcomeItems(): List<GuideChatItem> = listOf(
            GuideChatItem.Message(
                id = WELCOME_ID,
                message = GuideMessage(
                    id = WELCOME_ID,
                    role = GuideMessageRole.ASSISTANT,
                    content = "我是会寻：懂你所需，替你甄选！\n说说你的需求，我来帮你找到更合适的选择。",
                ),
            ),
        )

        fun newLocalSessionId(): String = "local-${UUID.randomUUID()}"
    }
}

private fun List<PendingChatImage>.toChatAttachments(): List<ChatAttachment> =
    map {
        ChatAttachment(
            id = it.id,
            type = "image",
            url = it.uri,
            source = it.source.name.lowercase(),
        )
    }

private fun List<ChatAttachment>.toGuideMessageAttachments(): List<GuideMessageAttachment> =
    map {
        GuideMessageAttachment(
            id = it.id,
            type = it.type,
            url = it.url,
            mimeType = it.mimeType,
            source = it.source,
        )
    }

private fun String.withoutProductCardPlaceholders(): String {
    return replace(Regex("\\[\\[\\s*(?:PRODUCT_CARD|product_card|product|card)\\s*[:=][^\\]]+\\]\\]"), "").trim()
}

private fun Throwable.chatApiErrorMessage(defaultMessage: String): String {
    val detail = message?.takeIf { it.isNotBlank() }
    return if (detail == null) defaultMessage else "$defaultMessage：$detail"
}

private fun String.isCheckoutNavigationCommand(): Boolean {
    val text = trim().replace(" ", "")
    if (text.isBlank()) return false
    return listOf("去结算", "去下单", "结算", "下单", "确认订单", "提交订单").any { text.contains(it) }
}

@Serializable
private data class ChatHistoryCartDto(
    val items: List<ChatHistoryCartItemDto> = emptyList(),
    val totalQuantity: Int = 0,
    val totalAmount: Double = 0.0,
)

@Serializable
private data class ChatHistoryCartItemDto(
    val id: String,
    val productId: String,
    val skuId: String? = null,
    val name: String,
    val price: Double,
    val imageUrl: String? = null,
    val quantity: Int = 0,
)

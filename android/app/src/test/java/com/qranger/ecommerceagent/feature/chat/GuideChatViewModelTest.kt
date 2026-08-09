package com.qranger.ecommerceagent.feature.chat

import com.qranger.ecommerceagent.core.history.ChatHistorySessionDto
import com.qranger.ecommerceagent.core.history.ChatHistorySessionSummaryDto
import com.qranger.ecommerceagent.domain.model.Cart
import com.qranger.ecommerceagent.domain.model.ChatAttachment
import com.qranger.ecommerceagent.domain.model.ChatClarificationAnswer
import com.qranger.ecommerceagent.domain.model.ChatEvent
import com.qranger.ecommerceagent.domain.model.ChatProductCard
import com.qranger.ecommerceagent.domain.model.CartItem
import com.qranger.ecommerceagent.domain.model.TraceTimeline
import com.qranger.ecommerceagent.domain.model.UserProfile
import com.qranger.ecommerceagent.domain.repository.CartRepository
import com.qranger.ecommerceagent.domain.repository.ChatHistoryRepository
import com.qranger.ecommerceagent.domain.repository.ChatRepository
import com.qranger.ecommerceagent.domain.repository.DebugTraceRepository
import com.qranger.ecommerceagent.domain.repository.SessionRepository
import java.io.IOException
import kotlinx.coroutines.Dispatchers
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class GuideChatViewModelTest {
    @Test
    fun `voice result fills input and returns to text mode`() {
        val viewModel = createViewModel()

        viewModel.handleIntent(GuideChatIntent.ToggleInputMode)
        viewModel.handleIntent(GuideChatIntent.VoiceInputResult("recommend a light laptop"))

        val state = viewModel.uiState.value
        assertEquals("recommend a light laptop", state.inputText)
        assertEquals(ChatInputMode.TEXT, state.inputMode)
    }

    @Test
    fun `pending image can be added and removed`() {
        val viewModel = createViewModel()

        viewModel.handleIntent(GuideChatIntent.PendingImageAdded("content://chat/image1", PendingChatImageSource.CAMERA))
        val image = viewModel.uiState.value.pendingImages.single()

        assertEquals("content://chat/image1", image.uri)
        assertEquals(PendingChatImageSource.CAMERA, image.source)

        viewModel.handleIntent(GuideChatIntent.PendingImageRemoved(image.id))

        assertTrue(viewModel.uiState.value.pendingImages.isEmpty())
    }

    @Test
    fun `image only send is blocked with composer notice`() {
        val chatRepository = FakeChatRepository()
        val viewModel = createViewModel(chatRepository = chatRepository)

        viewModel.handleIntent(GuideChatIntent.PendingImageAdded("content://chat/image1", PendingChatImageSource.GALLERY))
        viewModel.handleIntent(GuideChatIntent.SendClicked)

        assertTrue(chatRepository.sentMessages.isEmpty())
        assertTrue(viewModel.uiState.value.pendingImages.isNotEmpty())
        assertTrue(viewModel.uiState.value.composerMessage.orEmpty().isNotBlank())
    }

    @Test
    fun `text send uploads pending images before streaming and shows them in user message`() {
        val chatRepository = FakeChatRepository()
        val viewModel = createViewModel(chatRepository = chatRepository)

        viewModel.handleIntent(GuideChatIntent.PendingImageAdded("content://chat/image1", PendingChatImageSource.GALLERY))
        viewModel.handleIntent(GuideChatIntent.InputChanged("please find similar products"))
        viewModel.handleIntent(GuideChatIntent.SendClicked)

        assertEquals(listOf("please find similar products"), chatRepository.sentMessages)
        assertEquals(listOf("https://backend.test/image1.jpg"), chatRepository.sentAttachments.single().map { it.url })
        assertTrue(viewModel.uiState.value.pendingImages.isEmpty())
        assertEquals("", viewModel.uiState.value.inputText)

        val userMessage = viewModel.uiState.value.chatItems
            .filterIsInstance<GuideChatItem.Message>()
            .first { it.message.role == GuideMessageRole.USER }
            .message
        assertEquals(listOf("https://backend.test/image1.jpg"), userMessage.attachments.map { it.url })
    }

    @Test
    fun `image upload failure restores input and pending images`() {
        val chatRepository = FakeChatRepository(failUpload = true)
        val viewModel = createViewModel(chatRepository = chatRepository)

        viewModel.handleIntent(GuideChatIntent.PendingImageAdded("content://chat/image1", PendingChatImageSource.GALLERY))
        viewModel.handleIntent(GuideChatIntent.InputChanged("please find similar products"))
        viewModel.handleIntent(GuideChatIntent.SendClicked)

        assertTrue(chatRepository.sentMessages.isEmpty())
        assertEquals("please find similar products", viewModel.uiState.value.inputText)
        assertTrue(viewModel.uiState.value.pendingImages.isNotEmpty())
        assertTrue(viewModel.uiState.value.composerMessage.orEmpty().isNotBlank())
    }

    @Test
    fun `compare first two shortcut sends existing compare prompt`() {
        val chatRepository = FakeChatRepository(
            events = listOf(
                ChatEvent.ProductCards(
                    listOf(
                        ChatProductCard("p1", "Product 1", 99.0, null, "matches need"),
                        ChatProductCard("p2", "Product 2", 129.0, null, "matches need"),
                    ),
                ),
            ),
        )
        val viewModel = createViewModel(chatRepository = chatRepository)

        viewModel.handleIntent(GuideChatIntent.InputChanged("recommend phones"))
        viewModel.handleIntent(GuideChatIntent.SendClicked)
        viewModel.handleIntent(GuideChatIntent.CompareFirstTwoProductsClicked)

        assertEquals(listOf("recommend phones", "对比第一个和第二个"), chatRepository.sentMessages)
    }

    @Test
    fun `cart update appends cart summary item to chat list`() {
        val chatRepository = FakeChatRepository(
            events = listOf(
                ChatEvent.CartUpdate(
                    message = "这是你当前购物车里的商品。",
                    cart = Cart(
                        items = listOf(
                            CartItem(
                                id = "i1",
                                productId = "p1",
                                skuId = null,
                                name = "商品A",
                                price = 199.0,
                                imageUrl = null,
                                quantity = 2,
                            )
                        ),
                        totalQuantity = 2,
                        totalAmount = 398.0,
                    ),
                )
            ),
        )
        val viewModel = createViewModel(chatRepository = chatRepository)

        viewModel.handleIntent(GuideChatIntent.InputChanged("查看购物车"))
        viewModel.handleIntent(GuideChatIntent.SendClicked)

        val cartSummary = viewModel.uiState.value.chatItems.filterIsInstance<GuideChatItem.CartSummary>().last()
        assertEquals(1, cartSummary.cart.items.size)
        assertEquals(2, cartSummary.cart.totalQuantity)
    }

    @Test
    fun `checkout command triggers navigation without streaming chat`() {
        val chatRepository = FakeChatRepository()
        val viewModel = createViewModel(chatRepository = chatRepository)

        viewModel.handleIntent(GuideChatIntent.InputChanged("去结算"))
        viewModel.handleIntent(GuideChatIntent.SendClicked)

        assertTrue(chatRepository.sentMessages.isEmpty())
        assertEquals(1, viewModel.uiState.value.checkoutNavigationTick)
        assertEquals("", viewModel.uiState.value.inputText)
    }
}

private fun createViewModel(
    chatRepository: FakeChatRepository = FakeChatRepository(),
): GuideChatViewModel {
    return GuideChatViewModel(
        chatRepository = chatRepository,
        cartRepository = FakeCartRepository(),
        sessionRepository = FakeSessionRepository(),
        historyRepository = FakeChatHistoryRepository(),
        debugTraceRepository = FakeDebugTraceRepository(),
        dispatcher = Dispatchers.Unconfined,
        ioDispatcher = Dispatchers.Unconfined,
    )
}

private class FakeChatRepository(
    private val events: List<ChatEvent> = emptyList(),
    private val failUpload: Boolean = false,
) : ChatRepository {
    val sentMessages = mutableListOf<String>()
    val sentAttachments = mutableListOf<List<ChatAttachment>>()

    override suspend fun uploadAttachments(attachments: List<ChatAttachment>): List<ChatAttachment> {
        if (failUpload) throw IOException("upload failed")
        return attachments.map { attachment ->
            attachment.copy(url = "https://backend.test/${attachment.id.removePrefix("image-")}.jpg")
        }
    }

    override suspend fun streamChat(
        message: String,
        sessionId: String?,
        clarificationAnswer: List<ChatClarificationAnswer>,
        attachments: List<ChatAttachment>,
        onEvent: (ChatEvent) -> Unit,
    ) {
        sentMessages += message
        sentAttachments += attachments
        events.forEach(onEvent)
        onEvent(ChatEvent.Done)
    }
}

private class FakeCartRepository : CartRepository {
    override suspend fun getCart(): Cart = Cart()

    override suspend fun addItem(productId: String, skuId: String?, quantity: Int): Cart =
        Cart(totalQuantity = quantity, totalAmount = 0.0)

    override suspend fun updateItem(itemId: String, quantity: Int): Cart = Cart()

    override suspend fun deleteItem(itemId: String): Cart = Cart()
}

private class FakeSessionRepository : SessionRepository {
    override val isLoggedIn: Boolean = false
    override val userId: String? = null
    override val account: String? = null
    override val nickname: String? = null
    override val historyIdentityKey: String = "guest"

    override fun save(token: String, user: UserProfile) = Unit

    override fun updateUser(user: UserProfile) = Unit

    override fun clear() = Unit
}

private class FakeChatHistoryRepository : ChatHistoryRepository {
    override suspend fun loadSessions(identityKey: String): List<ChatHistorySessionSummaryDto> = emptyList()

    override suspend fun loadLatestSession(identityKey: String): ChatHistorySessionDto? = null

    override suspend fun loadSession(identityKey: String, localSessionId: String): ChatHistorySessionDto? = null

    override suspend fun saveSession(identityKey: String, session: ChatHistorySessionDto) = Unit

    override suspend fun deleteSession(identityKey: String, localSessionId: String): Boolean = false
}

private class FakeDebugTraceRepository : DebugTraceRepository {
    override val isEnabled: Boolean = false

    override suspend fun getTraceTimeline(traceId: String): TraceTimeline =
        throw UnsupportedOperationException("Trace is not used in this test.")
}

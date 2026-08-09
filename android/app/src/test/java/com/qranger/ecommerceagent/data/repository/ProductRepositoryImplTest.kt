package com.qranger.ecommerceagent.data.repository

import com.qranger.ecommerceagent.data.api.EcommerceApi
import com.qranger.ecommerceagent.data.api.dto.auth.AuthTokenResponseDto
import com.qranger.ecommerceagent.data.api.dto.auth.LoginRequestDto
import com.qranger.ecommerceagent.data.api.dto.auth.ProfileResponseDto
import com.qranger.ecommerceagent.data.api.dto.auth.ProfileUpdateRequestDto
import com.qranger.ecommerceagent.data.api.dto.auth.RegisterRequestDto
import com.qranger.ecommerceagent.data.api.dto.cart.AddCartItemRequestDto
import com.qranger.ecommerceagent.data.api.dto.cart.CartResponseDto
import com.qranger.ecommerceagent.data.api.dto.cart.UpdateCartItemRequestDto
import com.qranger.ecommerceagent.data.api.dto.chat.ChatAttachmentDto
import com.qranger.ecommerceagent.data.api.dto.chat.RemoteChatHistorySessionDetailDto
import com.qranger.ecommerceagent.data.api.dto.chat.RemoteChatHistorySessionListDto
import com.qranger.ecommerceagent.data.api.dto.debug.TraceTimelineResponseDto
import com.qranger.ecommerceagent.data.api.dto.health.HealthResponseDto
import com.qranger.ecommerceagent.data.api.dto.order.AddressListResponseDto
import com.qranger.ecommerceagent.data.api.dto.order.AddressRegionListResponseDto
import com.qranger.ecommerceagent.data.api.dto.order.AddressRequestDto
import com.qranger.ecommerceagent.data.api.dto.order.CreateOrderRequestDto
import com.qranger.ecommerceagent.data.api.dto.order.OrderDetailDto
import com.qranger.ecommerceagent.data.api.dto.order.OrderListResponseDto
import com.qranger.ecommerceagent.data.api.dto.order.UserAddressDto
import com.qranger.ecommerceagent.data.api.dto.product.ProductDetailResponseDto
import com.qranger.ecommerceagent.data.api.dto.product.ProductFaqDto
import com.qranger.ecommerceagent.data.api.dto.product.ProductListResponseDto
import com.qranger.ecommerceagent.data.api.dto.product.ProductReviewDto
import com.qranger.ecommerceagent.data.api.dto.user.UserPreferenceListResponseDto
import com.qranger.ecommerceagent.data.api.dto.user.UserPreferenceUpsertRequestDto
import kotlinx.coroutines.runBlocking
import okhttp3.RequestBody
import org.junit.Assert.assertEquals
import org.junit.Test

class ProductRepositoryImplTest {
    @Test
    fun `product detail maps top level faqs and reviews`() = runBlocking {
        val repository = ProductRepositoryImpl(
            api = FakeEcommerceApi(
                detail = ProductDetailResponseDto(
                    id = "p1",
                    name = "测试精华",
                    category = "美妆护肤",
                    price = 720.0,
                    averageRating = 3.5,
                    reviewCount = 2,
                    description = "修护保湿",
                    faqs = listOf(ProductFaqDto(question = "怎么使用？", answer = "晚间使用。")),
                    reviews = listOf(ProductReviewDto(nickname = "李小米", rating = 2, content = "保湿一般。")),
                ),
            ),
        )

        val detail = repository.getProduct("p1")

        assertEquals("怎么使用？", detail.faqs.single().question)
        assertEquals("晚间使用。", detail.faqs.single().answer)
        assertEquals("李小米", detail.reviews.single().nickname)
        assertEquals(2, detail.reviews.single().rating)
        assertEquals("保湿一般。", detail.reviews.single().content)
        assertEquals(3.5, detail.reviewSummary?.averageRating ?: 0.0, 0.01)
        assertEquals(2, detail.reviewSummary?.count)
    }
}

private class FakeEcommerceApi(
    private val detail: ProductDetailResponseDto,
) : EcommerceApi {
    override suspend fun health(): HealthResponseDto = unused()

    override suspend fun products(page: Int, pageSize: Int, category: String?): ProductListResponseDto = unused()

    override suspend fun productDetail(productId: String): ProductDetailResponseDto = detail

    override suspend fun login(request: LoginRequestDto): AuthTokenResponseDto = unused()

    override suspend fun register(request: RegisterRequestDto): AuthTokenResponseDto = unused()

    override suspend fun updateProfile(request: ProfileUpdateRequestDto): ProfileResponseDto = unused()

    override suspend fun cartItems(): CartResponseDto = unused()

    override suspend fun addCartItem(request: AddCartItemRequestDto): CartResponseDto = unused()

    override suspend fun deleteCartItem(itemId: String): CartResponseDto = unused()

    override suspend fun updateCartItem(itemId: String, request: UpdateCartItemRequestDto): CartResponseDto = unused()

    override suspend fun traceTimeline(traceId: String): TraceTimelineResponseDto = unused()

    override suspend fun chatSessions(): RemoteChatHistorySessionListDto = unused()

    override suspend fun chatSession(sessionId: String): RemoteChatHistorySessionDetailDto = unused()

    override suspend fun deleteChatSession(sessionId: String) = Unit

    override suspend fun uploadChatAttachment(
        filename: String?,
        userId: String?,
        body: RequestBody,
    ): ChatAttachmentDto = unused()

    override suspend fun userPreferences(): UserPreferenceListResponseDto = unused()

    override suspend fun upsertUserPreference(key: String, request: UserPreferenceUpsertRequestDto) = Unit

    override suspend fun deleteUserPreference(key: String) = Unit

    override suspend fun addresses(): AddressListResponseDto = unused()

    override suspend fun addressRegions(parentCode: String?): AddressRegionListResponseDto = unused()

    override suspend fun createAddress(request: AddressRequestDto): UserAddressDto = unused()

    override suspend fun updateAddress(addressId: String, request: AddressRequestDto): UserAddressDto = unused()

    override suspend fun deleteAddress(addressId: String) = Unit

    override suspend fun createOrder(request: CreateOrderRequestDto): OrderDetailDto = unused()

    override suspend fun orders(): OrderListResponseDto = unused()

    override suspend fun orderDetail(orderId: String): OrderDetailDto = unused()
}

private fun <T> unused(): T = throw UnsupportedOperationException("Not used in this test.")

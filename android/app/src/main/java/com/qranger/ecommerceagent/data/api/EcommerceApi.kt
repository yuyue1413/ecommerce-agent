package com.qranger.ecommerceagent.data.api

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
import com.qranger.ecommerceagent.data.api.dto.order.AddressRegionListResponseDto
import com.qranger.ecommerceagent.data.api.dto.order.AddressListResponseDto
import com.qranger.ecommerceagent.data.api.dto.order.AddressRequestDto
import com.qranger.ecommerceagent.data.api.dto.order.CreateOrderRequestDto
import com.qranger.ecommerceagent.data.api.dto.order.OrderDetailDto
import com.qranger.ecommerceagent.data.api.dto.order.OrderListResponseDto
import com.qranger.ecommerceagent.data.api.dto.order.UserAddressDto
import com.qranger.ecommerceagent.data.api.dto.product.ProductDetailResponseDto
import com.qranger.ecommerceagent.data.api.dto.product.ProductListResponseDto
import com.qranger.ecommerceagent.data.api.dto.user.UserPreferenceListResponseDto
import com.qranger.ecommerceagent.data.api.dto.user.UserPreferenceUpsertRequestDto
import okhttp3.RequestBody
import retrofit2.http.Body
import retrofit2.http.DELETE
import retrofit2.http.GET
import retrofit2.http.PATCH
import retrofit2.http.POST
import retrofit2.http.Path
import retrofit2.http.Query
import retrofit2.http.PUT

interface EcommerceApi {
    @GET("api/health")
    suspend fun health(): HealthResponseDto

    @GET("api/products")
    suspend fun products(
        @Query("page") page: Int = 1,
        @Query("page_size") pageSize: Int = 100,
        @Query("category") category: String? = null,
    ): ProductListResponseDto

    @GET("api/products/{id}")
    suspend fun productDetail(@Path("id") productId: String): ProductDetailResponseDto

    @POST("api/auth/login")
    suspend fun login(@Body request: LoginRequestDto): AuthTokenResponseDto

    @POST("api/auth/register")
    suspend fun register(@Body request: RegisterRequestDto): AuthTokenResponseDto

    @PATCH("api/users/me")
    suspend fun updateProfile(@Body request: ProfileUpdateRequestDto): ProfileResponseDto

    @GET("api/cart/items")
    suspend fun cartItems(): CartResponseDto

    @POST("api/cart/items")
    suspend fun addCartItem(@Body request: AddCartItemRequestDto): CartResponseDto

    @DELETE("api/cart/items/{item_id}")
    suspend fun deleteCartItem(@Path("item_id") itemId: String): CartResponseDto

    @PATCH("api/cart/items/{item_id}")
    suspend fun updateCartItem(
        @Path("item_id") itemId: String,
        @Body request: UpdateCartItemRequestDto,
    ): CartResponseDto

    @GET("api/debug/traces/{trace_id}")
    suspend fun traceTimeline(
        @Path("trace_id") traceId: String,
    ): TraceTimelineResponseDto

    @GET("api/chat/sessions")
    suspend fun chatSessions(): RemoteChatHistorySessionListDto

    @GET("api/chat/sessions/{session_id}")
    suspend fun chatSession(@Path("session_id") sessionId: String): RemoteChatHistorySessionDetailDto

    @DELETE("api/chat/sessions/{session_id}")
    suspend fun deleteChatSession(@Path("session_id") sessionId: String)

    @POST("api/chat/attachments")
    suspend fun uploadChatAttachment(
        @Query("filename") filename: String? = null,
        @Query("user_id") userId: String? = null,
        @Body body: RequestBody,
    ): ChatAttachmentDto

    @GET("api/users/me/preferences")
    suspend fun userPreferences(): UserPreferenceListResponseDto

    @PUT("api/users/me/preferences/{key}")
    suspend fun upsertUserPreference(
        @Path("key") key: String,
        @Body request: UserPreferenceUpsertRequestDto,
    )

    @DELETE("api/users/me/preferences/{key}")
    suspend fun deleteUserPreference(@Path("key") key: String)

    @GET("api/users/me/addresses")
    suspend fun addresses(): AddressListResponseDto

    @GET("api/address-regions")
    suspend fun addressRegions(@Query("parent_code") parentCode: String? = null): AddressRegionListResponseDto

    @POST("api/users/me/addresses")
    suspend fun createAddress(@Body request: AddressRequestDto): UserAddressDto

    @PUT("api/users/me/addresses/{address_id}")
    suspend fun updateAddress(
        @Path("address_id") addressId: String,
        @Body request: AddressRequestDto,
    ): UserAddressDto

    @DELETE("api/users/me/addresses/{address_id}")
    suspend fun deleteAddress(@Path("address_id") addressId: String)

    @POST("api/orders")
    suspend fun createOrder(@Body request: CreateOrderRequestDto): OrderDetailDto

    @GET("api/orders")
    suspend fun orders(): OrderListResponseDto

    @GET("api/orders/{order_id}")
    suspend fun orderDetail(@Path("order_id") orderId: String): OrderDetailDto
}

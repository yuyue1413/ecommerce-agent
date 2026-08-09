package com.qranger.ecommerceagent.core.di

import android.content.Context
import com.qranger.ecommerceagent.core.network.NetworkModule
import com.qranger.ecommerceagent.core.history.ChatHistoryStores
import com.qranger.ecommerceagent.data.api.stream.ChatStreamClient
import com.qranger.ecommerceagent.data.repository.AddressRepositoryImpl
import com.qranger.ecommerceagent.data.repository.AddressRegionRepositoryImpl
import com.qranger.ecommerceagent.data.repository.AuthRepositoryImpl
import com.qranger.ecommerceagent.data.repository.CartRepositoryImpl
import com.qranger.ecommerceagent.data.repository.ChatHistoryRepositoryImpl
import com.qranger.ecommerceagent.data.repository.ChatRepositoryImpl
import com.qranger.ecommerceagent.data.repository.DebugTraceRepositoryImpl
import com.qranger.ecommerceagent.data.repository.OrderRepositoryImpl
import com.qranger.ecommerceagent.data.repository.ProductRepositoryImpl
import com.qranger.ecommerceagent.data.repository.SessionRepositoryImpl
import com.qranger.ecommerceagent.data.repository.UserRepositoryImpl
import com.qranger.ecommerceagent.data.repository.UserPreferenceRepositoryImpl
import com.qranger.ecommerceagent.domain.repository.AddressRepository
import com.qranger.ecommerceagent.domain.repository.AddressRegionRepository
import com.qranger.ecommerceagent.domain.repository.AuthRepository
import com.qranger.ecommerceagent.domain.repository.CartRepository
import com.qranger.ecommerceagent.domain.repository.ChatHistoryRepository
import com.qranger.ecommerceagent.domain.repository.ChatRepository
import com.qranger.ecommerceagent.domain.repository.DebugTraceRepository
import com.qranger.ecommerceagent.domain.repository.OrderRepository
import com.qranger.ecommerceagent.domain.repository.ProductRepository
import com.qranger.ecommerceagent.domain.repository.SessionRepository
import com.qranger.ecommerceagent.domain.repository.UserRepository
import com.qranger.ecommerceagent.domain.repository.UserPreferenceRepository

object AppContainer {
    private lateinit var appContext: Context

    fun init(context: Context) {
        appContext = context.applicationContext
    }

    val sessionRepository: SessionRepository by lazy {
        SessionRepositoryImpl()
    }

    val authRepository: AuthRepository by lazy {
        AuthRepositoryImpl(
            api = NetworkModule.ecommerceApi,
            sessionRepository = sessionRepository,
        )
    }

    val userRepository: UserRepository by lazy {
        UserRepositoryImpl(
            api = NetworkModule.ecommerceApi,
            sessionRepository = sessionRepository,
        )
    }

    val cartRepository: CartRepository by lazy {
        CartRepositoryImpl(api = NetworkModule.ecommerceApi)
    }

    val addressRepository: AddressRepository by lazy {
        AddressRepositoryImpl(api = NetworkModule.ecommerceApi)
    }

    val addressRegionRepository: AddressRegionRepository by lazy {
        AddressRegionRepositoryImpl(api = NetworkModule.ecommerceApi)
    }

    val orderRepository: OrderRepository by lazy {
        OrderRepositoryImpl(api = NetworkModule.ecommerceApi)
    }

    val productRepository: ProductRepository by lazy {
        ProductRepositoryImpl(api = NetworkModule.ecommerceApi)
    }

    val chatHistoryRepository: ChatHistoryRepository by lazy {
        ChatHistoryRepositoryImpl(
            api = NetworkModule.ecommerceApi,
            sessionRepository = sessionRepository,
            localStore = ChatHistoryStores.default(),
        )
    }

    val debugTraceRepository: DebugTraceRepository by lazy {
        DebugTraceRepositoryImpl(api = NetworkModule.ecommerceApi)
    }

    val userPreferenceRepository: UserPreferenceRepository by lazy {
        UserPreferenceRepositoryImpl(api = NetworkModule.ecommerceApi)
    }

    val chatRepository: ChatRepository by lazy {
        ChatRepositoryImpl(
            chatStreamClient = ChatStreamClient(),
            api = NetworkModule.ecommerceApi,
            appContext = appContext,
            sessionRepository = sessionRepository,
        )
    }
}

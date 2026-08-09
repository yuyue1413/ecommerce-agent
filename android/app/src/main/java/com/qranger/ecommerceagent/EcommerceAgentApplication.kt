package com.qranger.ecommerceagent

import android.app.Application
import com.qranger.ecommerceagent.core.di.AppContainer
import com.qranger.ecommerceagent.core.history.ChatHistoryStores
import com.qranger.ecommerceagent.core.session.AuthSession

class EcommerceAgentApplication : Application() {
    override fun onCreate() {
        super.onCreate()
        AppContainer.init(this)
        AuthSession.init(this)
        ChatHistoryStores.init(this)
    }
}

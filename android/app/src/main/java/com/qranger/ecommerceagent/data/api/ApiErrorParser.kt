package com.qranger.ecommerceagent.data.api

import com.qranger.ecommerceagent.core.network.NetworkModule
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import retrofit2.HttpException

fun Throwable.apiErrorMessage(defaultMessage: String): String {
    val body = (this as? HttpException)
        ?.response()
        ?.errorBody()
        ?.string()
        ?: return defaultMessage
    return runCatching {
        val json = NetworkModule.json.parseToJsonElement(body).jsonObject
        val detail = json["detail"]?.jsonObject
        detail?.get("message")?.jsonPrimitive?.content ?: defaultMessage
    }.getOrDefault(defaultMessage)
}

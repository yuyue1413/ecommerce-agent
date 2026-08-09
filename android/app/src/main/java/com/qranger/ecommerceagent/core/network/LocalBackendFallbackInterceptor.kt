package com.qranger.ecommerceagent.core.network

import java.io.IOException
import java.net.ConnectException
import java.net.NoRouteToHostException
import java.net.SocketTimeoutException
import java.net.UnknownHostException
import okhttp3.HttpUrl
import okhttp3.HttpUrl.Companion.toHttpUrlOrNull
import okhttp3.Interceptor
import okhttp3.Response

internal class LocalBackendFallbackInterceptor(
    baseUrlCandidates: List<String>,
) : Interceptor {
    private val candidateUrls: List<HttpUrl> = baseUrlCandidates.mapNotNull { it.toHttpUrlOrNull() }

    override fun intercept(chain: Interceptor.Chain): Response {
        val request = chain.request()
        val matchingBase = candidateUrls.firstOrNull { request.url.sameOrigin(it) }
            ?: return chain.proceed(request)
        val candidates = listOf(matchingBase) + candidateUrls.filterNot { it.sameOrigin(matchingBase) }

        var lastFailure: IOException? = null
        for ((index, candidate) in candidates.withIndex()) {
            val retryRequest = if (request.url.sameOrigin(candidate)) {
                request
            } else {
                request.newBuilder()
                    .url(request.url.rewriteOrigin(candidate))
                    .build()
            }

            try {
                return chain.proceed(retryRequest)
            } catch (exc: IOException) {
                if (!shouldRetryLocalBackendFailure(exc) || index == candidates.lastIndex) {
                    throw exc
                }
                lastFailure = exc
            }
        }

        throw lastFailure ?: IOException("Local backend is unavailable")
    }
}

internal fun shouldRetryLocalBackendFailure(exc: IOException): Boolean =
    exc is ConnectException ||
        exc is NoRouteToHostException ||
        exc is UnknownHostException ||
        (exc is SocketTimeoutException && exc.message.orEmpty().contains("connect", ignoreCase = true))

private fun HttpUrl.sameOrigin(other: HttpUrl): Boolean =
    scheme == other.scheme && host == other.host && port == other.port

private fun HttpUrl.rewriteOrigin(baseUrl: HttpUrl): HttpUrl =
    newBuilder()
        .scheme(baseUrl.scheme)
        .host(baseUrl.host)
        .port(baseUrl.port)
        .build()

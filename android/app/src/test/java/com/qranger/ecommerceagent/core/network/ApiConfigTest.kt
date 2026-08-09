package com.qranger.ecommerceagent.core.network

import java.io.IOException
import java.net.ConnectException
import java.net.NoRouteToHostException
import java.net.SocketTimeoutException
import java.net.UnknownHostException
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class ApiConfigTest {
    @Test
    fun debugBaseUrlUsesAdbReverseLoopbackAddress() {
        assertEquals("http://127.0.0.1:8000/", ApiConfig.BASE_URL)
    }

    @Test
    fun baseUrlCandidatesTryAdbReverseBeforeEmulatorHostAddress() {
        assertEquals(
            listOf("http://127.0.0.1:8000/", "http://10.0.2.2:8000/"),
            ApiConfig.BASE_URL_CANDIDATES,
        )
    }

    @Test
    fun localFallbackBaseUrlsMirrorPrimaryPort() {
        assertEquals(
            listOf("http://10.0.2.2:8001/"),
            ApiConfig.localFallbackBaseUrls("http://127.0.0.1:8001/"),
        )
    }

    @Test
    fun localBackendFallbackRetriesOnlyConnectionFailures() {
        assertTrue(shouldRetryLocalBackendFailure(ConnectException("failed to connect")))
        assertTrue(shouldRetryLocalBackendFailure(NoRouteToHostException("no route")))
        assertTrue(shouldRetryLocalBackendFailure(UnknownHostException("host")))
        assertTrue(shouldRetryLocalBackendFailure(SocketTimeoutException("connect timed out")))

        assertFalse(shouldRetryLocalBackendFailure(SocketTimeoutException("timeout reading response")))
        assertFalse(shouldRetryLocalBackendFailure(IOException("stream was reset")))
    }
}

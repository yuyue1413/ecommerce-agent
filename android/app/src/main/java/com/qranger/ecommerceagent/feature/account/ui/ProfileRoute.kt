package com.qranger.ecommerceagent.feature.account.ui

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.List
import androidx.compose.material.icons.automirrored.filled.Login
import androidx.compose.material.icons.automirrored.filled.Logout
import androidx.compose.material.icons.filled.AutoAwesome
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material.icons.filled.LocationOn
import androidx.compose.material.icons.filled.Person
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.lifecycle.viewmodel.compose.viewModel
import com.qranger.ecommerceagent.feature.account.AccountUiState
import com.qranger.ecommerceagent.feature.account.AccountViewModel
import com.qranger.ecommerceagent.domain.model.UserPreference
import com.qranger.ecommerceagent.core.designsystem.component.NectarPalette
import com.qranger.ecommerceagent.core.designsystem.component.NectarPrimaryButton
import com.qranger.ecommerceagent.core.designsystem.component.NectarStatusPill
import com.qranger.ecommerceagent.core.designsystem.component.NectarStatusTone

@Composable
fun ProfileRoute(
    onBack: (() -> Unit)? = null,
    onOpenOrders: () -> Unit,
    onOpenDetails: () -> Unit,
    onOpenAddress: () -> Unit,
    onLogin: () -> Unit,
    viewModel: AccountViewModel = viewModel(),
) {
    val uiState by viewModel.uiState.collectAsState()

    LaunchedEffect(Unit) {
        viewModel.refresh()
    }

    Scaffold(
        containerColor = NectarPalette.Background,
        topBar = { AccountTopBar(title = "个人中心", onBack = onBack) },
    ) { padding ->
        LazyColumn(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding)
                .padding(horizontal = 20.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            item {
                AccountHeader(uiState = uiState, onLogin = onLogin)
            }
            item {
                ProfileActionRow(
                    icon = Icons.AutoMirrored.Filled.List,
                    title = "我的订单",
                    onClick = onOpenOrders,
                )
            }
            item {
                ProfileActionRow(
                    icon = Icons.Filled.Person,
                    title = "我的资料",
                    onClick = onOpenDetails,
                )
            }
            item {
                ProfileActionRow(
                    icon = Icons.Filled.LocationOn,
                    title = "收货地址",
                    onClick = onOpenAddress,
                )
            }
            item {
                MemoryManagementCard(
                    uiState = uiState,
                    onDeletePreference = { viewModel.deletePreference(it) },
                    onLogin = onLogin,
                )
            }
            item {
                Spacer(modifier = Modifier.height(10.dp))
                if (uiState.isLoggedIn) {
                    OutlinedButton(
                        onClick = {
                            viewModel.logout()
                            onLogin()
                        },
                        modifier = Modifier.fillParentMaxWidth(),
                    ) {
                        Icon(Icons.AutoMirrored.Filled.Logout, contentDescription = null)
                        Spacer(modifier = Modifier.size(8.dp))
                        Text("退出登录")
                    }
                } else {
                    NectarPrimaryButton(text = "去登录", onClick = onLogin)
                }
            }
        }
    }
}

@Composable
private fun MemoryManagementCard(
    uiState: AccountUiState,
    onDeletePreference: (String) -> Unit,
    onLogin: () -> Unit,
) {
    AccountCard {
        Column(verticalArrangement = Arrangement.spacedBy(10.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                Box(
                    modifier = Modifier
                        .size(38.dp)
                        .clip(androidx.compose.foundation.shape.RoundedCornerShape(14.dp))
                        .background(NectarPalette.GreenSoft),
                    contentAlignment = Alignment.Center,
                ) {
                    Icon(Icons.Filled.AutoAwesome, contentDescription = null, tint = NectarPalette.Green)
                }
                Column(modifier = Modifier.weight(1f)) {
                    Text("记忆管理", fontWeight = FontWeight.Bold)
                    Text("查看和删除长期偏好", color = NectarPalette.Muted)
                }
            }

            when {
                !uiState.isLoggedIn -> {
                    Text("游客聊天不会写入长期记忆，登录后可以按账号管理偏好。", color = NectarPalette.Muted)
                    OutlinedButton(onClick = onLogin) {
                        Text("去登录")
                    }
                }
                uiState.isPreferenceLoading -> Text("正在读取偏好...", color = NectarPalette.Muted)
                uiState.preferences.isEmpty() -> Text("还没有长期偏好。你可以在聊天中说“记住我不喜欢酒精”。", color = NectarPalette.Muted)
                else -> {
                    uiState.preferences.forEach { preference ->
                        PreferenceRow(preference = preference, onDelete = { onDeletePreference(preference.key) })
                    }
                }
            }
            if (!uiState.preferenceMessage.isNullOrBlank()) {
                Text(uiState.preferenceMessage, color = NectarPalette.Muted)
            }
        }
    }
}

@Composable
private fun PreferenceRow(
    preference: UserPreference,
    onDelete: () -> Unit,
) {
    Row(
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Column(modifier = Modifier.weight(1f)) {
            Text(preference.label, fontWeight = FontWeight.SemiBold)
            NectarStatusPill(
                text = "可信度 ${"%.0f".format(preference.confidence * 100)}%",
                tone = NectarStatusTone.Neutral,
                modifier = Modifier.padding(top = 4.dp),
            )
        }
        IconButton(onClick = onDelete) {
            Icon(Icons.Filled.Delete, contentDescription = "删除偏好", tint = NectarPalette.Muted)
        }
    }
}

@Composable
private fun AccountHeader(
    uiState: AccountUiState,
    onLogin: () -> Unit,
) {
    AccountCard {
        Row(
            verticalAlignment = Alignment.CenterVertically,
            horizontalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            Box(
                modifier = Modifier
                    .size(64.dp)
                    .clip(androidx.compose.foundation.shape.RoundedCornerShape(24.dp))
                    .background(NectarPalette.GreenSoft),
                contentAlignment = Alignment.Center,
            ) {
                Icon(
                    if (uiState.isLoggedIn) Icons.Filled.Person else Icons.Filled.AutoAwesome,
                    contentDescription = null,
                    tint = NectarPalette.Green,
                    modifier = Modifier.size(34.dp),
                )
            }
            Column(modifier = Modifier.weight(1f)) {
                Text(
                    text = if (uiState.isLoggedIn) {
                        uiState.nickname?.takeIf { it.isNotBlank() } ?: "未提供"
                    } else {
                        "未登录"
                    },
                    fontWeight = FontWeight.Bold,
                )
            }
            if (!uiState.isLoggedIn) {
                IconButton(onClick = onLogin) {
                    Icon(Icons.AutoMirrored.Filled.Login, contentDescription = "登录", tint = NectarPalette.Green)
                }
            }
        }
    }
}

package com.qranger.ecommerceagent.feature.auth.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.lifecycle.viewmodel.compose.viewModel
import com.qranger.ecommerceagent.feature.auth.AuthAction
import com.qranger.ecommerceagent.feature.auth.AuthMode
import com.qranger.ecommerceagent.feature.auth.LoginViewModel
import com.qranger.ecommerceagent.feature.account.ui.AccountCard
import com.qranger.ecommerceagent.feature.account.ui.AccountTopBar
import com.qranger.ecommerceagent.core.designsystem.component.NectarPalette
import com.qranger.ecommerceagent.core.designsystem.component.NectarPrimaryButton

@Composable
fun LoginRoute(
    onBack: () -> Unit,
    onLoggedIn: () -> Unit,
    viewModel: LoginViewModel = viewModel(),
) {
    val uiState by viewModel.uiState.collectAsState()
    Scaffold(
        containerColor = NectarPalette.Background,
        topBar = {
            AccountTopBar(
                title = if (uiState.mode == AuthMode.Login) "登录" else "注册",
                onBack = onBack,
                modifier = Modifier.statusBarsPadding(),
            )
        },
    ) { padding ->
        LazyColumn(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding)
                .padding(20.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            item {
                Text(
                    text = if (uiState.mode == AuthMode.Login) "欢迎回来" else "创建账号",
                    style = MaterialTheme.typography.headlineSmall,
                    fontWeight = FontWeight.Bold,
                    color = NectarPalette.Ink,
                )
                Text(
                    text = if (uiState.mode == AuthMode.Login) "继续你的会寻会话" else "开启你的会寻导购体验",
                    color = NectarPalette.Muted,
                    style = MaterialTheme.typography.bodyMedium,
                )
            }
            item {
                AuthModeSwitch(
                    mode = uiState.mode,
                    onModeSelected = viewModel::onModeSelected,
                )
            }
            item {
                AccountCard {
                    OutlinedTextField(
                        value = uiState.account,
                        onValueChange = viewModel::onAccountChanged,
                        label = { Text("账号") },
                        shape = RoundedCornerShape(20.dp),
                        colors = authTextFieldColors(),
                        modifier = Modifier.fillMaxWidth(),
                    )
                    OutlinedTextField(
                        value = uiState.password,
                        onValueChange = viewModel::onPasswordChanged,
                        label = { Text("密码") },
                        visualTransformation = PasswordVisualTransformation(),
                        shape = RoundedCornerShape(20.dp),
                        colors = authTextFieldColors(),
                        modifier = Modifier.fillMaxWidth(),
                    )
                    if (uiState.mode == AuthMode.Register) {
                        OutlinedTextField(
                            value = uiState.confirmPassword,
                            onValueChange = viewModel::onConfirmPasswordChanged,
                            label = { Text("确认密码") },
                            visualTransformation = PasswordVisualTransformation(),
                            shape = RoundedCornerShape(20.dp),
                            colors = authTextFieldColors(),
                            modifier = Modifier.fillMaxWidth(),
                        )
                        OutlinedTextField(
                            value = uiState.nickname,
                            onValueChange = viewModel::onNicknameChanged,
                            label = { Text("昵称") },
                            shape = RoundedCornerShape(20.dp),
                            colors = authTextFieldColors(),
                            modifier = Modifier.fillMaxWidth(),
                        )
                    }
                    if (uiState.passwordTooLong) {
                        Text("密码最长 72 字节，中文会占用更多字节", color = MaterialTheme.colorScheme.error)
                    } else if (uiState.mode == AuthMode.Register && uiState.registerPasswordTooShort) {
                        Text("注册密码至少 6 位", color = NectarPalette.Muted)
                    } else if (uiState.mode == AuthMode.Register && uiState.confirmPasswordMismatch) {
                        Text("两次输入的密码不一致", color = MaterialTheme.colorScheme.error)
                    }
                    uiState.errorMessage?.let {
                        Text(it, color = MaterialTheme.colorScheme.error)
                    }
                    NectarPrimaryButton(
                        text = if (uiState.mode == AuthMode.Login) "登录" else "创建账号",
                        enabled = !uiState.isLoading && !uiState.passwordTooLong,
                        loading = uiState.activeAction == uiState.mode.toAuthAction(),
                        onClick = {
                            when (uiState.mode) {
                                AuthMode.Login -> viewModel.login(onLoggedIn)
                                AuthMode.Register -> viewModel.register(onLoggedIn)
                            }
                        },
                    )
                }
            }
        }
    }
}

@Composable
private fun AuthModeSwitch(
    mode: AuthMode,
    onModeSelected: (AuthMode) -> Unit,
) {
    Surface(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(8.dp),
        color = NectarPalette.Search,
    ) {
        Row(
            modifier = Modifier.padding(4.dp),
            horizontalArrangement = Arrangement.spacedBy(4.dp),
        ) {
            AuthModeOption(
                text = "登录",
                selected = mode == AuthMode.Login,
                modifier = Modifier.weight(1f),
                onClick = { onModeSelected(AuthMode.Login) },
            )
            AuthModeOption(
                text = "注册",
                selected = mode == AuthMode.Register,
                modifier = Modifier.weight(1f),
                onClick = { onModeSelected(AuthMode.Register) },
            )
        }
    }
}

@Composable
private fun AuthModeOption(
    text: String,
    selected: Boolean,
    modifier: Modifier = Modifier,
    onClick: () -> Unit,
) {
    Surface(
        onClick = onClick,
        modifier = modifier,
        shape = RoundedCornerShape(8.dp),
        color = if (selected) Color.White else Color.Transparent,
        shadowElevation = if (selected) 1.dp else 0.dp,
    ) {
        Text(
            text = text,
            modifier = Modifier
                .fillMaxWidth()
                .padding(vertical = 11.dp),
            color = if (selected) NectarPalette.Green else NectarPalette.Muted,
            style = MaterialTheme.typography.titleSmall,
            fontWeight = FontWeight.Bold,
            textAlign = TextAlign.Center,
        )
    }
}

private fun AuthMode.toAuthAction(): AuthAction =
    when (this) {
        AuthMode.Login -> AuthAction.Login
        AuthMode.Register -> AuthAction.Register
    }

@Composable
private fun authTextFieldColors() = OutlinedTextFieldDefaults.colors(
    focusedBorderColor = NectarPalette.Green,
    unfocusedBorderColor = NectarPalette.Divider,
    focusedContainerColor = NectarPalette.Surface,
    unfocusedContainerColor = NectarPalette.Surface,
    cursorColor = NectarPalette.Green,
)

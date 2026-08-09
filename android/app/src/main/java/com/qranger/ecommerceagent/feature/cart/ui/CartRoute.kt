package com.qranger.ecommerceagent.feature.cart.ui

import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.layout.width
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material.icons.filled.Image
import androidx.compose.material.icons.filled.Remove
import androidx.compose.material.icons.filled.SmartToy
import androidx.compose.material.icons.filled.ShoppingCart
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.RadioButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.lifecycle.viewmodel.compose.viewModel
import coil.compose.SubcomposeAsyncImage
import com.qranger.ecommerceagent.R
import com.qranger.ecommerceagent.core.network.productImageProxyUrl
import com.qranger.ecommerceagent.domain.model.CartItem
import com.qranger.ecommerceagent.domain.model.OrderDetail
import com.qranger.ecommerceagent.domain.model.UserAddress
import com.qranger.ecommerceagent.feature.cart.CheckoutViewModel
import com.qranger.ecommerceagent.feature.cart.CartViewModel
import com.qranger.ecommerceagent.feature.account.ui.AccountCard
import com.qranger.ecommerceagent.feature.account.ui.AccountTopBar
import com.qranger.ecommerceagent.feature.account.ui.InfoRow
import com.qranger.ecommerceagent.core.designsystem.component.NectarPalette
import com.qranger.ecommerceagent.core.designsystem.component.NectarPrimaryButton
import com.qranger.ecommerceagent.core.designsystem.component.NectarSkeletonBlock
import com.qranger.ecommerceagent.core.designsystem.component.NectarStatusPill
import com.qranger.ecommerceagent.core.designsystem.component.NectarStatusTone
import java.util.Locale

@Composable
fun CartRoute(
    onBack: (() -> Unit)? = null,
    onGoToAgent: () -> Unit,
    onLogin: () -> Unit,
    onCheckout: () -> Unit,
    onOpenProduct: (String) -> Unit,
    viewModel: CartViewModel = viewModel(),
) {
    val uiState by viewModel.uiState.collectAsState()

    LaunchedEffect(Unit) {
        viewModel.refresh()
    }

    Scaffold(
        containerColor = NectarPalette.Background,
        topBar = { AccountTopBar(title = "购物车", onBack = onBack) },
    ) { padding ->
        Box(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding)
                .padding(16.dp),
        ) {
            when {
                uiState.isLoading -> CartSkeletonContent()
                !uiState.isLoggedIn -> CartLoginPrompt(
                    onLogin = onLogin,
                    modifier = Modifier.align(Alignment.Center),
                )
                uiState.errorMessage != null -> CartErrorState(
                    message = uiState.errorMessage.orEmpty(),
                    onRetry = viewModel::refresh,
                    modifier = Modifier.align(Alignment.Center),
                )
                uiState.items.isEmpty() -> EmptyCartContent(
                    onGoToAgent = onGoToAgent,
                    modifier = Modifier.align(Alignment.Center),
                )
                else -> Column(
                    modifier = Modifier.fillMaxSize(),
                    verticalArrangement = Arrangement.spacedBy(12.dp),
                ) {
                    AccountCard {
                        Text("购物车汇总", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.SemiBold)
                        Text("共 ${uiState.totalQuantity} 件商品", color = NectarPalette.Muted)
                        Text(
                            String.format(Locale.CHINA, "合计 ¥%.2f", uiState.totalAmount),
                            color = NectarPalette.Green,
                            style = MaterialTheme.typography.titleLarge,
                            fontWeight = FontWeight.Bold,
                        )
                    }
                    LazyColumn(
                        modifier = Modifier.weight(1f),
                        verticalArrangement = Arrangement.spacedBy(10.dp),
                    ) {
                        items(uiState.items, key = { it.id }) { item ->
                            CartRow(
                                item = item,
                                isDeleting = uiState.deletingId == item.id,
                                isUpdating = uiState.updatingId == item.id,
                                onOpenProduct = { onOpenProduct(item.productId) },
                                onQuantityChanged = { viewModel.changeQuantity(item.id, it) },
                                onDelete = { viewModel.deleteItem(item.id) },
                            )
                        }
                    }
                    NectarPrimaryButton(
                        text = "去结算",
                        onClick = onCheckout,
                    )
                }
            }
        }
    }
}

@Composable
fun CheckoutRoute(
    onBack: () -> Unit,
    onLogin: () -> Unit,
    onManageAddress: () -> Unit,
    onSuccess: (OrderDetail) -> Unit,
    viewModel: CheckoutViewModel = viewModel(),
) {
    val uiState by viewModel.uiState.collectAsState()

    LaunchedEffect(Unit) {
        viewModel.refresh()
    }

    Scaffold(
        containerColor = NectarPalette.Background,
        topBar = {
            AccountTopBar(
                title = "确认订单",
                onBack = onBack,
                modifier = Modifier.statusBarsPadding(),
            )
        },
    ) { padding ->
        Box(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding)
                .padding(20.dp),
        ) {
            when {
                uiState.isLoading -> CircularProgressIndicator(
                    modifier = Modifier.align(Alignment.Center),
                    color = NectarPalette.Green,
                )
                !uiState.isLoggedIn -> CartLoginPrompt(onLogin = onLogin, modifier = Modifier.align(Alignment.Center))
                uiState.cart.items.isEmpty() -> EmptyCartContent(onGoToAgent = onBack, modifier = Modifier.align(Alignment.Center))
                else -> LazyColumn(
                    modifier = Modifier.fillMaxSize(),
                    verticalArrangement = Arrangement.spacedBy(14.dp),
                ) {
                    item {
                        AccountCard {
                            Text("订单商品", style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
                            CheckoutProductPreview(items = uiState.cart.items)
                            InfoRow(label = "商品数量", value = "${uiState.cart.totalQuantity} 件")
                            InfoRow(label = "订单金额", value = String.format(Locale.CHINA, "¥%.2f", uiState.cart.totalAmount))
                            Text("订单将以待支付状态创建。", color = NectarPalette.Muted)
                        }
                    }
                    item {
                        AccountCard {
                            Text("收货地址", fontWeight = FontWeight.Bold)
                            if (uiState.addresses.isEmpty()) {
                                Text("还没有收货地址，请先新增地址。", color = NectarPalette.Muted)
                                OutlinedButton(onClick = onManageAddress, modifier = Modifier.fillMaxWidth()) {
                                    Text("去新增地址")
                                }
                            } else {
                                uiState.addresses.forEach { address ->
                                    CheckoutAddressRow(
                                        address = address,
                                        selected = address.id == uiState.selectedAddressId,
                                        onSelected = { viewModel.selectAddress(address.id) },
                                    )
                                }
                            }
                        }
                    }
                    uiState.errorMessage?.let { message ->
                        item { AccountCard { Text(message, color = MaterialTheme.colorScheme.error) } }
                    }
                    item {
                        NectarPrimaryButton(
                            text = "提交订单",
                            loading = uiState.isSubmitting,
                            enabled = uiState.canSubmit,
                            onClick = { viewModel.submit(onSuccess) },
                        )
                    }
                }
            }
        }
    }
}

@Composable
fun OrderSuccessRoute(
    order: OrderDetail,
    onOpenOrders: () -> Unit,
    onBackHome: () -> Unit,
) {
    Scaffold(
        containerColor = NectarPalette.Background,
        topBar = {
            AccountTopBar(
                title = "下单成功",
                onBack = null,
                modifier = Modifier.statusBarsPadding(),
            )
        },
    ) { padding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding)
                .padding(24.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.Center,
        ) {
            Icon(
                imageVector = Icons.Filled.CheckCircle,
                contentDescription = null,
                tint = NectarPalette.Green,
                modifier = Modifier.size(76.dp),
            )
            Spacer(modifier = Modifier.height(18.dp))
            Text("下单成功", style = MaterialTheme.typography.headlineSmall, fontWeight = FontWeight.Bold)
            Text("订单已创建，状态为待支付。", color = NectarPalette.Muted)
            Spacer(modifier = Modifier.height(16.dp))
            OrderSuccessPreview(order = order)
            Spacer(modifier = Modifier.height(24.dp))
            NectarPrimaryButton(text = "查看我的订单", onClick = onOpenOrders)
            Spacer(modifier = Modifier.height(10.dp))
            OutlinedButton(onClick = onBackHome, modifier = Modifier.fillMaxWidth()) {
                Text("回到我的")
            }
        }
    }
}

@Composable
private fun CheckoutProductPreview(items: List<CartItem>) {
    Row(
        modifier = Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.spacedBy(10.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        items.take(3).forEach { item ->
            CartItemImage(imageUrl = item.imageUrl, name = item.name)
        }
        val moreCount = items.size - 3
        if (moreCount > 0) {
            Box(
                modifier = Modifier
                    .size(76.dp)
                    .clip(RoundedCornerShape(8.dp))
                    .background(NectarPalette.Search),
                contentAlignment = Alignment.Center,
            ) {
                Text("+$moreCount", color = NectarPalette.Muted, fontWeight = FontWeight.Bold)
            }
        }
    }
}

@Composable
private fun OrderSuccessPreview(order: OrderDetail) {
    Column(horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Row(horizontalArrangement = Arrangement.spacedBy(10.dp), verticalAlignment = Alignment.CenterVertically) {
            val visibleItems = order.items.take(3)
            if (visibleItems.isEmpty()) {
                CartItemImage(imageUrl = null, name = "订单商品")
            } else {
                visibleItems.forEach { item ->
                    CartItemImage(imageUrl = productImageProxyUrl(item.productId) ?: item.imageUrl, name = item.productName)
                }
            }
            val moreCount = order.items.size - visibleItems.size
            if (moreCount > 0) {
                Box(
                    modifier = Modifier
                        .size(76.dp)
                        .clip(RoundedCornerShape(8.dp))
                        .background(NectarPalette.Search),
                    contentAlignment = Alignment.Center,
                ) {
                    Text("+$moreCount", color = NectarPalette.Muted, fontWeight = FontWeight.Bold)
                }
            }
        }
        Text(String.format(Locale.CHINA, "¥%.2f", order.totalAmount), color = NectarPalette.Green, fontWeight = FontWeight.Bold)
        Text("共 ${order.totalQuantity} 件商品", color = NectarPalette.Muted)
    }
}

@Composable
private fun CartLoginPrompt(
    onLogin: () -> Unit,
    modifier: Modifier = Modifier,
) {
    Column(
        modifier = modifier
            .fillMaxWidth()
            .padding(16.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Box(
            modifier = Modifier
                .size(72.dp)
                .clip(RoundedCornerShape(24.dp))
                .background(NectarPalette.GreenSoft),
            contentAlignment = Alignment.Center,
        ) {
            Icon(Icons.Filled.ShoppingCart, contentDescription = null, tint = NectarPalette.Green, modifier = Modifier.size(34.dp))
        }
        Text("请先登录后查看购物车", color = NectarPalette.Ink, fontWeight = FontWeight.Bold)
        Text("登录后可以管理已加入的商品。", color = NectarPalette.Muted)
        NectarPrimaryButton(text = "去登录", onClick = onLogin)
    }
}

@Composable
private fun CartSkeletonContent() {
    Column(
        modifier = Modifier.fillMaxSize(),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        AccountCard {
            NectarSkeletonBlock(modifier = Modifier.fillMaxWidth(0.44f).height(18.dp))
            NectarSkeletonBlock(modifier = Modifier.fillMaxWidth(0.7f).height(14.dp))
            NectarSkeletonBlock(modifier = Modifier.fillMaxWidth(0.36f).height(24.dp))
        }
        repeat(4) {
            AccountCard {
                Row(
                    horizontalArrangement = Arrangement.spacedBy(12.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    NectarSkeletonBlock(modifier = Modifier.size(76.dp))
                    Column(
                        modifier = Modifier.weight(1f),
                        verticalArrangement = Arrangement.spacedBy(10.dp),
                    ) {
                        NectarSkeletonBlock(modifier = Modifier.fillMaxWidth().height(18.dp))
                        NectarSkeletonBlock(modifier = Modifier.fillMaxWidth(0.5f).height(16.dp))
                        NectarSkeletonBlock(modifier = Modifier.width(108.dp).height(30.dp))
                    }
                }
            }
        }
    }
}

@Composable
private fun CartErrorState(
    message: String,
    onRetry: () -> Unit,
    modifier: Modifier = Modifier,
) {
    Column(
        modifier = modifier.fillMaxWidth(),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Text(message, color = MaterialTheme.colorScheme.error)
        Button(onClick = onRetry) { Text("重试") }
    }
}

@Composable
private fun EmptyCartContent(
    onGoToAgent: () -> Unit,
    modifier: Modifier = Modifier,
) {
    Column(
        modifier = modifier
            .fillMaxWidth()
            .padding(horizontal = 16.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(16.dp),
    ) {
        Image(
            painter = painterResource(id = R.drawable.empty_cart),
            contentDescription = "空购物车",
            modifier = Modifier.size(230.dp),
            contentScale = ContentScale.Fit,
        )
        Text("购物车还是空的", color = NectarPalette.Ink, fontWeight = FontWeight.Bold)
        Icon(Icons.Filled.SmartToy, contentDescription = null, tint = NectarPalette.Green, modifier = Modifier.size(36.dp))
        Text("告诉会寻你想买什么，它会帮你挑选。", color = NectarPalette.Muted)
        NectarPrimaryButton(text = "去找会寻", onClick = onGoToAgent)
    }
}

@Composable
private fun CartRow(
    item: CartItem,
    isDeleting: Boolean,
    isUpdating: Boolean,
    onOpenProduct: () -> Unit,
    onQuantityChanged: (Int) -> Unit,
    onDelete: () -> Unit,
) {
    AccountCard {
        Row(
            horizontalArrangement = Arrangement.spacedBy(12.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            CartItemImage(imageUrl = item.imageUrl, name = item.name, modifier = Modifier.clickable(onClick = onOpenProduct))
            Column(modifier = Modifier.weight(1f).clickable(onClick = onOpenProduct)) {
                Text(
                    item.name,
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.SemiBold,
                    maxLines = 2,
                    overflow = TextOverflow.Ellipsis,
                )
                Spacer(modifier = Modifier.height(6.dp))
                Text(
                    String.format(Locale.CHINA, "¥%.2f", item.price),
                    color = NectarPalette.Green,
                    fontWeight = FontWeight.Bold,
                )
                if (isUpdating) {
                    NectarStatusPill(text = "正在同步数量", tone = NectarStatusTone.Info)
                }
                QuantityStepper(
                    quantity = item.quantity,
                    isUpdating = isUpdating,
                    enabled = !isDeleting && !isUpdating,
                    onDecrease = { onQuantityChanged(item.quantity - 1) },
                    onIncrease = { onQuantityChanged(item.quantity + 1) },
                )
            }
            IconButton(onClick = onDelete, enabled = !isDeleting, modifier = Modifier.size(34.dp)) {
                if (isDeleting) {
                    CircularProgressIndicator(modifier = Modifier.size(20.dp), strokeWidth = 2.dp)
                } else {
                    Icon(Icons.Filled.Delete, contentDescription = "删除", modifier = Modifier.size(20.dp))
                }
            }
        }
    }
}

@Composable
private fun QuantityStepper(
    quantity: Int,
    isUpdating: Boolean,
    enabled: Boolean,
    onDecrease: () -> Unit,
    onIncrease: () -> Unit,
) {
    Row(
        modifier = Modifier
            .clip(RoundedCornerShape(15.dp))
            .background(NectarPalette.Search)
            .padding(2.dp),
        horizontalArrangement = Arrangement.spacedBy(2.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        QuantityStepButton(
            icon = Icons.Filled.Remove,
            contentDescription = "减少数量",
            enabled = enabled && quantity > 1,
            onClick = onDecrease,
        )
        Box(
            modifier = Modifier.size(width = 30.dp, height = 26.dp),
            contentAlignment = Alignment.Center,
        ) {
            if (isUpdating) {
                CircularProgressIndicator(modifier = Modifier.size(14.dp), strokeWidth = 2.dp, color = NectarPalette.Green)
            } else {
                Text(
                    text = quantity.toString(),
                    color = NectarPalette.Ink,
                    style = MaterialTheme.typography.bodySmall,
                    fontWeight = FontWeight.Bold,
                )
            }
        }
        QuantityStepButton(
            icon = Icons.Filled.Add,
            contentDescription = "增加数量",
            enabled = enabled,
            onClick = onIncrease,
            highlight = true,
        )
    }
}

@Composable
private fun QuantityStepButton(
    icon: androidx.compose.ui.graphics.vector.ImageVector,
    contentDescription: String,
    enabled: Boolean,
    onClick: () -> Unit,
    highlight: Boolean = false,
) {
    Box(
        modifier = Modifier
            .size(26.dp)
            .clip(RoundedCornerShape(13.dp))
            .background(if (highlight) NectarPalette.GreenSoft else NectarPalette.Surface)
            .clickable(enabled = enabled, onClick = onClick),
        contentAlignment = Alignment.Center,
    ) {
        Icon(
            imageVector = icon,
            contentDescription = contentDescription,
            tint = if (enabled && highlight) NectarPalette.Green else NectarPalette.Muted,
            modifier = Modifier.size(14.dp),
        )
    }
}

@Composable
private fun CartItemImage(
    imageUrl: String?,
    name: String,
    modifier: Modifier = Modifier,
) {
    Box(
        modifier = modifier
            .size(76.dp)
            .clip(RoundedCornerShape(8.dp))
            .background(NectarPalette.Search),
        contentAlignment = Alignment.Center,
    ) {
        if (imageUrl.isNullOrBlank()) {
            Icon(Icons.Filled.Image, contentDescription = null, tint = NectarPalette.Muted)
        } else {
            SubcomposeAsyncImage(
                model = imageUrl,
                contentDescription = name,
                modifier = Modifier
                    .fillMaxSize()
                    .padding(6.dp),
                contentScale = ContentScale.Fit,
                loading = {
                    CircularProgressIndicator(modifier = Modifier.size(18.dp), strokeWidth = 2.dp, color = NectarPalette.Green)
                },
                error = {
                    Icon(Icons.Filled.Image, contentDescription = null, tint = NectarPalette.Muted)
                },
            )
        }
    }
}

@Composable
private fun CheckoutAddressRow(
    address: UserAddress,
    selected: Boolean,
    onSelected: () -> Unit,
) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .clickable(onClick = onSelected)
            .padding(vertical = 8.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        RadioButton(selected = selected, onClick = onSelected)
        Column(modifier = Modifier.weight(1f)) {
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                Text(address.receiverName, fontWeight = FontWeight.Bold)
                if (address.isDefault) {
                    Text("默认", color = NectarPalette.Green, style = MaterialTheme.typography.bodySmall)
                }
            }
            Text(address.phone, color = NectarPalette.Muted)
            Text(address.fullAddress, color = NectarPalette.Muted, maxLines = 2, overflow = TextOverflow.Ellipsis)
        }
    }
}

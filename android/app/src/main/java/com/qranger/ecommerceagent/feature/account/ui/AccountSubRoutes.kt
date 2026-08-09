package com.qranger.ecommerceagent.feature.account.ui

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
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Image
import androidx.compose.material.icons.filled.LocationOn
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Checkbox
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.lifecycle.viewmodel.compose.viewModel
import coil.compose.SubcomposeAsyncImage
import com.qranger.ecommerceagent.core.network.productImageProxyUrl
import com.qranger.ecommerceagent.domain.model.AddressRegion
import com.qranger.ecommerceagent.domain.model.OrderDetail
import com.qranger.ecommerceagent.domain.model.OrderItem
import com.qranger.ecommerceagent.domain.model.UserAddress
import com.qranger.ecommerceagent.feature.account.AccountViewModel
import com.qranger.ecommerceagent.feature.account.AddressFormState
import com.qranger.ecommerceagent.feature.account.AddressRegionPickerState
import com.qranger.ecommerceagent.feature.account.AddressRegionPickerStep
import com.qranger.ecommerceagent.feature.account.AddressViewModel
import com.qranger.ecommerceagent.feature.account.OrdersViewModel
import com.qranger.ecommerceagent.core.designsystem.component.NectarEmptyState
import com.qranger.ecommerceagent.core.designsystem.component.NectarPalette
import com.qranger.ecommerceagent.core.designsystem.component.NectarPrimaryButton
import com.qranger.ecommerceagent.core.designsystem.component.NectarSkeletonBlock
import com.qranger.ecommerceagent.core.designsystem.component.NectarStatusPill
import com.qranger.ecommerceagent.core.designsystem.component.NectarStatusTone
import java.util.Locale

@Composable
fun OrdersRoute(
    onBack: () -> Unit,
    onOpenOrder: (String) -> Unit,
    viewModel: OrdersViewModel = viewModel(),
) {
    val uiState by viewModel.uiState.collectAsState()

    LaunchedEffect(Unit) {
        viewModel.refresh()
    }

    Scaffold(
        containerColor = NectarPalette.Background,
        topBar = { AccountTopBar(title = "我的订单", onBack = onBack, modifier = Modifier.statusBarsPadding()) },
    ) { padding ->
        LazyColumn(
            modifier = Modifier.fillMaxSize().padding(padding).padding(20.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            when {
                uiState.isLoading -> item { OrderListSkeleton() }
                uiState.errorMessage != null -> item {
                    AccountCard { Text(uiState.errorMessage.orEmpty(), color = MaterialTheme.colorScheme.error) }
                }
                uiState.orders.isEmpty() -> item {
                    NectarEmptyState(title = "暂无订单", message = "从购物车结算后会在这里看到订单。")
                }
                else -> items(uiState.orders, key = { it.id }) { order ->
                    OrderListCard(order = order, onClick = { onOpenOrder(order.id) })
                }
            }
        }
    }
}

@Composable
fun OrderDetailRoute(
    orderId: String,
    onBack: () -> Unit,
    viewModel: OrdersViewModel = viewModel(),
) {
    val uiState by viewModel.uiState.collectAsState()

    LaunchedEffect(orderId) {
        viewModel.loadDetail(orderId)
    }

    Scaffold(
        containerColor = NectarPalette.Background,
        topBar = { AccountTopBar(title = "订单详情", onBack = onBack, modifier = Modifier.statusBarsPadding()) },
    ) { padding ->
        LazyColumn(
            modifier = Modifier.fillMaxSize().padding(padding).padding(20.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            when {
                uiState.isDetailLoading -> item {
                    OrderDetailSkeleton()
                }
                uiState.errorMessage != null -> item {
                    AccountCard { Text(uiState.errorMessage.orEmpty(), color = MaterialTheme.colorScheme.error) }
                }
                uiState.selectedOrder == null -> item {
                    NectarEmptyState(title = "订单不存在", message = "未能读取到该订单。")
                }
                else -> {
                    val order = uiState.selectedOrder!!
                    item { OrderDetailSummary(order = order) }
                    item { Text("商品明细", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold) }
                    items(order.items, key = { it.id }) { item ->
                        OrderItemCard(item = item)
                    }
                    item { OrderAddressCard(order = order) }
                }
            }
        }
    }
}

@Composable
fun MyDetailsRoute(
    onBack: () -> Unit,
    onLogin: () -> Unit,
    viewModel: AccountViewModel = viewModel(),
) {
    val uiState by viewModel.uiState.collectAsState()
    var nickname by remember { mutableStateOf("") }

    LaunchedEffect(Unit) {
        viewModel.refresh()
    }
    LaunchedEffect(uiState.nickname, uiState.isLoggedIn) {
        nickname = uiState.nickname.orEmpty()
    }

    Scaffold(
        containerColor = NectarPalette.Background,
        topBar = { AccountTopBar(title = "我的资料", onBack = onBack, modifier = Modifier.statusBarsPadding()) },
    ) { padding ->
        LazyColumn(
            modifier = Modifier.fillMaxSize().padding(padding).padding(20.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            if (!uiState.isLoggedIn) {
                item {
                    AccountCard {
                        Text("未登录", style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
                        Text("登录后可以维护昵称、查看订单和管理收货地址。", color = NectarPalette.Muted)
                        NectarPrimaryButton(text = "去登录", onClick = onLogin)
                    }
                }
            } else {
                item {
                    AccountCard {
                        Text("昵称", style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
                        OutlinedTextField(
                            value = nickname,
                            onValueChange = { nickname = it },
                            label = { Text("昵称") },
                            shape = RoundedCornerShape(20.dp),
                            colors = accountTextFieldColors(),
                            modifier = Modifier.fillMaxWidth(),
                        )
                        uiState.profileMessage?.let {
                            Text(
                                text = it,
                                color = if (it.contains("失败")) MaterialTheme.colorScheme.error else NectarPalette.Green,
                            )
                        }
                        NectarPrimaryButton(
                            text = "保存资料",
                            loading = uiState.isProfileSaving,
                            enabled = !uiState.isProfileSaving,
                            onClick = { viewModel.updateNickname(nickname) },
                        )
                    }
                }
            }
        }
    }
}

@Composable
fun AddressRoute(
    onBack: () -> Unit,
    viewModel: AddressViewModel = viewModel(),
) {
    val uiState by viewModel.uiState.collectAsState()

    LaunchedEffect(Unit) {
        viewModel.refresh()
    }

    if (uiState.isRegionPickerVisible) {
        AddressRegionPickerSheet(
            picker = uiState.regionPicker,
            onSelect = viewModel::selectRegion,
            onDismiss = viewModel::dismissRegionPicker,
        )
    }

    Scaffold(
        containerColor = NectarPalette.Background,
        topBar = { AccountTopBar(title = "收货地址", onBack = onBack, modifier = Modifier.statusBarsPadding()) },
    ) { padding ->
        LazyColumn(
            modifier = Modifier.fillMaxSize().padding(padding).padding(20.dp),
            verticalArrangement = Arrangement.spacedBy(14.dp),
        ) {
            uiState.errorMessage?.let { message ->
                item { AccountCard { Text(message, color = MaterialTheme.colorScheme.error) } }
            }
            uiState.feedbackMessage?.let { message ->
                item { AccountCard { Text(message, color = NectarPalette.Green) } }
            }
            when {
                uiState.isLoading -> item {
                    AccountCard { Text("正在加载收货地址...", color = NectarPalette.Muted) }
                }
                uiState.form != null -> uiState.form?.let { form ->
                    item {
                        AddressFormCard(
                            form = form,
                            isSaving = uiState.isSaving,
                            onChange = viewModel::updateForm,
                            onOpenRegionPicker = viewModel::openRegionPicker,
                            onSave = viewModel::save,
                            onCancel = viewModel::cancelEdit,
                        )
                    }
                }
                else -> {
                    item {
                        NectarPrimaryButton(text = "新增地址", onClick = viewModel::startCreate)
                    }
                    if (uiState.addresses.isEmpty()) {
                        item {
                            NectarEmptyState(title = "暂无收货地址", message = "结算前需要先新增一个收货地址。")
                        }
                    } else {
                        items(uiState.addresses, key = { it.id }) { address ->
                            AddressListCard(
                                address = address,
                                deletingId = uiState.deletingId,
                                isSaving = uiState.isSaving,
                                onEdit = { viewModel.startEdit(address) },
                                onSetDefault = { viewModel.setDefault(address) },
                                onDelete = { viewModel.delete(address.id) },
                            )
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun OrderListCard(order: OrderDetail, onClick: () -> Unit) {
    AccountCard {
        Column(
            modifier = Modifier.clickable(onClick = onClick),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.SpaceBetween,
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(3.dp)) {
                    Text("订单商品", color = NectarPalette.Ink, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
                    Text(displayTime(order.createdAt), color = NectarPalette.Muted, style = MaterialTheme.typography.bodySmall)
                }
                NectarStatusPill(text = orderStatusLabel(order.status), tone = orderStatusTone(order.status))
            }
            Row(horizontalArrangement = Arrangement.spacedBy(12.dp), verticalAlignment = Alignment.CenterVertically) {
                OrderPreviewImages(items = order.items)
                Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                    Text(order.itemSummary, color = NectarPalette.Ink, maxLines = 2, overflow = TextOverflow.Ellipsis, fontWeight = FontWeight.SemiBold)
                    Text("共 ${order.totalQuantity} 件商品", color = NectarPalette.Muted, style = MaterialTheme.typography.bodySmall)
                    Text(
                        money(order.totalAmount),
                        color = NectarPalette.GreenDark,
                        style = MaterialTheme.typography.titleMedium,
                        fontWeight = FontWeight.Bold,
                    )
                }
            }
        }
    }
}

@Composable
private fun OrderDetailSummary(order: OrderDetail) {
    AccountCard {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.SpaceBetween,
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Text("订单概览", style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold)
            NectarStatusPill(text = orderStatusLabel(order.status), tone = orderStatusTone(order.status))
        }
        Text(
            money(order.totalAmount),
            color = NectarPalette.GreenDark,
            style = MaterialTheme.typography.headlineSmall,
            fontWeight = FontWeight.Bold,
        )
        Text("共 ${order.totalQuantity} 件商品 · ${displayTime(order.createdAt)}", color = NectarPalette.Muted)
    }
}

@Composable
private fun OrderAddressCard(order: OrderDetail) {
    AccountCard {
        Text("收货信息", fontWeight = FontWeight.Bold)
        InfoRow(label = "收货人", value = order.address.receiverName ?: "未提供")
        InfoRow(label = "手机号", value = order.address.phone ?: "未提供")
        Text(order.address.fullAddress.ifBlank { "未提供" }, color = NectarPalette.Muted)
    }
}

@Composable
private fun OrderItemCard(item: OrderItem) {
    AccountCard {
        Row(horizontalArrangement = Arrangement.spacedBy(12.dp), verticalAlignment = Alignment.CenterVertically) {
            OrderItemImage(imageUrl = item.displayImageUrl(), name = item.productName, size = 82.dp)
            Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(7.dp)) {
                Text(item.productName, fontWeight = FontWeight.Bold, maxLines = 2, overflow = TextOverflow.Ellipsis)
                Text("${money(item.unitPrice)} × ${item.quantity}", color = NectarPalette.Muted, style = MaterialTheme.typography.bodySmall)
                Text(
                    money(item.lineAmount),
                    color = NectarPalette.Ink,
                    fontWeight = FontWeight.Bold,
                    style = MaterialTheme.typography.titleSmall,
                )
            }
        }
    }
}

@Composable
private fun OrderPreviewImages(items: List<OrderItem>) {
    Row(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalAlignment = Alignment.CenterVertically) {
        val visibleItems = items.take(2)
        if (visibleItems.isEmpty()) {
            OrderItemImage(imageUrl = null, name = "订单商品", size = 58.dp)
        } else {
            visibleItems.forEach { item ->
                OrderItemImage(imageUrl = item.displayImageUrl(), name = item.productName, size = 58.dp)
            }
        }
        val moreCount = items.size - visibleItems.size
        if (moreCount > 0) {
            Box(
                modifier = Modifier
                    .size(58.dp)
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
private fun OrderItemImage(
    imageUrl: String?,
    name: String,
    size: androidx.compose.ui.unit.Dp,
) {
    Box(
        modifier = Modifier
            .size(size)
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
                loading = { NectarSkeletonBlock(modifier = Modifier.fillMaxSize()) },
                error = { Icon(Icons.Filled.Image, contentDescription = null, tint = NectarPalette.Muted) },
            )
        }
    }
}

private fun OrderItem.displayImageUrl(): String? =
    productImageProxyUrl(productId) ?: imageUrl?.takeIf { it.isNotBlank() }

@Composable
private fun OrderListSkeleton() {
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        repeat(3) {
            AccountCard {
                Row(
                    modifier = Modifier.fillMaxWidth(),
                    horizontalArrangement = Arrangement.SpaceBetween,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Column(verticalArrangement = Arrangement.spacedBy(8.dp), modifier = Modifier.weight(1f)) {
                        NectarSkeletonBlock(modifier = Modifier.fillMaxWidth(0.35f).height(18.dp))
                        NectarSkeletonBlock(modifier = Modifier.fillMaxWidth(0.5f).height(13.dp))
                    }
                    NectarSkeletonBlock(modifier = Modifier.width(58.dp).height(26.dp), shape = RoundedCornerShape(13.dp))
                }
                Row(horizontalArrangement = Arrangement.spacedBy(12.dp), verticalAlignment = Alignment.CenterVertically) {
                    NectarSkeletonBlock(modifier = Modifier.size(58.dp))
                    NectarSkeletonBlock(modifier = Modifier.size(58.dp))
                    Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        NectarSkeletonBlock(modifier = Modifier.fillMaxWidth().height(16.dp))
                        NectarSkeletonBlock(modifier = Modifier.fillMaxWidth(0.45f).height(14.dp))
                        NectarSkeletonBlock(modifier = Modifier.fillMaxWidth(0.38f).height(18.dp))
                    }
                }
            }
        }
    }
}

@Composable
private fun OrderDetailSkeleton() {
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        AccountCard {
            NectarSkeletonBlock(modifier = Modifier.fillMaxWidth(0.36f).height(18.dp))
            NectarSkeletonBlock(modifier = Modifier.fillMaxWidth(0.42f).height(28.dp))
            NectarSkeletonBlock(modifier = Modifier.fillMaxWidth(0.72f).height(14.dp))
        }
        repeat(2) {
            AccountCard {
                Row(horizontalArrangement = Arrangement.spacedBy(12.dp), verticalAlignment = Alignment.CenterVertically) {
                    NectarSkeletonBlock(modifier = Modifier.size(82.dp))
                    Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                        NectarSkeletonBlock(modifier = Modifier.fillMaxWidth().height(16.dp))
                        NectarSkeletonBlock(modifier = Modifier.fillMaxWidth(0.48f).height(14.dp))
                        NectarSkeletonBlock(modifier = Modifier.fillMaxWidth(0.34f).height(18.dp))
                    }
                }
            }
        }
    }
}

@Composable
private fun AddressListCard(
    address: UserAddress,
    deletingId: String?,
    isSaving: Boolean,
    onEdit: () -> Unit,
    onSetDefault: () -> Unit,
    onDelete: () -> Unit,
) {
    AccountCard {
        Row(modifier = Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
            Text(address.receiverName, color = NectarPalette.Ink, fontWeight = FontWeight.Bold)
            if (address.isDefault) {
                Text("默认", color = NectarPalette.Green, fontWeight = FontWeight.SemiBold)
            }
        }
        Text(address.phone, color = NectarPalette.Muted)
        Text(address.fullAddress, color = NectarPalette.Muted)
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
            TextButton(onClick = onEdit) {
                Text("编辑")
            }
            TextButton(onClick = onSetDefault, enabled = !address.isDefault && !isSaving) {
                Text("设默认")
            }
            TextButton(onClick = onDelete, enabled = deletingId != address.id) {
                Text(if (deletingId == address.id) "删除中" else "删除")
            }
        }
    }
}

@Composable
private fun AddressFormCard(
    form: AddressFormState,
    isSaving: Boolean,
    onChange: ((AddressFormState) -> AddressFormState) -> Unit,
    onOpenRegionPicker: () -> Unit,
    onSave: () -> Unit,
    onCancel: () -> Unit,
) {
    AccountCard {
        Text(if (form.isEditing) "编辑地址" else "新增地址", style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
        OutlinedTextField(
            value = form.receiverName,
            onValueChange = { value -> onChange { it.copy(receiverName = value) } },
            label = { Text("收货人") },
            colors = accountTextFieldColors(),
            modifier = Modifier.fillMaxWidth(),
        )
        OutlinedTextField(
            value = form.phone,
            onValueChange = { value -> onChange { it.copy(phone = value.filter { char -> char.isDigit() }.take(11)) } },
            label = { Text("手机号") },
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Number),
            isError = form.phone.isNotBlank() && !form.isPhoneValid,
            supportingText = {
                if (form.phone.isNotBlank() && !form.isPhoneValid) {
                    Text("请输入 11 位大陆手机号")
                }
            },
            colors = accountTextFieldColors(),
            modifier = Modifier.fillMaxWidth(),
        )
        RegionSelectButton(
            label = form.regionLabel.ifBlank { "请选择省市区街道" },
            selected = form.streetCode.isNotBlank(),
            onClick = onOpenRegionPicker,
        )
        OutlinedTextField(
            value = form.detail,
            onValueChange = { value -> onChange { it.copy(detail = value) } },
            label = { Text("详细地址") },
            minLines = 2,
            colors = accountTextFieldColors(),
            modifier = Modifier.fillMaxWidth(),
        )
        Row(verticalAlignment = Alignment.CenterVertically) {
            Checkbox(checked = form.isDefault, onCheckedChange = { checked -> onChange { it.copy(isDefault = checked) } })
            Text("设为默认地址")
        }
        NectarPrimaryButton(
            text = "保存地址",
            loading = isSaving,
            enabled = !isSaving,
            onClick = onSave,
        )
        OutlinedButton(onClick = onCancel, modifier = Modifier.fillMaxWidth()) {
            Text("取消")
        }
    }
}

@Composable
private fun RegionSelectButton(
    label: String,
    selected: Boolean,
    onClick: () -> Unit,
) {
    OutlinedButton(onClick = onClick, modifier = Modifier.fillMaxWidth()) {
        Icon(Icons.Filled.LocationOn, contentDescription = null, modifier = Modifier.size(18.dp))
        Spacer(modifier = Modifier.width(8.dp))
        Text(
            text = label,
            color = if (selected) NectarPalette.Ink else NectarPalette.Muted,
            maxLines = 2,
            overflow = TextOverflow.Ellipsis,
            modifier = Modifier.weight(1f),
        )
    }
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun AddressRegionPickerSheet(
    picker: AddressRegionPickerState,
    onSelect: (AddressRegion) -> Unit,
    onDismiss: () -> Unit,
) {
    ModalBottomSheet(onDismissRequest = onDismiss) {
        Column(
            modifier = Modifier
                .fillMaxWidth()
                .padding(horizontal = 20.dp, vertical = 10.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Text("选择所在地区", style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
            RegionPickerCrumbs(picker)
            HorizontalDivider(color = NectarPalette.Divider)
            Text(picker.currentStep.title(), color = NectarPalette.Muted, fontWeight = FontWeight.SemiBold)
            when {
                picker.isLoading -> Row(
                    modifier = Modifier.fillMaxWidth().padding(vertical = 28.dp),
                    horizontalArrangement = Arrangement.Center,
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    CircularProgressIndicator(color = NectarPalette.Green, modifier = Modifier.size(24.dp), strokeWidth = 2.dp)
                    Spacer(modifier = Modifier.width(10.dp))
                    Text("正在加载...", color = NectarPalette.Muted)
                }
                picker.errorMessage != null -> Text(picker.errorMessage, color = MaterialTheme.colorScheme.error)
                picker.currentOptions.isEmpty() -> Text("暂无可选区域", color = NectarPalette.Muted, modifier = Modifier.padding(vertical = 28.dp))
                else -> LazyColumn(modifier = Modifier.fillMaxWidth().heightIn(max = 420.dp)) {
                    items(picker.currentOptions, key = { it.code }) { region ->
                        RegionOptionRow(
                            region = region,
                            selected = region.code == picker.selectedCodeForCurrentStep(),
                            onClick = { onSelect(region) },
                        )
                    }
                }
            }
        }
    }
}

@Composable
private fun RegionPickerCrumbs(picker: AddressRegionPickerState) {
    val labels = listOfNotNull(
        picker.selectedProvince?.name,
        picker.selectedCity?.name,
        picker.selectedDistrict?.name,
        picker.selectedStreet?.name,
    )
    Text(
        text = labels.joinToString(" / ").ifBlank { "请选择省份" },
        color = if (labels.isEmpty()) NectarPalette.Muted else NectarPalette.Ink,
        maxLines = 2,
        overflow = TextOverflow.Ellipsis,
    )
}

@Composable
private fun RegionOptionRow(
    region: AddressRegion,
    selected: Boolean,
    onClick: () -> Unit,
) {
    Row(
        modifier = Modifier
            .fillMaxWidth()
            .clickable(onClick = onClick)
            .padding(vertical = 14.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.SpaceBetween,
    ) {
        Text(region.name, color = NectarPalette.Ink, modifier = Modifier.weight(1f))
        if (selected) {
            Text("已选", color = NectarPalette.Green, fontWeight = FontWeight.SemiBold)
        }
    }
}

private fun AddressRegionPickerStep.title(): String =
    when (this) {
        AddressRegionPickerStep.Province -> "选择省份"
        AddressRegionPickerStep.City -> "选择城市"
        AddressRegionPickerStep.District -> "选择区县"
        AddressRegionPickerStep.Street -> "选择街道/乡镇"
    }

private fun AddressRegionPickerState.selectedCodeForCurrentStep(): String? =
    when (currentStep) {
        AddressRegionPickerStep.Province -> selectedProvince?.code
        AddressRegionPickerStep.City -> selectedCity?.code
        AddressRegionPickerStep.District -> selectedDistrict?.code
        AddressRegionPickerStep.Street -> selectedStreet?.code
    }

private fun orderStatusLabel(status: String): String =
    when (status) {
        "pending_payment" -> "待支付"
        "paid" -> "已支付"
        "processing" -> "备货中"
        "shipped" -> "已发货"
        "completed" -> "已完成"
        "cancelled", "canceled" -> "已取消"
        else -> status.ifBlank { "未提供" }
    }

private fun orderStatusTone(status: String): NectarStatusTone =
    when (status) {
        "pending_payment" -> NectarStatusTone.Warning
        "paid", "processing", "shipped" -> NectarStatusTone.Info
        "completed" -> NectarStatusTone.Success
        "cancelled", "canceled" -> NectarStatusTone.Neutral
        else -> NectarStatusTone.Neutral
    }

private fun money(value: Double): String =
    String.format(Locale.CHINA, "¥%.2f", value)

private fun displayTime(value: String?): String =
    value
        ?.replace("T", " ")
        ?.substringBefore("+")
        ?.substringBefore(".")
        ?.takeIf { it.isNotBlank() }
        ?: "未提供"

@Composable
private fun accountTextFieldColors() = OutlinedTextFieldDefaults.colors(
    focusedBorderColor = NectarPalette.Green,
    unfocusedBorderColor = NectarPalette.Divider,
    disabledBorderColor = NectarPalette.Divider,
    focusedContainerColor = NectarPalette.Surface,
    unfocusedContainerColor = NectarPalette.Surface,
    disabledContainerColor = NectarPalette.Search,
    cursorColor = NectarPalette.Green,
)

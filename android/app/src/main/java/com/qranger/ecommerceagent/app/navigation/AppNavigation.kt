package com.qranger.ecommerceagent.app.navigation

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.AccountCircle
import androidx.compose.material.icons.filled.AutoAwesome
import androidx.compose.material.icons.filled.Category
import androidx.compose.material.icons.filled.ShoppingBag
import androidx.compose.material3.Icon
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.NavigationBarItemDefaults
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.unit.dp
import com.qranger.ecommerceagent.feature.account.ui.AddressRoute
import com.qranger.ecommerceagent.feature.account.ui.MyDetailsRoute
import com.qranger.ecommerceagent.feature.account.ui.OrderDetailRoute
import com.qranger.ecommerceagent.feature.account.ui.OrdersRoute
import com.qranger.ecommerceagent.feature.account.ui.ProfileRoute
import com.qranger.ecommerceagent.feature.auth.ui.LoginRoute
import com.qranger.ecommerceagent.feature.cart.ui.CartRoute
import com.qranger.ecommerceagent.feature.cart.ui.CheckoutRoute
import com.qranger.ecommerceagent.feature.cart.ui.OrderSuccessRoute
import com.qranger.ecommerceagent.feature.chat.ui.GuideChatRoute
import com.qranger.ecommerceagent.feature.explore.ui.ExploreRoute
import com.qranger.ecommerceagent.core.designsystem.component.NectarPalette
import com.qranger.ecommerceagent.feature.product.ui.ProductDetailRoute
import com.qranger.ecommerceagent.domain.model.OrderDetail

@Composable
fun AppNavigation() {
    var currentTab by remember { mutableStateOf(MainTab.Agent) }
    var overlay by remember { mutableStateOf<AppOverlay?>(null) }

    when (val currentOverlay = overlay) {
        AppOverlay.Login -> LoginRoute(
            onBack = { overlay = null },
            onLoggedIn = {
                overlay = null
                currentTab = MainTab.Account
            },
        )
        is AppOverlay.ProductDetail -> ProductDetailRoute(
            productId = currentOverlay.productId,
            onBack = { overlay = null },
        )
        AppOverlay.Orders -> OrdersRoute(
            onBack = { overlay = null },
            onOpenOrder = { overlay = AppOverlay.OrderDetailPage(it) },
        )
        is AppOverlay.OrderDetailPage -> OrderDetailRoute(
            orderId = currentOverlay.orderId,
            onBack = { overlay = AppOverlay.Orders },
        )
        AppOverlay.MyDetails -> MyDetailsRoute(
            onBack = { overlay = null },
            onLogin = { overlay = AppOverlay.Login },
        )
        is AppOverlay.Address -> AddressRoute(
            onBack = {
                overlay = if (currentOverlay.returnToCheckout) AppOverlay.Checkout else null
            },
        )
        AppOverlay.Checkout -> CheckoutRoute(
            onBack = { overlay = null },
            onLogin = { overlay = AppOverlay.Login },
            onManageAddress = { overlay = AppOverlay.Address(returnToCheckout = true) },
            onSuccess = { overlay = AppOverlay.OrderSuccess(it) },
        )
        is AppOverlay.OrderSuccess -> OrderSuccessRoute(
            order = currentOverlay.order,
            onOpenOrders = { overlay = AppOverlay.Orders },
            onBackHome = {
                overlay = null
                currentTab = MainTab.Account
            },
        )
        null -> Scaffold(
            containerColor = if (currentTab == MainTab.Agent) Color.White else NectarPalette.Background,
        ) { innerPadding ->
            Box(modifier = Modifier.padding(innerPadding)) {
                when (currentTab) {
                    MainTab.Agent -> GuideChatRoute(
                        onOpenProduct = { overlay = AppOverlay.ProductDetail(it) },
                        onOpenExplore = { currentTab = MainTab.Explore },
                        onOpenCart = { currentTab = MainTab.Cart },
                        onOpenCheckout = { overlay = AppOverlay.Checkout },
                        onOpenAccount = { currentTab = MainTab.Account },
                    )
                    MainTab.Explore -> ExploreRoute(
                        onBack = { currentTab = MainTab.Agent },
                        onOpenProduct = { overlay = AppOverlay.ProductDetail(it) },
                    )
                    MainTab.Cart -> CartRoute(
                        onBack = { currentTab = MainTab.Agent },
                        onGoToAgent = { currentTab = MainTab.Agent },
                        onLogin = { overlay = AppOverlay.Login },
                        onCheckout = { overlay = AppOverlay.Checkout },
                        onOpenProduct = { overlay = AppOverlay.ProductDetail(it) },
                    )
                    MainTab.Account -> ProfileRoute(
                        onBack = { currentTab = MainTab.Agent },
                        onOpenOrders = { overlay = AppOverlay.Orders },
                        onOpenDetails = { overlay = AppOverlay.MyDetails },
                        onOpenAddress = { overlay = AppOverlay.Address() },
                        onLogin = { overlay = AppOverlay.Login },
                    )
                }
            }
        }
    }
}

@Composable
private fun MainBottomBar(
    currentTab: MainTab,
    onTabSelected: (MainTab) -> Unit,
) {
    Surface(
        color = Color.Transparent,
        shadowElevation = 0.dp,
    ) {
        NavigationBar(
            modifier = Modifier
                .padding(horizontal = 12.dp, vertical = 8.dp)
                .clip(RoundedCornerShape(24.dp)),
            containerColor = NectarPalette.Surface,
            tonalElevation = 0.dp,
        ) {
            MainTab.entries.forEach { tab ->
                val selected = currentTab == tab
                NavigationBarItem(
                    selected = selected,
                    onClick = { onTabSelected(tab) },
                    icon = {
                        Box(
                            modifier = Modifier
                                .size(34.dp)
                                .clip(RoundedCornerShape(17.dp))
                                .background(if (selected) NectarPalette.GreenSoft else Color.Transparent),
                        ) {
                            Icon(
                                tab.icon,
                                contentDescription = tab.label,
                                modifier = Modifier.padding(7.dp),
                            )
                        }
                    },
                    label = { Text(tab.label) },
                    colors = NavigationBarItemDefaults.colors(
                        selectedIconColor = NectarPalette.Green,
                        selectedTextColor = NectarPalette.Green,
                        indicatorColor = Color.Transparent,
                        unselectedIconColor = NectarPalette.Muted,
                        unselectedTextColor = NectarPalette.Muted,
                    ),
                )
            }
        }
    }
}

private enum class MainTab(
    val label: String,
    val icon: ImageVector,
) {
    Agent("会寻", Icons.Filled.AutoAwesome),
    Explore("分类", Icons.Filled.Category),
    Cart("购物车", Icons.Filled.ShoppingBag),
    Account("我的", Icons.Filled.AccountCircle),
}

private sealed interface AppOverlay {
    data object Login : AppOverlay
    data class ProductDetail(val productId: String) : AppOverlay
    data object Orders : AppOverlay
    data class OrderDetailPage(val orderId: String) : AppOverlay
    data object MyDetails : AppOverlay
    data class Address(val returnToCheckout: Boolean = false) : AppOverlay
    data object Checkout : AppOverlay
    data class OrderSuccess(val order: OrderDetail) : AppOverlay
}

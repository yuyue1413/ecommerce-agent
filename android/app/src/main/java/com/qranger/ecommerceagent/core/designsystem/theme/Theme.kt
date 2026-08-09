package com.qranger.ecommerceagent.core.designsystem.theme

import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable

private val LightColors = lightColorScheme(
    primary = BrandBlue,
    onPrimary = BrandCard,
    secondary = BrandGreen,
    secondaryContainer = BrandGreenSoft,
    onSecondaryContainer = BrandGreenDark,
    surface = BrandSurface,
    background = BrandSurface,
    surfaceContainerLowest = BrandCard,
    surfaceContainerLow = BrandSurfaceVariant,
    onSurface = BrandInk,
    onBackground = BrandInk,
    surfaceVariant = BrandSurfaceVariant,
    outlineVariant = BrandOutline,
    outline = BrandOutline,
    onSurfaceVariant = BrandMuted,
    error = BrandWarning,
)

private val DarkColors = darkColorScheme(
    primary = BrandBlue,
    secondary = BrandGreen,
    secondaryContainer = BrandGreenSoft,
)

@Composable
fun EcommerceAgentTheme(
    darkTheme: Boolean = false,
    content: @Composable () -> Unit,
) {
    MaterialTheme(
        colorScheme = if (darkTheme) DarkColors else LightColors,
        typography = AppTypography,
        content = content,
    )
}

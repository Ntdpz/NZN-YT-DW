package th.ntdpz.ytdw.prototype.ui

import androidx.compose.material3.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.foundation.shape.RoundedCornerShape

/* Hallmark · P5 H5 E4 S5 R5 V5 · modern-minimal · native task workspace · design.md */
object AppTokens {
    val Blue = Color(0xFF264A61)
    val Paper = Color(0xFFF6F7F9)
    val Surface = Color(0xFFFFFFFF)
    val Ink = Color(0xFF182733)
    val Muted = Color(0xFF526371)
    val Rule = Color(0xFFDCE3E8)
    val SoftBlue = Color(0xFFE6EEF4)
    val Error = Color(0xFFA52B30)
    val ErrorSurface = Color(0xFFFCECED)
    val Success = Color(0xFF226844)
    val SuccessSurface = Color(0xFFEAF4EE)
    val Transparent = Color.Transparent
    val SpaceXs = 4.dp
    val SpaceSm = 8.dp
    val SpaceMd = 12.dp
    val SpaceLg = 16.dp
    val SpaceXl = 24.dp
    val Space2xl = 32.dp
    val Target = 56.dp
    val ControlShape = RoundedCornerShape(16.dp)
    val CardShape = RoundedCornerShape(20.dp)
    val BodyFont = FontFamily.SansSerif
}

@Composable fun YtDwTheme(content: @Composable () -> Unit) {
    MaterialTheme(colorScheme = lightColorScheme(
        primary = AppTokens.Blue, onPrimary = AppTokens.Surface,
        primaryContainer = AppTokens.SoftBlue, onPrimaryContainer = AppTokens.Blue,
        background = AppTokens.Paper, onBackground = AppTokens.Ink,
        surface = AppTokens.Surface, onSurface = AppTokens.Ink,
        surfaceVariant = AppTokens.Paper, onSurfaceVariant = AppTokens.Muted,
        outline = AppTokens.Muted, outlineVariant = AppTokens.Rule,
        error = AppTokens.Error, onError = AppTokens.Surface,
        errorContainer = AppTokens.ErrorSurface, onErrorContainer = AppTokens.Error),
        typography = Typography(
            headlineSmall = TextStyle(fontFamily = AppTokens.BodyFont, fontSize = 26.sp, lineHeight = 36.sp, fontWeight = FontWeight.SemiBold),
            titleLarge = TextStyle(fontFamily = AppTokens.BodyFont, fontSize = 22.sp, lineHeight = 30.sp, fontWeight = FontWeight.SemiBold),
            titleMedium = TextStyle(fontFamily = AppTokens.BodyFont, fontSize = 18.sp, lineHeight = 26.sp, fontWeight = FontWeight.SemiBold),
            bodyLarge = TextStyle(fontFamily = AppTokens.BodyFont, fontSize = 18.sp, lineHeight = 28.sp),
            bodyMedium = TextStyle(fontFamily = AppTokens.BodyFont, fontSize = 16.sp, lineHeight = 24.sp),
            labelLarge = TextStyle(fontFamily = AppTokens.BodyFont, fontSize = 18.sp, lineHeight = 26.sp, fontWeight = FontWeight.Medium),
            labelMedium = TextStyle(fontFamily = AppTokens.BodyFont, fontSize = 14.sp, lineHeight = 20.sp, fontWeight = FontWeight.Medium)),
        shapes = Shapes(medium = AppTokens.ControlShape, large = AppTokens.CardShape), content = content)
}

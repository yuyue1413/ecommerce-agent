package com.qranger.ecommerceagent.feature.chat.ui

import android.app.Activity
import android.content.Context
import android.content.Intent
import android.net.Uri
import android.speech.RecognizerIntent
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.expandHorizontally
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.shrinkHorizontally
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.Spring
import androidx.compose.animation.core.animateDpAsState
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.spring
import androidx.compose.animation.core.tween
import androidx.compose.foundation.background
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.combinedClickable
import androidx.compose.foundation.ExperimentalFoundationApi
import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.foundation.relocation.BringIntoViewRequester
import androidx.compose.foundation.relocation.bringIntoViewRequester
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.LazyListState
import androidx.compose.foundation.lazy.LazyRow
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.Send
import androidx.compose.material.icons.filled.AccountCircle
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.AutoAwesome
import androidx.compose.material.icons.filled.Category
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.Delete
import androidx.compose.material.icons.filled.Keyboard
import androidx.compose.material.icons.filled.KeyboardArrowDown
import androidx.compose.material.icons.filled.KeyboardVoice
import androidx.compose.material.icons.filled.Menu
import androidx.compose.material.icons.filled.PhotoCamera
import androidx.compose.material.icons.filled.ShoppingBag
import androidx.compose.material.icons.filled.Star
import androidx.compose.material3.AssistChip
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.DrawerValue
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.ModalDrawerSheet
import androidx.compose.material3.ModalBottomSheet
import androidx.compose.material3.ModalNavigationDrawer
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.OutlinedTextFieldDefaults
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.rememberDrawerState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.derivedStateOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.snapshotFlow
import androidx.compose.runtime.withFrameNanos
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.input.pointer.PointerEventPass
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.focus.focusRequester
import androidx.compose.ui.focus.onFocusChanged
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.core.content.FileProvider
import androidx.lifecycle.viewmodel.compose.viewModel
import coil.compose.AsyncImage
import coil.compose.SubcomposeAsyncImage
import com.qranger.ecommerceagent.core.history.ChatHistorySessionSummaryDto
import com.qranger.ecommerceagent.domain.model.ChatClarificationAnswer
import com.qranger.ecommerceagent.domain.model.ChatClarificationGroup
import com.qranger.ecommerceagent.domain.model.ChatClarificationOption
import com.qranger.ecommerceagent.domain.model.Cart
import com.qranger.ecommerceagent.domain.model.CartItem
import com.qranger.ecommerceagent.domain.model.TraceTimeline
import com.qranger.ecommerceagent.feature.chat.ChatInputMode
import com.qranger.ecommerceagent.feature.chat.GuideChatIntent
import com.qranger.ecommerceagent.feature.chat.GuideChatItem
import com.qranger.ecommerceagent.feature.chat.GuideChatViewModel
import com.qranger.ecommerceagent.feature.chat.GuideMessage
import com.qranger.ecommerceagent.feature.chat.GuideMessageAttachment
import com.qranger.ecommerceagent.feature.chat.GuideMessageRole
import com.qranger.ecommerceagent.feature.chat.GuideProductCard
import com.qranger.ecommerceagent.feature.chat.PendingChatImage
import com.qranger.ecommerceagent.feature.chat.PendingChatImageSource
import com.qranger.ecommerceagent.core.designsystem.component.NectarPalette
import com.qranger.ecommerceagent.core.designsystem.component.NectarSkeletonBlock
import com.qranger.ecommerceagent.core.designsystem.component.NectarStatusPill
import com.qranger.ecommerceagent.core.designsystem.component.NectarStatusTone
import java.io.File
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch

@Composable
internal fun GuideClarificationSheet(
    question: String,
    options: List<String>,
    groups: List<ChatClarificationGroup>,
    onOptionClicked: (String) -> Unit,
    onSubmit: (List<ChatClarificationAnswer>, String) -> Unit,
) {
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 20.dp, vertical = 12.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        Row(
            modifier = Modifier.fillMaxWidth(),
            horizontalArrangement = Arrangement.spacedBy(10.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Box(
                modifier = Modifier
                    .size(34.dp)
                    .clip(RoundedCornerShape(17.dp))
                    .background(NectarPalette.GreenSoft),
                contentAlignment = Alignment.Center,
            ) {
                Icon(Icons.Filled.AutoAwesome, contentDescription = null, tint = NectarPalette.Green, modifier = Modifier.size(18.dp))
            }
            Column(modifier = Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                Text(
                    text = "再确认一下",
                    color = NectarPalette.Ink,
                    style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.SemiBold,
                )
                if (question.isNotBlank()) {
                    Text(
                        text = question,
                        color = NectarPalette.Muted,
                        style = MaterialTheme.typography.bodyMedium,
                    )
                }
            }
        }
        if (groups.isNotEmpty()) {
            GuidePagedClarificationOptions(
                question = "",
                groups = groups,
                onSubmit = onSubmit,
            )
        } else {
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .horizontalScroll(rememberScrollState()),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                options.forEach { option ->
                    AssistChip(
                        onClick = { onOptionClicked(option) },
                        label = { Text(text = option, maxLines = 1) },
                        colors = androidx.compose.material3.AssistChipDefaults.assistChipColors(
                            containerColor = NectarPalette.GreenSoft,
                            labelColor = NectarPalette.Green,
                        ),
                    )
                }
            }
        }
        Spacer(modifier = Modifier.height(8.dp))
    }
}

@Composable
private fun GuidePagedClarificationOptions(
    question: String,
    groups: List<ChatClarificationGroup>,
    onSubmit: (List<ChatClarificationAnswer>, String) -> Unit,
) {
    var answers by remember(question) { mutableStateOf<Map<String, String>>(emptyMap()) }
    var customInputs by remember(question) { mutableStateOf<Map<String, String>>(emptyMap()) }
    var currentIndex by rememberSaveable(question) { mutableStateOf(0) }
    val safeIndex = currentIndex.coerceIn(0, groups.lastIndex)
    val group = groups[safeIndex]
    val selectedAnswer = answers[group.id]
    val customSelected = selectedAnswer == "__custom__"
    val canContinue = if (customSelected) customInputs[group.id].orEmpty().trim().isNotBlank() else selectedAnswer != null
    val isLast = safeIndex == groups.lastIndex

    Column(
        modifier = Modifier.fillMaxWidth(),
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        if (question.isNotBlank()) {
            GuideMessageBubble(
                message = GuideMessage(
                    id = "clarification-question",
                    role = GuideMessageRole.ASSISTANT,
                    content = question,
                ),
            )
        }
        ClarificationQuestionCard(
            group = group,
            currentIndex = safeIndex,
            totalCount = groups.size,
            selectedAnswer = selectedAnswer,
            customInput = customInputs[group.id].orEmpty(),
            canContinue = canContinue,
            isLast = isLast,
            onOptionSelected = { value -> answers = answers + (group.id to value) },
            onCustomInputChanged = { value -> customInputs = customInputs + (group.id to value) },
            onBack = { currentIndex = safeIndex - 1 },
            onNextOrSubmit = {
                if (!isLast) {
                    currentIndex = safeIndex + 1
                } else {
                    val answerList = buildClarificationAnswers(groups, answers, customInputs)
                    val summary = groups.mapNotNull { item ->
                        answerList.firstOrNull { it.groupId == item.id }?.visibleValue()?.let { "${item.title}: $it" }
                    }.joinToString("; ")
                    onSubmit(answerList, summary)
                }
            },
        )
    }
}

@Composable
internal fun GuideClarificationOptions(
    question: String,
    options: List<String>,
    groups: List<ChatClarificationGroup>,
    onOptionClicked: (String) -> Unit,
    onSubmit: (List<ChatClarificationAnswer>, String) -> Unit,
) {
    if (groups.isNotEmpty()) {
        GuidePagedClarificationOptions(
            question = question,
            groups = groups,
            onSubmit = onSubmit,
        )
        return
    }

    Column(
        modifier = Modifier.fillMaxWidth(),
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        if (question.isNotBlank()) {
            GuideMessageBubble(
                message = GuideMessage(
                    id = "clarification-question",
                    role = GuideMessageRole.ASSISTANT,
                    content = question,
                ),
            )
        }
        Row(
            modifier = Modifier
                .fillMaxWidth()
                .horizontalScroll(rememberScrollState()),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            options.forEach { option ->
                AssistChip(
                    onClick = { onOptionClicked(option) },
                    label = { Text(text = option, maxLines = 1) },
                    colors = androidx.compose.material3.AssistChipDefaults.assistChipColors(
                        containerColor = NectarPalette.GreenSoft,
                        labelColor = NectarPalette.Green,
                    ),
                )
            }
        }
    }
}

@Composable
private fun ClarificationQuestionCard(
    group: ChatClarificationGroup,
    currentIndex: Int,
    totalCount: Int,
    selectedAnswer: String?,
    customInput: String,
    canContinue: Boolean,
    isLast: Boolean,
    onOptionSelected: (String) -> Unit,
    onCustomInputChanged: (String) -> Unit,
    onBack: () -> Unit,
    onNextOrSubmit: () -> Unit,
) {
    val customSelected = selectedAnswer == "__custom__"
    Card(
        modifier = Modifier.fillMaxWidth(),
        shape = RoundedCornerShape(8.dp),
        colors = CardDefaults.cardColors(containerColor = NectarPalette.Surface),
        border = BorderStroke(1.dp, NectarPalette.Divider.copy(alpha = 0.75f)),
    ) {
        Column(
            modifier = Modifier.padding(12.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Text(
                text = "问题 ${currentIndex + 1}/$totalCount",
                color = NectarPalette.Muted,
                style = MaterialTheme.typography.labelSmall,
            )
            Text(
                text = group.title,
                color = NectarPalette.Ink,
                style = MaterialTheme.typography.titleSmall,
                fontWeight = FontWeight.SemiBold,
            )
            Row(
                modifier = Modifier
                    .fillMaxWidth()
                    .horizontalScroll(rememberScrollState()),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                group.options.forEach { option ->
                    val optionKey = option.optionId ?: option.id
                    val selected = selectedAnswer == optionKey || (option.custom && customSelected)
                    val optionLabel = option.candidateCount?.let { count ->
                        if (option.label.contains("款") || option.label.contains("(")) {
                            option.label
                        } else {
                            "${option.label} · ${count}款"
                        }
                    } ?: option.label
                    AssistChip(
                        onClick = { onOptionSelected(if (option.custom) "__custom__" else optionKey) },
                        label = { Text(text = optionLabel, maxLines = 1) },
                        colors = androidx.compose.material3.AssistChipDefaults.assistChipColors(
                            containerColor = if (selected) NectarPalette.Green else NectarPalette.GreenSoft,
                            labelColor = if (selected) Color.White else NectarPalette.Green,
                        ),
                    )
                }
            }
            if (customSelected) {
                OutlinedTextField(
                    value = customInput,
                    onValueChange = onCustomInputChanged,
                    modifier = Modifier.fillMaxWidth(),
                    singleLine = true,
                    placeholder = { Text("输入你的${group.title}") },
                    shape = RoundedCornerShape(18.dp),
                )
            }
            Row(
                modifier = Modifier.fillMaxWidth(),
                horizontalArrangement = Arrangement.spacedBy(8.dp),
            ) {
                if (currentIndex > 0) {
                    ClarificationStepButton(
                        text = "上一步",
                        enabled = true,
                        primary = false,
                        modifier = Modifier.weight(1f),
                        onClick = onBack,
                    )
                }
                ClarificationStepButton(
                    text = if (isLast) "提交" else "下一步",
                    enabled = canContinue,
                    primary = true,
                    modifier = Modifier.weight(1f),
                    onClick = onNextOrSubmit,
                )
            }
        }
    }
}

@Composable
private fun ClarificationStepButton(
    text: String,
    enabled: Boolean,
    primary: Boolean,
    modifier: Modifier = Modifier,
    onClick: () -> Unit,
) {
    val color = when {
        primary && enabled -> NectarPalette.Green
        primary -> NectarPalette.Divider
        else -> NectarPalette.GreenSoft
    }
    val textColor = if (primary) Color.White else NectarPalette.Green
    Surface(
        modifier = modifier
            .clip(RoundedCornerShape(22.dp))
            .clickable(enabled = enabled, onClick = onClick),
        color = color,
        shape = RoundedCornerShape(22.dp),
    ) {
        Text(
            text = text,
            color = textColor,
            style = MaterialTheme.typography.bodyMedium,
            fontWeight = FontWeight.Bold,
            modifier = Modifier.padding(vertical = 11.dp),
        )
    }
}

private fun buildClarificationAnswers(
    groups: List<ChatClarificationGroup>,
    answers: Map<String, String>,
    customInputs: Map<String, String>,
): List<ChatClarificationAnswer> {
    return groups.mapNotNull { group ->
        val raw = answers[group.id] ?: return@mapNotNull null
        if (raw == "__custom__") {
            val customValue = customInputs[group.id].orEmpty().trim()
            if (customValue.isBlank()) {
                null
            } else {
                ChatClarificationAnswer(groupId = group.id, customValue = customValue)
            }
        } else {
            val option = group.options.firstOrNull { (it.optionId ?: it.id) == raw } ?: return@mapNotNull null
            ChatClarificationAnswer(
                groupId = group.id,
                optionId = option.optionId ?: option.id,
                value = option.value ?: option.label,
                filter = option.filter,
            )
        }
    }
}

private fun ChatClarificationAnswer.visibleValue(): String? {
    return customValue?.takeIf { it.isNotBlank() } ?: value?.takeIf { it.isNotBlank() }
}

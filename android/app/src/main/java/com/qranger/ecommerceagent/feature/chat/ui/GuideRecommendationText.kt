package com.qranger.ecommerceagent.feature.chat.ui

import com.qranger.ecommerceagent.feature.chat.GuideProductCard

internal data class GuideRecommendationText(
    val title: String,
    val reason: String,
    val fromLlm: Boolean,
)

internal fun recommendationIntro(summary: String, hasPerCardLlmReason: Boolean): String {
    val withoutPlaceholders = stripProductCardPlaceholders(summary)
    val firstRecommendation = recommendationTitleLinePattern().find(withoutPlaceholders)?.range?.first
    val introSource = if (hasPerCardLlmReason && firstRecommendation != null) {
        withoutPlaceholders.substring(0, firstRecommendation)
    } else {
        withoutPlaceholders
    }
    val clean = introSource
        .replace(Regex("[ \\t\\x0B\\f\\r]+"), " ")
        .replace(Regex("\\n\\s*"), "\n")
        .trim()
    if (clean.isBlank()) return ""
    return clean.take(220).trimEnd()
}

internal fun mainProductName(name: String): String {
    val clean = name.replace(Regex("\\s+"), " ").trim()
    if (clean.isBlank()) return "商品"
    val separators = listOf("｜", "|", "，", ",", "（", "(", "【", "[", "/", " - ", "—")
    val primary = separators.fold(clean) { current, separator ->
        current.substringBefore(separator).trim().ifBlank { current }
    }
    val words = primary.split(" ").filter { it.isNotBlank() }
    val compact = if (words.size >= 2 && words.first().any { it.isLetter() }) {
        words.take(2).joinToString(" ")
    } else {
        primary
    }
    return compact.take(18).ifBlank { clean.take(18) }
}

internal fun recommendationTextForCard(
    card: GuideProductCard,
    index: Int,
    llmSummary: String,
): GuideRecommendationText {
    val marked = extractMarkedRecommendationText(llmSummary, card, index)
    if (marked != null) return marked

    val fromLlm = extractLlmReasonForProduct(llmSummary, card.name, index)
    if (fromLlm.isNotBlank()) {
        return GuideRecommendationText(
            title = defaultRecommendationTitle(index, card),
            reason = fromLlm,
            fromLlm = true,
        )
    }

    return GuideRecommendationText(
        title = defaultRecommendationTitle(index, card),
        reason = cleanCardReason(card.reason, card.name),
        fromLlm = false,
    )
}

private fun defaultRecommendationTitle(index: Int, card: GuideProductCard): String {
    return "推荐 ${index + 1}：${mainProductName(card.name)}"
}

private fun extractMarkedRecommendationText(
    summary: String,
    card: GuideProductCard,
    index: Int,
): GuideRecommendationText? {
    val cleanSummary = summary.trim()
    if (cleanSummary.isBlank()) return null

    val placeholder = productCardPlaceholderPattern(card.productId).find(cleanSummary)
    val titleMatches = recommendationTitleLinePattern(index + 1).findAll(cleanSummary).toList()
    val titleMatch = if (placeholder != null) {
        titleMatches.lastOrNull { it.range.first < placeholder.range.first }
    } else {
        titleMatches.firstOrNull()
    } ?: return null

    val start = titleMatch.range.first
    val end = placeholder?.range?.first
        ?: recommendationTitleLinePattern(index + 2).find(cleanSummary, titleMatch.range.last + 1)?.range?.first
        ?: cleanSummary.length
    val block = cleanSummary.substring(start, end).trim()
    val lines = block
        .lines()
        .map { it.trim() }
        .filter { it.isNotBlank() }
    val title = lines.firstOrNull()
        ?.replace(Regex("^\\s*推荐\\s*${index + 1}\\s*[:：]\\s*"), "推荐 ${index + 1}：")
        ?.take(42)
        ?: defaultRecommendationTitle(index, card)
    val reason = cleanCardReason(lines.drop(1).joinToString(" "), card.name)
    if (reason.isBlank()) return null
    return GuideRecommendationText(
        title = title,
        reason = reason,
        fromLlm = true,
    )
}

private fun extractLlmReasonForProduct(summary: String, productName: String, index: Int): String {
    val cleanSummary = summary.trim()
    if (cleanSummary.isBlank()) return ""
    val ordinalReason = extractOrdinalRecommendationReason(cleanSummary, productName, index)
    if (ordinalReason.isNotBlank()) return ordinalReason

    val mainName = mainProductName(productName)
    val names = listOf(productName, mainName)
        .map { it.trim() }
        .filter { it.length >= 2 }
        .distinct()
    if (names.isEmpty()) return ""

    val segments = cleanSummary
        .split(Regex("[\\n\\r]+|(?<=[。！？!?])\\s*"))
        .map { it.trim() }
        .filter { it.isNotBlank() }

    val matchedIndex = segments.indexOfFirst { segment ->
        names.any { name -> segment.contains(name, ignoreCase = true) }
    }
    val matched = if (matchedIndex >= 0) {
        listOfNotNull(
            segments.getOrNull(matchedIndex),
            segments.getOrNull(matchedIndex + 1),
        ).joinToString(" ")
    } else {
        names.firstNotNullOfOrNull { name ->
            val start = cleanSummary.indexOf(name, ignoreCase = true)
            if (start >= 0) cleanSummary.substring(start).take(150) else null
        }.orEmpty()
    }

    return cleanCardReason(matched, productName)
}

private fun extractOrdinalRecommendationReason(summary: String, productName: String, index: Int): String {
    val current = recommendationTitleLinePattern(index + 1).find(summary) ?: return ""
    val next = recommendationTitleLinePattern(index + 2).find(summary, current.range.last + 1)
    val end = next?.range?.first ?: summary.length
    val block = summary.substring(current.range.first, end)
    val reason = block
        .lines()
        .drop(1)
        .joinToString(" ")
    return cleanCardReason(reason, productName)
}

private fun stripProductCardPlaceholders(value: String): String {
    return value.replace(Regex("\\[\\[\\s*(?:PRODUCT_CARD|product_card|product|card)\\s*[:=][^\\]]+\\]\\]"), "")
}

private fun productCardPlaceholderPattern(productId: String): Regex {
    return Regex(
        "\\[\\[\\s*(?:PRODUCT_CARD|product_card|product|card)\\s*[:=]\\s*${Regex.escape(productId)}\\s*\\]\\]",
        RegexOption.IGNORE_CASE,
    )
}

private fun recommendationTitleLinePattern(number: Int? = null): Regex {
    val numberPart = number?.toString() ?: "\\d+"
    return Regex("(^|[\\n\\r])\\s*推荐\\s*$numberPart\\s*[:：][^\\n\\r]*")
}

private fun cleanCardReason(value: String, productName: String): String {
    var text = value.replace(Regex("\\s+"), " ").trim()
    if (text.isBlank()) return ""
    val mainName = mainProductName(productName)
    text = stripProductCardPlaceholders(text)
        .replace(Regex("商品标题[:：]\\s*[^。！？!?；;]+"), "")
        .replace(Regex("标题[:：]\\s*[^。！？!?；;]+"), "")
        .trim()
    val titleOnly = text
        .removePrefix("商品标题：")
        .removePrefix("商品标题:")
        .removePrefix("标题：")
        .removePrefix("标题:")
        .trim(' ', '：', ':', '，', ',', '。')
    if (titleOnly == productName || titleOnly == mainName) return ""

    listOf(productName, mainName).filter { it.isNotBlank() }.forEach { name ->
        text = text.replace(name, "").trim()
    }
    text = text
        .replace(Regex("^[\\s✨🔥🌿💡⭐🌟📱👕🧴]*"), "")
        .replace(Regex("^(推荐\\s*\\d+|第[一二三四五六七八九十]+款)?\\s*[|｜:：、.．-]*\\s*"), "")
        .trim(' ', '：', ':', '，', ',', '。')

    if (text.length < 8) return ""
    if (text.startsWith("商品标题") || text.startsWith("类目") || text.startsWith("价格")) return ""
    return text.take(150)
}

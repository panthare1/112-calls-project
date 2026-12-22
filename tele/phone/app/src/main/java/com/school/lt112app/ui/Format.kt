package com.school.lt112app.ui

import com.school.lt112app.data.Event
import java.text.NumberFormat
import java.util.Locale

/*
 * Small text helpers. They are plain functions (no Android needed),
 * so they are easy to unit test - see FormatAndParsingTest.
 */

/** 1234567 -> "1,234,567" (or "1 234 567" on a Lithuanian phone). */
fun formatCount(count: Long, locale: Locale = Locale.getDefault()): String =
    NumberFormat.getIntegerInstance(locale).format(count)

/** Text shown when a type is missing in the database. */
const val UNKNOWN_TYPE = "(unknown)"

/**
 * The small text under a map marker's title, e.g.
 * "Gaisras pastate · 2022-03 · 3 calls"
 */
fun eventSnippet(event: Event): String {
    val parts = mutableListOf<String>()
    event.subtype?.let { parts.add(it) }
    if (event.year != null && event.month != null) {
        // Locale.ROOT so the digits are always 0-9
        parts.add(String.format(Locale.ROOT, "%d-%02d", event.year, event.month))
    } else if (event.year != null) {
        parts.add(event.year.toString())
    }
    if (event.calls > 1) parts.add("${event.calls} calls")
    return parts.joinToString(" · ")
}

package com.school.lt112app

import com.school.lt112app.data.EventsResponse
import com.school.lt112app.data.StatsResponse
import com.school.lt112app.data.lt112Json
import com.school.lt112app.ui.eventSnippet
import com.school.lt112app.ui.formatCount
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.util.Locale

/**
 * Local unit tests: they run on the PC (no phone/emulator needed).
 * Run them with:  gradlew.bat testDebugUnitTest
 */
class FormatAndParsingTest {

    /** A shortened copy of what GET /events?dedupe=true returns. */
    private val sampleEventsJson = """
        {
          "count": 2,
          "truncated": true,
          "data": [
            {
              "latitude": 54.6872, "longitude": 25.2797,
              "higher_level_incident_type": "Gaisras",
              "lower_level_incident_type": "Gaisras pastate",
              "year": 2022, "month": 3,
              "data_quality_flag": 0, "object_id": 12345,
              "cluster_id": "c-17", "calls": 3
            },
            {
              "latitude": 54.70, "longitude": 25.30,
              "higher_level_incident_type": "Eismo įvykis",
              "lower_level_incident_type": null,
              "year": 2021, "month": 11,
              "data_quality_flag": "ok", "object_id": "abc",
              "cluster_id": "noise-5", "calls": 1
            }
          ]
        }
    """.trimIndent()

    @Test
    fun parsesEventsResponse() {
        val response = lt112Json.decodeFromString<EventsResponse>(sampleEventsJson)

        assertEquals(2, response.count)
        assertTrue(response.truncated)
        assertEquals(2, response.data.size)

        val first = response.data[0]
        assertEquals(54.6872, first.latitude, 0.00001)
        assertEquals("Gaisras", first.type)
        assertEquals("Gaisras pastate", first.subtype)
        assertEquals(3, first.calls)

        // Lithuanian letters survive, and a null subtype stays null
        assertEquals("Eismo įvykis", response.data[1].type)
        assertNull(response.data[1].subtype)
    }

    @Test
    fun parsesStatsWithMissingType() {
        val json = """{"data": [{"type": "Gaisras", "count": 1500}, {"type": null, "count": 2}]}"""
        val response = lt112Json.decodeFromString<StatsResponse>(json)

        assertEquals(1500L, response.data[0].count)
        assertNull(response.data[1].type)
    }

    @Test
    fun formatsCountsWithThousandsSeparators() {
        assertEquals("0", formatCount(0, Locale.US))
        assertEquals("999", formatCount(999, Locale.US))
        assertEquals("1,234,567", formatCount(1_234_567, Locale.US))
    }

    @Test
    fun buildsMarkerSnippet() {
        val events = lt112Json.decodeFromString<EventsResponse>(sampleEventsJson).data

        assertEquals("Gaisras pastate · 2022-03 · 3 calls", eventSnippet(events[0]))
        // 1 call -> no "calls" part; no subtype -> just the date
        assertEquals("2021-11", eventSnippet(events[1]))
    }
}

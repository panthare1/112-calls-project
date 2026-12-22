package com.school.lt112app.data

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.Json

/*
 * DTOs ("Data Transfer Objects") = Kotlin classes that mirror the JSON the
 * backend sends. kotlinx.serialization turns the JSON text into these objects.
 *
 * @SerialName("snake_case") maps the JSON field name to a nicer Kotlin name.
 * Fields that might be missing/null in the database are nullable (String?).
 */

/** The JSON settings used everywhere in the app (and in the unit tests). */
val lt112Json = Json {
    ignoreUnknownKeys = true // if the backend adds new fields later, don't crash
    coerceInputValues = true // a null for a non-null field with a default -> use the default
}

/** GET /years -> {"data": [2021, 2022, 2023]} */
@Serializable
data class YearsResponse(
    val data: List<Int> = emptyList(),
)

/** One row of GET /stats/by-type */
@Serializable
data class TypeCount(
    val type: String? = null, // a few rows have no type in the database
    val count: Long = 0,
)

/** GET /stats/by-type -> {"data": [{"type": "...", "count": 123}]} */
@Serializable
data class StatsResponse(
    val data: List<TypeCount> = emptyList(),
)

/**
 * One 112 call (or one unique incident when dedupe=true) from GET /events.
 * The backend also sends data_quality_flag and object_id; we don't use them,
 * so they are simply ignored (see ignoreUnknownKeys above).
 */
@Serializable
data class Event(
    val latitude: Double,
    val longitude: Double,
    @SerialName("higher_level_incident_type") val type: String? = null,
    @SerialName("lower_level_incident_type") val subtype: String? = null,
    val year: Int? = null,
    val month: Int? = null,
    @SerialName("cluster_id") val clusterId: String? = null,
    /** How many calls were about this incident (always 1 when dedupe=false). */
    val calls: Int = 1,
)

/** GET /events */
@Serializable
data class EventsResponse(
    val count: Int = 0,
    /** true = there were more events than `limit`, so not all are shown. */
    val truncated: Boolean = false,
    val data: List<Event> = emptyList(),
)

/** One grid cell of GET /heatmap */
@Serializable
data class HeatCell(
    @SerialName("cell_lat") val cellLat: Double,
    @SerialName("cell_lon") val cellLon: Double,
    val count: Long = 0,
)

/** GET /heatmap */
@Serializable
data class HeatmapResponse(
    val count: Int = 0,
    @SerialName("cell_size") val cellSize: Double = 0.0,
    val data: List<HeatCell> = emptyList(),
)

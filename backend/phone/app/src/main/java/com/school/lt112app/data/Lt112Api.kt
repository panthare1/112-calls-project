package com.school.lt112app.data

import retrofit2.http.GET
import retrofit2.http.Query

/**
 * The backend's HTTP endpoints, described as a Kotlin interface.
 * Retrofit writes the actual code that sends the request for us.
 *
 * - `suspend` = the call runs in the background without freezing the UI.
 * - A @Query parameter that is `null` is left out of the URL completely,
 *   which the backend treats as "no filter".
 *
 * To add a new endpoint (e.g. /danger-zones or /forecast later):
 *   1. add a DTO class in Dtos.kt that matches its JSON,
 *   2. add a function here,
 *   3. add a matching function in Lt112Repository.
 */
interface Lt112Api {

    @GET("years")
    suspend fun getYears(): YearsResponse

    @GET("stats/by-type")
    suspend fun getStatsByType(
        @Query("event_type") eventType: String? = null,
        @Query("year") year: Int? = null,
        @Query("dedupe") dedupe: Boolean = false,
    ): StatsResponse

    @GET("events")
    suspend fun getEvents(
        @Query("min_lat") minLat: Double,
        @Query("max_lat") maxLat: Double,
        @Query("min_lon") minLon: Double,
        @Query("max_lon") maxLon: Double,
        @Query("event_type") eventType: String? = null,
        @Query("year") year: Int? = null,
        @Query("limit") limit: Int = 500,
        @Query("dedupe") dedupe: Boolean = false,
    ): EventsResponse

    @GET("heatmap")
    suspend fun getHeatmap(
        @Query("min_lat") minLat: Double,
        @Query("max_lat") maxLat: Double,
        @Query("min_lon") minLon: Double,
        @Query("max_lon") maxLon: Double,
        @Query("cell_size") cellSize: Double? = null,
        @Query("event_type") eventType: String? = null,
        @Query("year") year: Int? = null,
        @Query("dedupe") dedupe: Boolean = false,
    ): HeatmapResponse
}

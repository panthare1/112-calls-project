package com.school.lt112app.data

import kotlinx.coroutines.CancellationException
import kotlinx.serialization.SerializationException
import retrofit2.HttpException
import java.io.IOException

/** The filters the user picked. `null` means "All". */
data class Filters(
    val eventType: String? = null,
    val year: Int? = null,
    /** false = count every call, true = count unique incidents. */
    val dedupe: Boolean = false,
)

/** A simple map rectangle: south/north latitude, west/east longitude. */
data class BoundingBox(
    val minLat: Double,
    val maxLat: Double,
    val minLon: Double,
    val maxLon: Double,
)

/**
 * The Repository is the only place the screens get data from.
 * It calls the API and turns technical errors into friendly messages.
 *
 * Every function returns a Kotlin `Result`: either success with the data,
 * or failure with an exception whose `message` can be shown to the user.
 */
class Lt112Repository(
    private val api: Lt112Api = ApiClient.api,
    private val baseUrl: String = ApiClient.baseUrl,
) {

    suspend fun getYears(): Result<List<Int>> = safeCall {
        api.getYears().data
    }

    suspend fun getStatsByType(filters: Filters = Filters()): Result<List<TypeCount>> = safeCall {
        api.getStatsByType(filters.eventType, filters.year, filters.dedupe).data
    }

    suspend fun getEvents(box: BoundingBox, filters: Filters, limit: Int = 500): Result<EventsResponse> =
        safeCall {
            api.getEvents(
                minLat = box.minLat, maxLat = box.maxLat,
                minLon = box.minLon, maxLon = box.maxLon,
                eventType = filters.eventType, year = filters.year,
                limit = limit, dedupe = filters.dedupe,
            )
        }

    suspend fun getHeatmap(box: BoundingBox, filters: Filters, cellSize: Double? = null): Result<HeatmapResponse> =
        safeCall {
            api.getHeatmap(
                box.minLat, box.maxLat, box.minLon, box.maxLon,
                cellSize, filters.eventType, filters.year, filters.dedupe,
            )
        }

    /** Runs [block] and converts any error into a readable message. */
    private suspend fun <T> safeCall(block: suspend () -> T): Result<T> {
        return try {
            Result.success(block())
        } catch (e: CancellationException) {
            throw e // the request was cancelled on purpose (e.g. map moved again) - not an error
        } catch (e: IOException) {
            // No connection, wrong IP, server not started, timeout, ...
            Result.failure(Exception("Can't reach the server at $baseUrl. Is uvicorn running?", e))
        } catch (e: HttpException) {
            Result.failure(Exception("The server answered with error ${e.code()}.", e))
        } catch (e: SerializationException) {
            Result.failure(Exception("The server sent data the app doesn't understand.", e))
        } catch (e: Exception) {
            Result.failure(Exception("Something went wrong: ${e.message}", e))
        }
    }
}

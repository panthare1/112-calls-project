package com.school.lt112app.data

import com.school.lt112app.BuildConfig
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import retrofit2.Retrofit
import retrofit2.converter.kotlinx.serialization.asConverterFactory
import java.util.concurrent.TimeUnit

/**
 * Creates the one Retrofit/OkHttp client the whole app shares.
 * `object` = there is exactly one ApiClient (a "singleton").
 */
object ApiClient {

    /** Server address, set in app/build.gradle.kts (lt112.apiUrl). */
    val baseUrl: String = BuildConfig.API_BASE_URL

    private val okHttp = OkHttpClient.Builder()
        // Fail fast when the PC/server is not reachable instead of waiting forever
        .connectTimeout(5, TimeUnit.SECONDS)
        .readTimeout(20, TimeUnit.SECONDS)
        .build()

    /** `by lazy` = only built the first time someone uses it. */
    val api: Lt112Api by lazy {
        Retrofit.Builder()
            .baseUrl(baseUrl)
            .client(okHttp)
            .addConverterFactory(lt112Json.asConverterFactory("application/json".toMediaType()))
            .build()
            .create(Lt112Api::class.java)
    }
}

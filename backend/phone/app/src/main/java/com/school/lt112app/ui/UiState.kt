package com.school.lt112app.ui

/**
 * What a screen is showing right now. Every screen is in exactly one of these:
 * - Loading: waiting for the server
 * - Success: we have data to show
 * - Error: something went wrong, show [message] and a Retry button
 */
sealed interface UiState<out T> {
    data object Loading : UiState<Nothing>
    data class Success<T>(val data: T) : UiState<T>
    data class Error(val message: String) : UiState<Nothing>
}

/** Turns a Repository `Result` into a UiState (Success or Error). */
fun <T> Result<T>.toUiState(): UiState<T> = fold(
    onSuccess = { UiState.Success(it) },
    onFailure = { UiState.Error(it.message ?: "Unknown error") },
)

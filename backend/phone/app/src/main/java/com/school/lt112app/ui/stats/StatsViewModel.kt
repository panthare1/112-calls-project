package com.school.lt112app.ui.stats

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.school.lt112app.data.Filters
import com.school.lt112app.data.Lt112Repository
import com.school.lt112app.data.TypeCount
import com.school.lt112app.ui.UiState
import com.school.lt112app.ui.toUiState
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

/** Loads the "count per incident type" list for the Stats screen. */
class StatsViewModel(
    private val repository: Lt112Repository = Lt112Repository(),
) : ViewModel() {

    private val _state = MutableStateFlow<UiState<List<TypeCount>>>(UiState.Loading)
    val state: StateFlow<UiState<List<TypeCount>>> = _state.asStateFlow()

    /** True while a pull-to-refresh is running (the old list stays visible). */
    private val _refreshing = MutableStateFlow(false)
    val refreshing: StateFlow<Boolean> = _refreshing.asStateFlow()

    private var lastFilters: Filters? = null
    private var job: Job? = null

    /** Called by the screen whenever the filters change. */
    fun load(filters: Filters) {
        if (filters == lastFilters && _state.value is UiState.Success) return // already have it
        lastFilters = filters
        fetch(filters, showSpinner = true)
    }

    /** Pull-to-refresh / Retry: load the same filters again. */
    fun refresh() {
        val hasData = _state.value is UiState.Success
        // With data on screen: keep it and show the small pull-to-refresh spinner.
        // Without data (error): show the big loading spinner instead.
        if (hasData) _refreshing.value = true
        fetch(lastFilters ?: Filters(), showSpinner = !hasData)
    }

    private fun fetch(filters: Filters, showSpinner: Boolean) {
        job?.cancel() // forget an older request that is still running
        job = viewModelScope.launch {
            if (showSpinner) _state.value = UiState.Loading
            _state.value = repository.getStatsByType(filters).toUiState()
            _refreshing.value = false
        }
    }
}

package com.school.lt112app.ui.map

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.school.lt112app.data.BoundingBox
import com.school.lt112app.data.EventsResponse
import com.school.lt112app.data.Filters
import com.school.lt112app.data.Lt112Repository
import com.school.lt112app.ui.UiState
import com.school.lt112app.ui.toUiState
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

/**
 * Loads the events inside the visible part of the map.
 * It needs two things: where the map is looking (the bounding box)
 * and the current filters. When either changes, it loads again.
 */
class MapViewModel(
    private val repository: Lt112Repository = Lt112Repository(),
) : ViewModel() {

    companion object {
        /** Max markers per request - more would make the map slow. */
        const val EVENT_LIMIT = 500
    }

    private val _state = MutableStateFlow<UiState<EventsResponse>>(UiState.Loading)
    val state: StateFlow<UiState<EventsResponse>> = _state.asStateFlow()

    // Where the map camera is, so it stays put when you switch tabs and come back.
    // Starts on Vilnius.
    var centerLat = 54.69
        private set
    var centerLon = 25.28
        private set
    var zoom = 11.0
        private set

    private var box: BoundingBox? = null
    private var filters: Filters? = null
    private var job: Job? = null

    /** The user finished moving/zooming the map. */
    fun onBoundsChanged(newBox: BoundingBox, newCenterLat: Double, newCenterLon: Double, newZoom: Double) {
        centerLat = newCenterLat
        centerLon = newCenterLon
        zoom = newZoom
        if (newBox == box) return // nothing really changed
        box = newBox
        reload()
    }

    /** The user changed a filter. */
    fun onFiltersChanged(newFilters: Filters) {
        if (newFilters == filters) return
        filters = newFilters
        reload()
    }

    /** Load events for the current box + filters (also used by "Retry"). */
    fun reload() {
        val currentBox = box ?: return       // map not laid out yet
        val currentFilters = filters ?: return
        job?.cancel() // the map moved again: the old request is no longer needed
        job = viewModelScope.launch {
            _state.value = UiState.Loading
            _state.value = repository.getEvents(currentBox, currentFilters, EVENT_LIMIT).toUiState()
        }
    }
}

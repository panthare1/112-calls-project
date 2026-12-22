package com.school.lt112app.ui

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.school.lt112app.data.Filters
import com.school.lt112app.data.Lt112Repository
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

/**
 * Holds the filters (type, year, calls/unique) that BOTH the Stats and the
 * Map screen use. It is created once for the whole Activity, so changing a
 * filter on one screen also changes it on the other.
 *
 * It also loads the choices for the dropdowns (all types, all years).
 */
class FiltersViewModel(
    private val repository: Lt112Repository = Lt112Repository(),
) : ViewModel() {

    // "private val _x = MutableStateFlow" + "val x = _x.asStateFlow()" is the usual
    // pattern: only the ViewModel can change the value, the UI can only read it.
    private val _filters = MutableStateFlow(Filters())
    val filters: StateFlow<Filters> = _filters.asStateFlow()

    private val _types = MutableStateFlow<UiState<List<String>>>(UiState.Loading)
    val types: StateFlow<UiState<List<String>>> = _types.asStateFlow()

    private val _years = MutableStateFlow<UiState<List<Int>>>(UiState.Loading)
    val years: StateFlow<UiState<List<Int>>> = _years.asStateFlow()

    init {
        loadOptions()
    }

    /** Loads the dropdown choices. Called at start and again on "Retry". */
    fun loadOptions() {
        viewModelScope.launch {
            _years.value = UiState.Loading
            _years.value = repository.getYears().toUiState()
        }
        viewModelScope.launch {
            _types.value = UiState.Loading
            // Unfiltered stats = every type that exists in the data
            _types.value = repository.getStatsByType()
                .map { rows -> rows.mapNotNull { it.type } }
                .toUiState()
        }
    }

    fun setEventType(type: String?) = _filters.update { it.copy(eventType = type) }
    fun setYear(year: Int?) = _filters.update { it.copy(year = year) }
    fun setDedupe(dedupe: Boolean) = _filters.update { it.copy(dedupe = dedupe) }
}

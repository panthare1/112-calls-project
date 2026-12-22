package com.school.lt112app.ui.stats

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.pulltorefresh.PullToRefreshBox
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import com.school.lt112app.data.TypeCount
import com.school.lt112app.ui.ErrorMessage
import com.school.lt112app.ui.FiltersRow
import com.school.lt112app.ui.FiltersViewModel
import com.school.lt112app.ui.UNKNOWN_TYPE
import com.school.lt112app.ui.UiState
import com.school.lt112app.ui.formatCount

@OptIn(ExperimentalMaterial3Api::class) // PullToRefreshBox
@Composable
fun StatsScreen(
    filtersViewModel: FiltersViewModel,
    statsViewModel: StatsViewModel = viewModel(),
) {
    val filters by filtersViewModel.filters.collectAsStateWithLifecycle()
    val state by statsViewModel.state.collectAsStateWithLifecycle()
    val refreshing by statsViewModel.refreshing.collectAsStateWithLifecycle()
    val typesState by filtersViewModel.types.collectAsStateWithLifecycle()

    // Runs again every time the filters change -> reload the list.
    LaunchedEffect(filters) { statsViewModel.load(filters) }

    Column(Modifier.fillMaxSize()) {
        FiltersRow(filtersViewModel)
        HorizontalDivider()

        PullToRefreshBox(
            isRefreshing = refreshing,
            onRefresh = {
                statsViewModel.refresh()
                if (typesState is UiState.Error) filtersViewModel.loadOptions()
            },
            modifier = Modifier.fillMaxSize(),
        ) {
            when (val s = state) {
                is UiState.Loading -> Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
                    CircularProgressIndicator()
                }

                // verticalScroll so the pull-to-refresh gesture also works here
                is UiState.Error -> Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState())) {
                    ErrorMessage(
                        message = s.message,
                        onRetry = {
                            statsViewModel.refresh()
                            filtersViewModel.loadOptions()
                        },
                    )
                }

                is UiState.Success -> StatsList(rows = s.data, dedupe = filters.dedupe)
            }
        }
    }
}

/** The list of types, each with a bar as long as its share of the biggest count. */
@Composable
private fun StatsList(rows: List<TypeCount>, dedupe: Boolean) {
    if (rows.isEmpty()) {
        Column(Modifier.fillMaxSize().verticalScroll(rememberScrollState())) {
            Text("No data for these filters.", Modifier.padding(24.dp))
        }
        return
    }
    val max = rows.maxOf { it.count }.coerceAtLeast(1) // avoid dividing by 0
    val total = rows.sumOf { it.count }

    LazyColumn(Modifier.fillMaxSize()) {
        item {
            Text(
                text = "Total: ${formatCount(total)} " + if (dedupe) "unique incidents" else "calls",
                style = MaterialTheme.typography.titleMedium,
                modifier = Modifier.padding(horizontal = 16.dp, vertical = 12.dp),
            )
        }
        items(rows) { row ->
            StatsRow(row, fraction = row.count.toFloat() / max)
        }
    }
}

@Composable
private fun StatsRow(row: TypeCount, fraction: Float) {
    Column(
        Modifier
            .fillMaxWidth()
            .padding(horizontal = 16.dp, vertical = 6.dp),
        verticalArrangement = Arrangement.spacedBy(4.dp),
    ) {
        Row(Modifier.fillMaxWidth()) {
            Text(row.type ?: UNKNOWN_TYPE, Modifier.weight(1f), style = MaterialTheme.typography.bodyMedium)
            Text(formatCount(row.count), style = MaterialTheme.typography.bodyMedium)
        }
        // The bar: a coloured box whose width is `fraction` of the row width.
        Box(
            Modifier
                .fillMaxWidth(fraction.coerceIn(0.01f, 1f))
                .height(10.dp)
                .background(MaterialTheme.colorScheme.primary, RoundedCornerShape(4.dp)),
        )
    }
}

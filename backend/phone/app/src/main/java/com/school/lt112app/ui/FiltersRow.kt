package com.school.lt112app.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.ArrowDropDown
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.Icon
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.SegmentedButton
import androidx.compose.material3.SegmentedButtonDefaults
import androidx.compose.material3.SingleChoiceSegmentedButtonRow
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle

/**
 * The filter controls shown at the top of the Stats and Map screens:
 * [type dropdown] [year dropdown]
 * [ Calls | Unique incidents ]
 */
@Composable
fun FiltersRow(filtersViewModel: FiltersViewModel, modifier: Modifier = Modifier) {
    val filters by filtersViewModel.filters.collectAsStateWithLifecycle()
    val typesState by filtersViewModel.types.collectAsStateWithLifecycle()
    val yearsState by filtersViewModel.years.collectAsStateWithLifecycle()

    // If the choices haven't loaded (yet), the dropdowns just offer "All".
    val types = (typesState as? UiState.Success)?.data.orEmpty()
    val years = (yearsState as? UiState.Success)?.data.orEmpty()

    Column(modifier.padding(horizontal = 12.dp, vertical = 8.dp)) {
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Dropdown(
                label = filters.eventType ?: "All types",
                options = listOf<String?>(null) + types,
                optionText = { it ?: "All types" },
                onSelect = { filtersViewModel.setEventType(it) },
                modifier = Modifier.weight(2f),
            )
            Dropdown(
                label = filters.year?.toString() ?: "All years",
                options = listOf<Int?>(null) + years,
                optionText = { it?.toString() ?: "All years" },
                onSelect = { filtersViewModel.setYear(it) },
                modifier = Modifier.weight(1f),
            )
        }
        CountModeToggle(
            dedupe = filters.dedupe,
            onChange = { filtersViewModel.setDedupe(it) },
            modifier = Modifier
                .fillMaxWidth()
                .padding(top = 8.dp),
        )
    }
}

/** A button that opens a list of choices. Works for any type T (String?, Int?, ...). */
@Composable
private fun <T> Dropdown(
    label: String,
    options: List<T>,
    optionText: (T) -> String,
    onSelect: (T) -> Unit,
    modifier: Modifier = Modifier,
) {
    var expanded by remember { mutableStateOf(false) }
    Box(modifier) {
        OutlinedButton(onClick = { expanded = true }, modifier = Modifier.fillMaxWidth()) {
            Text(label, maxLines = 1, overflow = TextOverflow.Ellipsis, modifier = Modifier.weight(1f))
            Icon(Icons.Filled.ArrowDropDown, contentDescription = null)
        }
        DropdownMenu(expanded = expanded, onDismissRequest = { expanded = false }) {
            options.forEach { option ->
                DropdownMenuItem(
                    text = { Text(optionText(option)) },
                    onClick = {
                        onSelect(option)
                        expanded = false
                    },
                )
            }
        }
    }
}

/** Two-part switch: count all calls, or count unique incidents. */
@Composable
private fun CountModeToggle(dedupe: Boolean, onChange: (Boolean) -> Unit, modifier: Modifier = Modifier) {
    val labels = listOf("Calls", "Unique incidents")
    SingleChoiceSegmentedButtonRow(modifier) {
        labels.forEachIndexed { index, text ->
            SegmentedButton(
                selected = dedupe == (index == 1),
                onClick = { onChange(index == 1) },
                shape = SegmentedButtonDefaults.itemShape(index = index, count = labels.size),
            ) {
                Text(text)
            }
        }
    }
}

package com.school.lt112app.ui.about

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.tooling.preview.Preview
import androidx.compose.ui.unit.dp
import com.school.lt112app.data.ApiClient

/** Static text about the data. No ViewModel needed - nothing is loaded. */
@Composable
fun AboutScreen(apiUrl: String = ApiClient.baseUrl) {
    Column(
        modifier = Modifier
            .fillMaxSize()
            .verticalScroll(rememberScrollState())
            .padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Text("About the data", style = MaterialTheme.typography.headlineSmall)
        Text(
            "This app shows calls to Lithuania's 112 emergency number from " +
                "September 2021 to mid-2023. Each call has an approximate location, " +
                "an incident type (in Lithuanian, e.g. the higher-level type and a more " +
                "detailed subtype) and the year and month it happened.",
        )
        Text(
            "Dates are only available per month, not per day or hour, so the app " +
                "can't show the exact time of a call.",
        )

        Text("Calls vs. unique incidents", style = MaterialTheme.typography.titleMedium)
        Text(
            "Often several people call 112 about the same incident (for example, " +
                "a car crash seen by many drivers). \"Calls\" counts every single call. " +
                "\"Unique incidents\" merges the calls that belong to the same incident " +
                "and counts it once. On the map, a unique incident shows how many calls " +
                "it had.",
        )

        Text("Server", style = MaterialTheme.typography.titleMedium)
        Text("The app gets its data from:")
        Text(apiUrl, fontWeight = FontWeight.Bold)
        Text(
            "To change it, set lt112.apiUrl in local.properties or gradle.properties " +
                "and rebuild (see README.md).",
            style = MaterialTheme.typography.bodySmall,
        )

        Text("Map data © OpenStreetMap contributors", style = MaterialTheme.typography.bodySmall)
    }
}

@Preview(showBackground = true)
@Composable
private fun AboutPreview() {
    AboutScreen(apiUrl = "http://10.0.2.2:8000/")
}

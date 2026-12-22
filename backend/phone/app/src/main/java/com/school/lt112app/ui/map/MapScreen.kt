package com.school.lt112app.ui.map

import android.content.Context
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel
import com.school.lt112app.BuildConfig
import com.school.lt112app.data.BoundingBox
import com.school.lt112app.data.Event
import com.school.lt112app.ui.ErrorMessage
import com.school.lt112app.ui.FiltersRow
import com.school.lt112app.ui.FiltersViewModel
import com.school.lt112app.ui.UNKNOWN_TYPE
import com.school.lt112app.ui.UiState
import com.school.lt112app.ui.eventSnippet
import org.osmdroid.config.Configuration
import org.osmdroid.events.DelayedMapListener
import org.osmdroid.events.MapListener
import org.osmdroid.events.ScrollEvent
import org.osmdroid.events.ZoomEvent
import org.osmdroid.tileprovider.tilesource.TileSourceFactory
import org.osmdroid.util.GeoPoint
import org.osmdroid.views.MapView
import org.osmdroid.views.overlay.Marker
import java.io.File

@Composable
fun MapScreen(
    filtersViewModel: FiltersViewModel,
    mapViewModel: MapViewModel = viewModel(),
) {
    val filters by filtersViewModel.filters.collectAsStateWithLifecycle()
    val state by mapViewModel.state.collectAsStateWithLifecycle()

    // Filters changed -> load events again for the same map area.
    LaunchedEffect(filters) { mapViewModel.onFiltersChanged(filters) }

    Column(Modifier.fillMaxSize()) {
        FiltersRow(filtersViewModel)
        HorizontalDivider()

        Box(Modifier.fillMaxSize()) {
            OsmMap(mapViewModel = mapViewModel, events = (state as? UiState.Success)?.data?.data)

            // Small status overlays on top of the map
            Column(
                Modifier
                    .align(Alignment.TopCenter)
                    .fillMaxWidth(),
            ) {
                when (val s = state) {
                    is UiState.Loading -> LinearProgressIndicator(Modifier.fillMaxWidth())
                    is UiState.Error -> Card(Modifier.padding(8.dp)) {
                        ErrorMessage(message = s.message, onRetry = { mapViewModel.reload() })
                    }
                    is UiState.Success -> {
                        val text = if (s.data.truncated) {
                            "Showing the first ${s.data.count} — limit reached, zoom in to see all"
                        } else {
                            "${s.data.count} shown"
                        }
                        Card(
                            modifier = Modifier
                                .padding(8.dp)
                                .align(Alignment.CenterHorizontally),
                            colors = if (s.data.truncated) {
                                CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.tertiaryContainer)
                            } else {
                                CardDefaults.cardColors()
                            },
                        ) {
                            Text(text, Modifier.padding(horizontal = 12.dp, vertical = 6.dp))
                        }
                    }
                }
            }
        }
    }
}

/**
 * The OpenStreetMap view. osmdroid is an "old" Android View (not Compose),
 * so we wrap it in AndroidView.
 *
 * @param events markers to show; `null` while loading (the old markers stay).
 */
@Composable
private fun OsmMap(mapViewModel: MapViewModel, events: List<Event>?) {
    val context = LocalContext.current

    // Create the MapView only once (remember), not on every recomposition.
    val mapView = remember {
        setUpOsmdroid(context)
        MapView(context).apply {
            setTileSource(TileSourceFactory.MAPNIK) // standard OpenStreetMap tiles
            setMultiTouchControls(true)             // pinch to zoom
            controller.setZoom(mapViewModel.zoom)
            controller.setCenter(GeoPoint(mapViewModel.centerLat, mapViewModel.centerLon))

            // Tell the ViewModel which area is visible.
            val reportBounds = {
                val bb = boundingBox
                mapViewModel.onBoundsChanged(
                    BoundingBox(
                        minLat = bb.latSouth, maxLat = bb.latNorth,
                        minLon = bb.lonWest, maxLon = bb.lonEast,
                    ),
                    newCenterLat = mapCenter.latitude,
                    newCenterLon = mapCenter.longitude,
                    newZoom = zoomLevelDouble,
                )
            }

            // First load: as soon as the map knows its size.
            addOnFirstLayoutListener { _, _, _, _, _ -> reportBounds() }

            // Later loads: DelayedMapListener waits until the map has stopped
            // moving for 300 ms ("debounce"), so we don't flood the server.
            addMapListener(
                DelayedMapListener(
                    object : MapListener {
                        override fun onScroll(event: ScrollEvent?): Boolean {
                            reportBounds(); return false
                        }

                        override fun onZoom(event: ZoomEvent?): Boolean {
                            reportBounds(); return false
                        }
                    },
                    300,
                ),
            )
        }
    }

    // The map must be told when the app is paused/resumed, and cleaned up at the end.
    val lifecycleOwner = LocalLifecycleOwner.current
    DisposableEffect(lifecycleOwner) {
        val observer = LifecycleEventObserver { _, event ->
            when (event) {
                Lifecycle.Event.ON_RESUME -> mapView.onResume()
                Lifecycle.Event.ON_PAUSE -> mapView.onPause()
                else -> Unit
            }
        }
        lifecycleOwner.lifecycle.addObserver(observer)
        onDispose {
            lifecycleOwner.lifecycle.removeObserver(observer)
            mapView.onDetach()
        }
    }

    AndroidView(
        factory = { mapView },
        modifier = Modifier.fillMaxSize(),
        // `update` runs again whenever `events` changes.
        update = { map ->
            if (events != null) showMarkers(map, events)
        },
    )
}

/** Replaces all markers on the map with one marker per event. */
private fun showMarkers(map: MapView, events: List<Event>) {
    map.overlays.removeAll { it is Marker }
    for (event in events) {
        val marker = Marker(map).apply {
            position = GeoPoint(event.latitude, event.longitude)
            setAnchor(Marker.ANCHOR_CENTER, Marker.ANCHOR_BOTTOM)
            title = event.type ?: UNKNOWN_TYPE
            snippet = eventSnippet(event)
        }
        map.overlays.add(marker)
    }
    map.invalidate() // redraw
}

/**
 * osmdroid settings. Must run before the first MapView is created.
 * OpenStreetMap's tile usage policy requires a user agent that identifies
 * the app, so we use our package name (com.school.lt112app).
 */
private fun setUpOsmdroid(context: Context) {
    val config = Configuration.getInstance()
    config.load(context, context.getSharedPreferences("osmdroid", Context.MODE_PRIVATE))
    config.userAgentValue = BuildConfig.APPLICATION_ID
    // Keep the map tile cache inside the app's own folders (no storage permission needed)
    config.osmdroidBasePath = File(context.filesDir, "osmdroid")
    config.osmdroidTileCache = File(context.cacheDir, "osmdroid-tiles")
}

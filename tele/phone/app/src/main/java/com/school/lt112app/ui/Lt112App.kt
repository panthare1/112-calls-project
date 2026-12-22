package com.school.lt112app.ui

import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.List
import androidx.compose.material.icons.filled.Info
import androidx.compose.material.icons.filled.Place
import androidx.compose.material3.Icon
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.navigation.NavGraph.Companion.findStartDestination
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.currentBackStackEntryAsState
import androidx.navigation.compose.rememberNavController
import com.school.lt112app.ui.about.AboutScreen
import com.school.lt112app.ui.map.MapScreen
import com.school.lt112app.ui.stats.StatsScreen

/** The three tabs of the bottom bar. `route` is the name used by navigation. */
private enum class Tab(val route: String, val label: String, val icon: ImageVector) {
    Stats("stats", "Stats", Icons.AutoMirrored.Filled.List),
    Map("map", "Map", Icons.Filled.Place),
    About("about", "About", Icons.Filled.Info),
}

/** The whole app: a bottom bar with tabs, and the screen of the selected tab above it. */
@Composable
fun Lt112App() {
    val navController = rememberNavController()

    // Created here (outside NavHost) so it belongs to the Activity and is
    // shared by the Stats and Map screens.
    val filtersViewModel: FiltersViewModel = viewModel()

    Scaffold(
        bottomBar = {
            val backStackEntry by navController.currentBackStackEntryAsState()
            val currentRoute = backStackEntry?.destination?.route
            NavigationBar {
                Tab.entries.forEach { tab ->
                    NavigationBarItem(
                        selected = currentRoute == tab.route,
                        onClick = {
                            navController.navigate(tab.route) {
                                // Standard bottom-bar behaviour: don't stack up screens,
                                // and remember each tab's state when switching.
                                popUpTo(navController.graph.findStartDestination().id) { saveState = true }
                                launchSingleTop = true
                                restoreState = true
                            }
                        },
                        icon = { Icon(tab.icon, contentDescription = null) },
                        label = { Text(tab.label) },
                    )
                }
            }
        },
    ) { innerPadding ->
        NavHost(
            navController = navController,
            startDestination = Tab.Stats.route,
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding),
        ) {
            composable(Tab.Stats.route) { StatsScreen(filtersViewModel) }
            composable(Tab.Map.route) { MapScreen(filtersViewModel) }
            composable(Tab.About.route) { AboutScreen() }
        }
    }
}

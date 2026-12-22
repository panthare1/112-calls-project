package com.school.lt112app

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import com.school.lt112app.ui.Lt112App
import com.school.lt112app.ui.theme.LT112AppTheme

/**
 * The app's only Activity. It just shows the Compose UI (see ui/Lt112App.kt).
 *
 * Code map:
 *  - data/  : talking to the backend (DTOs, Retrofit API, Repository)
 *  - ui/    : screens (stats/, map/, about/), ViewModels, shared filters
 */
class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent {
            LT112AppTheme {
                Lt112App()
            }
        }
    }
}

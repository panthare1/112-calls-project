import java.util.Properties

plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.compose)
    // Generates JSON (de)serializers for classes marked @Serializable
    alias(libs.plugins.kotlin.serialization)
}

// ---------------------------------------------------------------------------
// Which backend server should the app talk to?
//
// Default (debug): http://10.0.2.2:8000/  -> "10.0.2.2" is how the Android
// EMULATOR reaches the PC it runs on.
//
// For a real phone, set the PC's LAN IP in phone/local.properties or
// phone/gradle.properties (or ~/.gradle/gradle.properties), e.g.:
//     lt112.apiUrl=http://192.168.1.23:8000/
// Then rebuild the app. See README.md.
// ---------------------------------------------------------------------------
val localProperties = Properties().apply {
    val file = rootProject.file("local.properties")
    if (file.exists()) file.inputStream().use { load(it) }
}

fun configValue(name: String): String? =
    (findProperty(name) as String?) ?: localProperties.getProperty(name)

// Retrofit needs the base URL to end with "/"
fun withSlash(url: String) = if (url.endsWith("/")) url else "$url/"

val debugApiUrl = withSlash(configValue("lt112.apiUrl") ?: "http://10.0.2.2:8000/")

// Release builds only allow HTTPS (cleartext http:// is blocked), so a real
// deployed server with HTTPS is needed. This is just a placeholder.
val releaseApiUrl = withSlash(configValue("lt112.releaseApiUrl") ?: "https://example.invalid/")

android {
    namespace = "com.school.lt112app"
    compileSdk {
        version = release(36) {
            minorApiLevel = 1
        }
    }

    defaultConfig {
        applicationId = "com.school.lt112app"
        minSdk = 24
        targetSdk = 36
        versionCode = 1
        versionName = "1.0"

        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
    }

    buildTypes {
        debug {
            // Available in Kotlin code as BuildConfig.API_BASE_URL
            buildConfigField("String", "API_BASE_URL", "\"$debugApiUrl\"")
        }
        release {
            buildConfigField("String", "API_BASE_URL", "\"$releaseApiUrl\"")
            optimization {
                enable = false
            }
        }
    }
    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_11
        targetCompatibility = JavaVersion.VERSION_11
    }
    buildFeatures {
        compose = true
        buildConfig = true // generates the BuildConfig class (API_BASE_URL, APPLICATION_ID, ...)
    }
}

dependencies {
    implementation(platform(libs.androidx.compose.bom))
    implementation(libs.androidx.activity.compose)
    implementation(libs.androidx.compose.material3)
    implementation(libs.androidx.compose.material.icons.core)
    implementation(libs.androidx.compose.ui)
    implementation(libs.androidx.compose.ui.graphics)
    implementation(libs.androidx.compose.ui.tooling.preview)
    implementation(libs.androidx.core.ktx)
    implementation(libs.androidx.lifecycle.runtime.ktx)
    implementation(libs.androidx.lifecycle.runtime.compose)
    implementation(libs.androidx.lifecycle.viewmodel.compose)
    implementation(libs.androidx.navigation.compose)

    // Networking + JSON
    implementation(libs.retrofit)
    implementation(libs.retrofit.kotlinx.serialization)
    implementation(libs.okhttp)
    implementation(libs.kotlinx.serialization.json)

    // OpenStreetMap
    implementation(libs.osmdroid.android)

    testImplementation(libs.junit)
    androidTestImplementation(platform(libs.androidx.compose.bom))
    androidTestImplementation(libs.androidx.compose.ui.test.junit4)
    androidTestImplementation(libs.androidx.espresso.core)
    androidTestImplementation(libs.androidx.junit)
    debugImplementation(libs.androidx.compose.ui.test.manifest)
    debugImplementation(libs.androidx.compose.ui.tooling)
}

# LT112 phone app

An Android companion app for the Lithuania 112 emergency-call data project.
It talks to the FastAPI backend (`tele/server.py`) and has three tabs:

- **Stats** – number of calls per incident type, with bars. Filters: type, year,
  and *Calls* vs *Unique incidents*. Pull down to refresh.
- **Map** – OpenStreetMap centred on Vilnius. After you stop moving/zooming, the app
  loads up to 500 events for the visible area (with the same filters) and shows
  them as markers. Tap a marker for details. If there are more than 500, it says
  "limit reached – zoom in".
- **About** – what the data means and which server the app uses.

Built with Kotlin, Jetpack Compose, Retrofit + kotlinx.serialization, osmdroid.

## 1. Start the backend on your PC

From the `tele` folder (where `server.py` is):

```bash
# Emulator only (listens on this PC only):
uvicorn server:app --reload

# Real phone (listens on your Wi-Fi network too):
uvicorn server:app --host 0.0.0.0 --reload
```

Check it works: open http://localhost:8000/years in a browser on the PC.

## 2a. Run on the Android emulator

Nothing to configure. The app uses `http://10.0.2.2:8000/` by default –
`10.0.2.2` is the special address the emulator uses for "the PC I'm running on".

Open the `tele/phone` folder in Android Studio and press **Run**.

## 2b. Run on a real phone

1. Phone and PC must be on the **same Wi-Fi**.
2. Find the PC's LAN IP: run `ipconfig` in a terminal and look for
   "IPv4 Address", e.g. `192.168.1.23`.
3. Start uvicorn with `--host 0.0.0.0` (see step 1). If Windows asks about the
   firewall, allow access on **private networks**.
4. Tell the app the address: add this line to `tele/phone/local.properties`
   (or `tele/phone/gradle.properties`, or your user-wide
   `C:\Users\<you>\.gradle\gradle.properties`):

   ```properties
   lt112.apiUrl=http://192.168.1.23:8000/
   ```

5. Rebuild and run the app (the address is baked in at build time; the About tab
   shows which address the app is using).

Tip: in Android Studio, after changing the property use
**File > Sync Project with Gradle Files** before running.

Alternative with a USB cable: run `adb reverse tcp:8000 tcp:8000` and set
`lt112.apiUrl=http://localhost:8000/`.

## Command line build / tests (Windows)

From `tele/phone` (needs a JDK – Android Studio's bundled one works):

```powershell
$env:JAVA_HOME = "C:\Program Files\Android\Android Studio\jbr"
.\gradlew.bat assembleDebug testDebugUnitTest
```

The APK ends up in `app/build/outputs/apk/debug/`.

## "Can't reach the server at …"

The app shows this when it can't connect. Check:

- Is uvicorn running? Does http://localhost:8000/years work on the PC?
- Real phone: did you use `--host 0.0.0.0`, the right IP, the same Wi-Fi, and
  allow it through the Windows firewall?
- Did you rebuild the app after changing `lt112.apiUrl`?

## Security notes

- Plain `http://` is only allowed in **debug** builds
  (`app/src/debug/res/xml/network_security_config.xml`). Release builds are
  HTTPS-only and use `lt112.releaseApiUrl` (an `https://` address).
- There are no API keys in this app. OpenStreetMap tiles need no key; the app
  identifies itself to the tile server with its package name, as OSM's tile
  usage policy requires.

## Code map

```
app/src/main/java/com/school/lt112app/
  MainActivity.kt          starts the Compose UI
  data/
    Dtos.kt                Kotlin classes matching the server's JSON
    Lt112Api.kt            the HTTP endpoints (Retrofit)
    ApiClient.kt           creates the HTTP client with the base URL
    Lt112Repository.kt     the screens' single data source + friendly errors
  ui/
    Lt112App.kt            bottom bar + navigation between tabs
    FiltersViewModel.kt    filters shared by Stats and Map
    FiltersRow.kt          the filter dropdowns and Calls/Unique toggle
    UiState.kt             Loading / Success / Error
    Format.kt              number + marker text formatting
    stats/  map/  about/   one folder per screen (screen + its ViewModel)
app/src/test/.../FormatAndParsingTest.kt   unit tests
```

To add a new backend endpoint (e.g. `/danger-zones`): add a DTO in `Dtos.kt`,
a function in `Lt112Api.kt`, and a function in `Lt112Repository.kt`.

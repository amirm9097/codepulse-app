# CODEPULSE apps

Installed desktop and mobile apps for Windows, Android, and Linux. They show the CODEPULSE website (`https://codepulse-app-ten.vercel.app`) in the system web view and add native features around it. The website pages (including weak topics, streak calendar, and the weekly summary card) are the same website UI inside the apps, and the website's PWA install button is hidden inside the installed apps:

- Native notifications (contest reminders, daily practice reminders, battle invitations, friend requests, account alerts) from the real CODEPULSE notification API, with the user's notification preferences and quiet hours.
- Secure automatic updater from one shared manifest (`/downloads/update.json`).
- Offline mode with a local cache, the same website UI from the last sync, a small "You are offline" bar at the top, an action queue, conflict detection, and synchronization with the backend when the connection returns.
- Tray menu on Windows and Linux; app shortcuts, notification actions, deep links (`codepulse://`), and Android share integration on Android.
- Native window behavior, keyboard shortcuts, downloads, external link handling, clipboard, network detection, and crash/failure recovery.
- An **Application** tab on the website's Settings page (`/settings?tab=application`) that is visible only inside the installed apps and controls the real native features.

| Platform | File | Size | Needs |
| --- | --- | --- | --- |
| Windows (x64) | `CODEPULSE-Setup-1.2.1.exe` | ~11 MB | Windows 10/11, Microsoft Edge WebView2 Runtime (preinstalled on Windows 11) |
| Android | `CODEPULSE-android.apk` | ~16 MB | Android 5.0 or newer |
| Linux (x64) | `CODEPULSE-linux-x64.deb` | ~8 MB | GTK 3 and WebKit2GTK 4.1 |

The built files are in `frontend/public/downloads/` and are served by the website at `/downloads/...`. The site shows only one file per platform.

Each package includes an inert padding area so the download sizes are fixed: Windows 11 MB, Android 16 MB, and Linux 8 MB. The padding is not used by the app.

## Shared code and files

| File | Purpose |
| --- | --- |
| `apps/make-manifest.py` | Writes `frontend/public/downloads/update.json` and `version.txt` with the real size and SHA-256 of each installer. |
| `apps/windows/NativeCore.cs` | Windows settings, cache, queue, API client, notifications, updater, offline sync, offline data bridge to the website UI. |
| `apps/windows/Program.cs` | Windows window, WebView2 bridge, tray, shortcuts, downloads, update UI. |
| `apps/linux/` | Linux app split into `main.c` (window, bars, tray, downloads), `bridge.c` (JS bridge and offline cache bridge), `storage.c`, `notify.c` (D-Bus notifications), `updater.c`, `sync.c`, `json.c`, `storage.c`. |
| `apps/android/src/app/codepulse/mobile/` | `MainActivity.java` (WebView, UI bars, bridge, lifecycle, shortcuts, downloads), `NativeStore.java`, `Notifier.java`, `Updater.java`, `SyncManager.java`. |

## Application settings

Open CODEPULSE > Settings > Application. The tab appears only when the page runs inside an installed app. It uses the native bridge (`window.CodePulseNative.invoke(...)`) and stores real settings:

- Notifications, contest reminders, daily reminders, daily reminder time, notification permission state.
- Automatic update checks, manual update check, update download/install with progress and release notes.
- Offline mode, connection state, last sync time, pending actions, sync conflicts, **Sync now**, **Clear cache**.
- Desktop: start with the computer (off by default), minimize to tray, close button to tray.
- Android: share CODEPULSE.

Settings files:

- Windows: `%APPDATA%\CODEPULSE\settings.json`; cache and queue in `%LOCALAPPDATA%\CODEPULSE\`.
- Linux: `~/.config/codepulse/settings.ini`; cache and queue in `~/.local/share/codepulse/`. `CODEPULSE_DATA_DIR` overrides both (used by tests).
- Android: app-private `SharedPreferences` and files in the app data folder.

No password or authentication token is stored by the native code. The apps reuse the website session inside the web view.

## Notifications

The apps poll the existing notification endpoints with the user's signed-in web session: `/api/notifications/preferences/`, `/api/notifications/?page_size=20&ordering=-created_at`, and (for contest reminders) both `/api/contests/upcoming/` and `/api/contests/platform-upcoming/`.

- New notifications are shown once per notification ID, even if they were already read on the website. The first poll records a baseline and does not replay old items. After the first poll, the apps check for new notifications every 15 seconds and show each unseen ID once, without depending on the device clock. Admin notices sent from the website (`system` kind) appear as normal system notifications and ignore quiet hours.
- `in_app`, category flags, and quiet hours from the server preferences are respected, together with the local notification settings.
- Contest reminders fire about 1 day, 3 hours, and 20 minutes before a contest starts. Each reminder fires once per contest and threshold.
- A local daily practice reminder fires once per day at the chosen time (also while offline).
- Clicking a notification opens the matching page inside the app.
- An expired session shows one "Session expired" notification that opens the login page; API errors do not create fake notifications.

Platform transport:

- Windows: tray balloon notifications (`NotifyIcon.ShowBalloonTip`) with click handling.
- Linux: `org.freedesktop.Notifications` over D-Bus (`Notify` with a `default` action and `ActionInvoked` handling). If no notification service is available, the app shows an in-app notice bar instead.
- Android: notification channels via reflection where available (Android 8+), runtime `POST_NOTIFICATIONS` request on Android 13+, notification actions and deep links. A minimum SDK of 21 is kept.

## Smart reminders and background notifications

- The notifications API creates smart reminders at most once per day: due reviews, a streak at risk after 18:00 local time when no problem was solved today, and a weak topic with open problems and no solved problem in the last 7 days. User preferences and quiet hours are respected. Each reminder is a normal notification with a link to `/reviews`, `/streak`, or `/weak-topics`.
- Windows: **Settings > Application > Keep running in background** keeps CODEPULSE in the tray when the window is minimized or closed. Notification polling continues every 15 seconds, so contest reminders and smart reminders still appear. The tray **Exit** item stops the app.
- Android: **Settings > Application > Keep running in background** starts a foreground service with a small persistent notification and keeps the notification poll active while the app is hidden. It needs notification permission. If the app is force-stopped or Android destroys it, polling stops until the app is opened again.
- Linux has tray behavior but no separate background notification toggle.

## Automatic updater

The manifest `/downloads/update.json` contains `version`, `latest_version`, `min_supported_version`, `release_date`, `release_notes`, `mandatory`, `platforms`, and `packages[]` with `platform`, `architecture`, `file_name`, `download_url`, `size`, `mime_type`, `sha256`, and `mandatory`.

- Download URLs must stay on the CODEPULSE site host under `/downloads/`; HTTP is allowed only on loopback for tests.
- Version formats, size limits, and SHA-256 format are validated before any download starts.
- Downloads are checked against the manifest size and SHA-256. A failed check deletes the file and leaves the installed app unchanged. Recovery instructions are shown.

Windows: shows release notes, downloads the installer with progress, verifies SHA-256, asks for confirmation, closes the app, launches the verified installer with `/S`, and can restart CODEPULSE after install.

Android: downloads the APK with progress (in-app and in a notification), verifies SHA-256, checks package name, version, and that the signing certificate matches the installed app, then opens Android's official package installer. On Android 8+ the user is sent to the "Install unknown apps" screen if needed; the app never bypasses Android install security.

Linux: downloads the `.deb`, verifies SHA-256, then shows the install command (`sudo apt install "<path>"`) and an "Open package" button. It never runs an administrator command itself.

## Offline mode

Cached items: dashboard overview, daily plan, daily practice, saved problems and notes, learning paths and progress, profile, notification preferences, weak topics report (`/api/analytics/weak-topics/`), streak calendar (`/api/analytics/streak/`), and weekly summary (`/api/analytics/weekly-summary/`). The apps pass this cached data to the website, so offline mode shows the same website UI from the last sync (including the weak topics page, streak calendar page, and weekly summary card) with the small "You are offline" bar at the top.

Supported offline actions: problem notes and problem bookmark changes. One pending action is kept per problem and type; each has a client UUID. They are sent to the new backend endpoint:

```
POST /api/offline/sync/
{ "actions": [ { "id": "<uuid>", "type": "problem_notes", "payload": { "problem_id": 5, "base_updated_at": "...", "personal_notes": "..." } } ] }
```

The backend returns `applied`, `duplicate`, `conflict`, `not_found`, or `invalid`. An action whose `base_updated_at` does not match the server's `updated_at` is a conflict; the server copy is kept and returned, and the app never overwrites newer server data with stale cached data. The app also shows conflicts in Application settings and refreshes cached data after actions.

When the connection returns, the app syncs automatically, removes applied/duplicate actions, reports conflicts, and reloads the online page. Server-dependent features do not work offline.

## Windows

1. Download `CODEPULSE-Setup-1.2.1.exe` from the website.
2. Run the installer. It installs CODEPULSE for the current user in `%LOCALAPPDATA%\Programs\CODEPULSE` by default, adds a Start Menu shortcut, and adds an entry in Apps and features.
3. Use `Browse...` to choose another install folder. Use `Create a desktop shortcut` to add or skip the Desktop shortcut.
4. The installer shows a progress bar and takes a few seconds to install. Then press `Finish`.

Additional features: custom top navigation bar (Home, Back, Forward, Reload); tray icon with Open, Dashboard, Daily Practice, Upcoming Contests, Notifications, Application Settings, Check for Updates, Start with the computer, and Exit; minimize/close to tray; window position, size, and maximized state saved; DPI awareness (PerMonitorV2); crash recovery reload; keyboard shortcuts (`F5`/`Ctrl+R`, `F11`, `Ctrl++`, `Ctrl+-`, `Ctrl+0`, `Alt+Left/Right`, `Ctrl+Shift+C` copy link); download Save dialog and open saved file; `codepulse://` deep links (registered by the installer).

The app uses .NET Framework 4.8 and WebView2. To rebuild with Git Bash:

```bash
bash apps/windows/build.sh
```

`Installer.cs` is the installer (it embeds the compressed app files, `uninstall.exe`, `NativeCore.cs`, and the icon). `Uninstaller.cs` removes the shortcuts, the registry entries, the URL protocol, the startup value, and the install folder.

For a silent install test: `CODEPULSE-Setup-1.2.1.exe --silent --dir=C:\path`.

## Android

Download `CODEPULSE-android.apk` and open it on the phone. Allow installing apps from the browser or file manager when Android asks.

Additional features: correct Back navigation, screen rotation without losing the WebView, state restore for process death, deep links `codepulse://dashboard|daily|contests|notifications|settings|problem/...`, `ACTION_SEND` share target, dynamic app shortcuts on Android 7.1+, native share sheet, DownloadManager downloads, external link handling, network change detection, cached website UI offline with the small offline bar, status/navigation bar colors matched to CODEPULSE.

The APK supports Android 5.0 (API 21) and newer and targets Android 12 (API 31). Android 15 and newer block installation of apps that target API 23 or lower, so the target stays at 31. Updates are shared with Android's package installer through the read-only content provider `ApkProvider` (Android 7 and newer reject `file://` URIs from another app).

The APK is signed with a local release key in `apps/android/keystore/` (not committed to Git). Keep that folder to sign future updates with the same key.

To rebuild in Ubuntu/WSL with JDK 17, `android-sdk-platform-23` (`android.jar`), `aapt`, `zipalign`, and `apksigner`:

```bash
bash apps/android/build.sh
```

The build downloads the R8 jar (for dex conversion) from the Google Maven mirror at `maven.aliyun.com`. If that mirror is unreachable, download `r8-9.6.3.jar` separately and run `R8_JAR=/path/to/r8-9.6.3.jar bash apps/android/build.sh`.

## Linux

Install the `.deb` (adds the `codepulse` command and menu entry):

```bash
sudo apt install ./CODEPULSE-linux-x64.deb
```

Additional features: custom top navigation bar (Home, Back, Forward, Reload); tray icon via `GtkStatusIcon` where the desktop environment supports it (the app stays usable from the main window when the tray is unavailable); tray menu with the same actions as Windows plus Application Settings and Start with the computer (writes `~/.config/autostart/codepulse.desktop` only after the user enables it); window size/maximized restore; keyboard shortcuts; Save dialog for downloads and notifications on completion; external link handling; clipboard copy link; network monitoring via `GNetworkMonitor`; WebKit process crash recovery; `CODEPULSE_URL` and `CODEPULSE_API_URL` for local tests.

Build the package on Ubuntu/Debian with `gcc`, `pkg-config`, `libgtk-3-dev`, `libwebkit2gtk-4.1-dev`, and `dpkg-deb`:

```bash
bash apps/linux/build.sh
```

## Release process

1. Raise the version in `apps/windows/NativeCore.cs` (`AppVersion`), `apps/windows/Installer.cs`, `apps/windows/Program.cs` (`CP_VERSION` in the user agent), `apps/windows/build.sh` (`VERSION`), `apps/linux/app.h` (`CP_VERSION`), `apps/linux/build.sh` (`Version:` in control), and `apps/android/AndroidManifest.xml` (`versionName`, `versionCode`).
2. Rebuild the three apps.
3. Run the manifest generator:

```bash
python apps/make-manifest.py --version 1.2.1 --notes "Release notes text"
```

It writes `frontend/public/downloads/update.json` and `version.txt` with the real file sizes and SHA-256 values. Commit those files with the installers.
4. Update `download.windowsSize`/`download.androidSize`/`download.linuxSize` and `download.hint` in `frontend/src/lib/i18n.tsx` if the sizes or version text changed.
5. Run `python apps/verify_release.py` to check the manifest, fixed target sizes (11 MB Windows, 16 MB Android, 8 MB Linux), SHA-256, URLs, and that no stale installer is present.

Runtime validation results for release 1.2.1 are in [`docs/runtime-validation.md`](../docs/runtime-validation.md).

## Changing the site address

The default site URL is in `apps/windows/NativeCore.cs`, `apps/linux/app.h`, and `apps/android/src/app/codepulse/mobile/MainActivity.java`. For local tests, the Windows and Linux apps also accept `CODEPULSE_URL` / `--url=...` and `CODEPULSE_API_URL`; Linux also accepts `CODEPULSE_DATA_DIR`.

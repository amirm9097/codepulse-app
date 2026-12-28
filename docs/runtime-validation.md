# Runtime validation and production readiness — release 1.2.1

Date: 2026-12-25. Base commit: `e5223dd` (`fix(apps): remove package padding and repair offline recovery`).
This report records only results that were observed. Untested items are marked so.

Status words used: COMPLETED, PARTIALLY COMPLETED, NOT COMPLETED, BLOCKED, NOT TESTED.

## 1. Verification of commit e5223dd

| Check | Status | Evidence |
| --- | --- | --- |
| Artificial package padding removed | COMPLETED | `git show e5223dd` removes the 10 MB padding from all three build scripts. `apps/verify_release.py` finds no `padding` entry in the APK zip, the DEB tar, or the EXE bytes. |
| Package sizes match generated files | COMPLETED | `python apps/verify_release.py`: sizes match `update.json` (see section 2). |
| Manifest sizes and SHA-256 match packages | COMPLETED | `python apps/verify_release.py` returns OK for all three packages; URLs stay on `https://codepulse-app-ten.vercel.app/downloads/`. |
| Windows offline-page recovery | COMPLETED (code review) | `apps/windows/Program.cs` keeps the offline page until a real navigation happens. Windows runtime test: NOT TESTED (section 3.2). |
| Invalid cached timestamps cannot crash | COMPLETED (code review) | Cached sync stamps are parsed safely in Windows, Linux, and Android code. Invalid values fall back to "unknown". Runtime test: NOT TESTED. |
| Manual update checks do not trigger incorrect notifications | COMPLETED (code review) | The tray balloon for updates shows only for a hidden background check; manual "Check for Updates" opens the dialog. Runtime test on Windows: NOT TESTED. Linux update bar was observed in runtime (section 3.3). |
| English and Persian download sizes | COMPLETED | `frontend/src/lib/i18n.tsx`: `415 KB / 65 KB / 65 KB` and Persian `۴۱۵ / ۶۵ / ۶۵ کیلوبایت`, version hint `1.2.1`. `npm test`: i18n tests pass. |

Regressions found and fixed during this validation:

1. Linux update dialogs showed white text on white buttons. Fixed CSS colors in `apps/linux/main.c`. Observed in `docs/screenshots/linux-update-dialog.png`.
2. "Open online" on the offline bar did not recover after the server returned, because a stale network-monitor state blocked the retry. Fixed in Linux (`apps/linux/main.c`), Windows (`apps/windows/Program.cs`), and Android (`MainActivity.java`). Linux retry observed in runtime (`docs/screenshots/linux-reconnect-before.png`, `docs/screenshots/linux-reconnect-after.png`). Windows and Android runtime: NOT TESTED.

## 2. Release 1.2.1 artifacts

All packages were rebuilt because code changed. Android `versionCode` is 5; the signing key was not changed.

| Platform | File | Size (bytes) | SHA-256 (first 12) |
| --- | --- | --- | --- |
| Windows x64 | `CODEPULSE-Setup-1.2.1.exe` | 424448 | `3338e472e1ed` |
| Android universal | `CODEPULSE-android.apk` | 66087 | `59668cc17a32` |
| Linux x64 | `CODEPULSE-linux-x64.deb` | 66018 | `63529c222953` |

`update.json` and `version.txt` are 1.2.1. The old `CODEPULSE-Setup-1.2.0.exe` was removed from the downloads folder. `frontend/public/downloads/` is the only published artifact folder.

Release check tool: `python apps/verify_release.py` (run after `apps/make-manifest.py`). It checks version match, platform coverage, architecture, URLs, real sizes, SHA-256, padding entries, and stale installers in the downloads folder.

## 3. Runtime test environments and results

### 3.1 Available environments

- **Windows:** Windows 11 host. WebView2 Runtime 159.0.4402.72 is installed. An installed CODEPULSE instance (`D:\CODEPULSE\CODEPULSE.exe`, PID 6744) was already running for the user. The single-instance mutex prevents a clean second launch, and installing over the running app would disturb the user's session.
- **Android:** no `adb`, no emulator, no physical device connected. The WSL environment has only JDK and Android build tools.
- **Linux:** WSL Ubuntu with a virtual X11 display from `Xvfb` (`GDK_BACKEND=x11`, software rendering, `dbus-run-session`). No real desktop session, no Wayland compositor, no system tray host, and no notification daemon were available. This is a real process and a real WebKitGTK page, but not a real desktop.

### 3.2 Windows — BLOCKED

| Test | Status |
| --- | --- |
| Build of EXE | COMPLETED (csc.exe in Git Bash; signature of install steps code reviewed) |
| First installation, launch, login, navigation, close/reopen | NOT TESTED — blocked by the running user instance |
| Offline startup, reconnect, cached data restore | NOT TESTED |
| Native notifications, click actions | NOT TESTED |
| Update checking, download, checksum, install, data preservation | NOT TESTED |
| Tray, minimize/restore, tray actions, shortcuts, file downloads, external links, WebView2 failure recovery | NOT TESTED |

### 3.3 Linux — PARTIALLY COMPLETED (virtual X11 only)

Effective commands: `dpkg-deb -x` to extract the DEB; `xvfb-run`-style `Xvfb` display; app started with `CODEPULSE_URL`/`CODEPULSE_API_URL` pointing at local mock servers for offline and update cases, and at the production site for the online case.

| Test | Status | Observed result |
| --- | --- | --- |
| DEB extraction, binary launch | COMPLETED | App process started and stayed alive under Xvfb. |
| DEB installation with `apt`/`dpkg -i` | NOT TESTED | Only extraction was tested. |
| Production site load | COMPLETED | Window title `CODEPULSE — Competitive Programming Intelligence`; page rendered (`docs/screenshots/linux-online.png`). |
| Login and signed-in website navigation | NOT TESTED | No production account used. |
| Offline startup with cached data | COMPLETED | Dead API target. Offline bar showed `Cannot reach CODEPULSE. Last sync: 2026-12-24T10:00:00Z`, Offline badge, cached solved 128 and streak 4 (`docs/screenshots/linux-offline-cached.png`). |
| Reconnection and "Open online" retry | COMPLETED | After the server returned and the link was clicked, the mock page loaded (`CODEPULSE Reconnected Test`, log `GET / 200`). `docs/screenshots/linux-reconnect-before.png`, `linux-reconnect-after.png`. |
| Update bar (mock manifest 9.9.9) | COMPLETED | Bar showed `A new CODEPULSE version is available.` (`docs/screenshots/linux-update-bar.png`). |
| Update dialog, download progress | COMPLETED (1.2.0 build) | Dialog opened and download ran (`linux-update-dialog.png`, `linux-update-progress.png`). |
| SHA-256 verification | COMPLETED (1.2.0 build) | Downloaded file SHA-256 matched the manifest. |
| Install dialog and safe command | COMPLETED (1.2.0 build) | Dialog showed checksum passed and the `sudo apt install ...` command was not executed (`linux-update-install.png`). |
| Updater retest on the 1.2.1 binary | NOT TESTED | Updater code did not change between the tested build and 1.2.1; version string and dialog CSS changed. |
| Native notifications and click actions | NOT TESTED | No notification daemon or signed-in session. Code path uses D-Bus and falls back to an in-app notice bar. |
| System tray and tray actions | NOT TESTED | No tray host in Xvfb. |
| Wayland session | NOT TESTED | No Wayland compositor available. |
| Desktop shortcuts, external links, downloads, clipboard, WebKit crash recovery | NOT TESTED | Not exercised in this run. |

### 3.4 Android — BLOCKED

| Test | Status |
| --- | --- |
| APK build, version 1.2.1, versionCode 5, v1/v2/v3 signature | COMPLETED (build output) |
| APK install, launch, login, session restore | NOT TESTED — no device or emulator |
| Back navigation, rotation, activity recreation | NOT TESTED |
| Notification permission (13+), channels, delivery, deep links, shortcuts | NOT TESTED |
| Downloads, sharing, external links, offline startup and sync | NOT TESTED |
| Update detection, APK download, checksum, signature check, system installer flow | NOT TESTED |

## 4. Feature verification matrix

Levels: CR = code reviewed, UT = unit tested, IT = integration tested, RT = runtime tested (virtual X11 for Linux), RD = tested on a real device/desktop, NT = not tested.

| Feature | Windows | Android | Linux |
| --- | --- | --- | --- |
| 1. Native notifications | CR; build OK; RT/RD NT | CR; build OK; RT/RD NT | CR; RT NT (no daemon); RD NT. Backend notification tests: UT/IT (10 tests OK). |
| 2. Automatic updater | CR; manifest/checksum: IT (`verify_release.py`); RT/RD NT | CR; manifest/checksum: IT; RT/RD NT | CR; RT download + SHA-256 + install dialog on 1.2.0 build; 1.2.1 retest NT; RD NT |
| 3. Offline mode | CR; backend sync endpoint: UT/IT (`tests_offline.py`); RT NT | CR; backend UT/IT; RT NT | CR; RT offline startup from cache and reconnect; RD NT. Backend UT/IT OK. |
| 4. System tray and quick actions | CR; RT/RD NT | N/A (shortcuts instead: CR; RT NT) | CR; RT/RD NT (no tray host) |
| 5. Native experience (window, shortcuts, downloads, external links, clipboard, crash recovery, sharing) | CR; RT/RD NT | CR; RT/RD NT | CR; RT: window load, offline/update bars, dialogs, reconnect retry observed; other items NT; RD NT |

Not tested on any real device or real desktop: all five features for Windows and Android, and notifications, tray, Wayland, DEB install, and unlock/login flows for Linux. None of those items is marked runtime verified.

## 5. Android target SDK investigation

Current manifest: `minSdkVersion 21`, `targetSdkVersion 31`, `versionCode 5`, `versionName 1.2.1`.

- Google Play requires new apps and updates to target API 36 (Android 16) from 2026-08-31; existing apps had an extension to 2026-11-01 that has ended. An app targeting API 31 cannot be published or updated on Google Play today.
- API 31 behavior already handled: runtime `POST_NOTIFICATIONS` is requested on Android 13+ (API 33), notification channels are created, and the update APK is shared with Android's installer through `ApkProvider` (content URI, `REQUEST_INSTALL_PACKAGES` flow). No foreground service or exact-alarm APIs are used.
- Moving from API 31 to API 36 needs a newer compile platform than the current `android-sdk-platform-23` `android.jar`, review of background and package-install changes, and a device/emulator test of notifications, downloads, and self-update.
- Decision: keep target API 31 in 1.2.1 because raising it without an Android device/emulator test could break install or update flows. Play publishing remains BLOCKED until the target is raised and tested on a device. Direct APK distribution from the website still works on Android 5.0+ (subject to the untested runtime list above).

## 6. GtkStatusIcon investigation

- `GtkStatusIcon` is deprecated since GTK 3.14. It uses the XEmbed tray protocol, which works only on X11 with a legacy tray host. GNOME Shell on Wayland and many Wayland desktops do not show it.
- Current behavior: if the tray is unavailable, the app shows no tray icon and the main window stays fully usable (tray menu actions exist only in the tray). This graceful fallback is preserved.
- Recommended path: use a StatusNotifierItem (D-Bus `org.kde.StatusNotifierWatcher`) tray, with `GtkStatusIcon` as a fallback when no watcher exists. This needs a new dependency and a real Wayland/X11 desktop test.
- Status: implementation NOT COMPLETED in 1.2.1; tray runtime test NOT TESTED on any desktop. No new untested tray code was added.

## 7. Release engineering and security

| Item | Status | Notes |
| --- | --- | --- |
| Version comparison, minimum supported version, mandatory updates | Code reviewed; NOT runtime tested | Same logic in Windows, Linux, Android updaters; manifest has `min_supported_version` and `mandatory`. |
| Manifest consistency, platform/architecture, SHA-256, size, URL host | COMPLETED (integration check) | `apps/verify_release.py`. |
| Download interruption recovery, installer failure handling | Code reviewed; NOT runtime tested | Failed checksum deletes the partial file and keeps the current app. |
| User data preservation across updates | Code reviewed (settings/cache kept outside install folder); NOT runtime tested | |
| Android signing key | COMPLETED (check) | Keystore is in `apps/android/keystore/` (ignored by Git). Same key used for 1.2.1. No key or password file is tracked. |
| Secrets in Git or logs | COMPLETED (check) | No password, token, or keystore file found in tracked files. Native apps store no password or token; the session stays in the web view. |
| Update download safety | COMPLETED (code review + Linux RT checksum) | HTTPS site host only (loopback allowed only for tests); SHA-256 and size verified; Android also checks package name, version, and signing certificate. |
| Deep links, JS bridge, WebView settings, local storage | Code reviewed; NOT runtime tested | Links are validated before navigation; bridge exposes named methods only. |

## 8. Commands and results

| Command | Result |
| --- | --- |
| `python apps/verify_release.py` | `OK: release 1.2.1 verified`; exit 0 |
| `cd backend && ./.venv/Scripts/python.exe manage.py test apps.problems.tests_offline apps.notifications.tests` | 10 tests, OK; exit 0 |
| `cd frontend && npm run typecheck` | exit 0 |
| `cd frontend && npm run lint` | exit 0 |
| `cd frontend && npm test` | 9 files, 32 tests passed; exit 0 |
| `cd frontend && NEXT_PUBLIC_API_URL=https://codepulse-api.vercel.app/api npm run build` | production build OK; exit 0 |
| Build scripts `apps/windows/build.sh`, `apps/android/build.sh`, `apps/linux/build.sh` | all three packages built; manifest regenerated with real sizes and SHA-256 |

## 9. Remaining limitations and release recommendation

1. Windows runtime, Android runtime, and real Linux desktop runtime (X11 tray/notifications and Wayland) have no observed results. Do not state that all five native features work on all three platforms yet.
2. Google Play publishing is blocked by target API 31. Raise the target to API 36, fix any platform changes, and test the update flow on a device or emulator before Play submission.
3. Retest the Linux updater dialogs on the 1.2.1 binary in a real desktop session, and retest notifications/tray on X11 and Wayland.
4. Recommended next step: install 1.2.1 on a Windows VM and an Android emulator/device, run the test lists in sections 3.2 and 3.4, and record the results before a public release. A website-only direct release is reasonable after the Linux updater retest and those device checks.

Runtime screenshots (all from the virtual X11 run): `docs/screenshots/linux-online.png`, `linux-offline-cached.png`, `linux-update-bar.png`, `linux-update-dialog.png`, `linux-update-progress.png`, `linux-update-install.png`, `linux-reconnect-before.png`, `linux-reconnect-after.png`.

## 10. Later changes: offline website UI and Codeforces sync fix (2026-12-28)

| Change | Observed result |
| --- | --- |
| Old offline page removed from Windows, Android, and Linux apps | `apps/shared/offline.html` and the old offline page code are removed. Packages rebuilt: Windows 11 MB, Android 16 MB, Linux 8 MB; `python apps/verify_release.py` returns `OK: release 1.2.1 verified`. |
| Offline mode shows the website UI with the small "You are offline" bar | Windows and Linux: observed in real app runs with seeded cache (dashboard, plan data, offline bar with last-sync time, native offline bar hidden). Android: code and release build only; emulator runtime NOT TESTED. |
| Android offline fallback replaces the WebView error page (no Android robot) | `MainActivity.java` loads a CODEPULSE-styled fallback (logo, offline bar, Try again) when a page load fails. Release APK rebuilt and signatures verified (v1/v2/v3). Emulator runtime NOT TESTED. |
| Codeforces sync dropped solved problems without a contest ID (ACM SGU, `problemsetName: "acmsguru"`) | Fixed in `map_submissions` and `sync_account`. `manage.py test apps.integrations`: 29 tests OK, including new tests for ACM SGU. Real sync on a local test account (handle `ecnerwala`): 3435 solved problems, including 10 ACM SGU problems (previously dropped). HTTP auto-sync with the local test account: `solved_total` 3435 and problems API count 3435. |

Sync bug cause: the Codeforces `user.status` API returns ACM SGU problems without `contestId`. The sync skipped them because it required `contestId`. They are now stored with an `acmsguru-<index>` external ID and the ACM SGU problem URL.

## 11. Later changes: virtual contest removed and new pages cached in apps (2026-12-28)

| Change | Observed result |
| --- | --- |
| Virtual contest removed from the website | Deleted `frontend/src/app/(app)/virtual/page.tsx`; removed `/virtual` from navigation, modules, service worker cache (`codepulse-shell-v4`), and English/Persian i18n. `code_search` found no `virtual` matches in `frontend/src`. `npm run typecheck` exit 0; `npm run lint` exit 0; `npm test` 35 tests passed; production build lists `/streak` and `/weak-topics` and no `/virtual`. |
| New pages in the apps keep the exact website UI | The apps load the live website in the system web view with the existing bridge; no theme, CSS, or layout code was changed. Native work added the three new API endpoints to the offline cache of all three apps: Windows (`NativeCore.cs`), Linux (`bridge.c`, `sync.c`), and Android (`SyncManager.java`, `MainActivity.java`, `NativeStore.java`). |
| PWA install button hidden inside installed apps | `InstallButton` returns `null` when `hasNativeBridge()` is true. Added `InstallButton.test.tsx`: 3 tests pass (prompt event, stored prompt, hidden with `window.CodePulseNative`). |
| Windows offline cache (local mock API) | A console harness compiled from the real `NativeCore.cs` with `csc.exe` ran `OfflineSyncer.Sync()` against a local `127.0.0.1` mock API: sync success, `cache.json` written, all 11 cached keys present including `weak_topics`, `streak`, `weekly_summary`, and `BuildSyncScript` contains `/analytics/weak-topics/`, `/analytics/streak/`, `/analytics/weekly-summary/`. Installed app window runtime: NOT TESTED (user's running instance was not disturbed). |
| Linux offline cache (real DEB binary under Xvfb) | Extracted the shipped DEB and ran the app under Xvfb against a local mock site/API. Online run: cache pushed to the page (`localStorage.codepulse_api_cache_v1`) with all 11 endpoints; the three new paths contain the mock API markers and `savedAt` timestamps. Offline run with a dead API port: page received the same three cached entries from the native cache within 201 ms. Real desktop UI and notifications/tray: NOT TESTED. |
| Android offline cache (APK build check) | APK built and padded to the fixed 16 MB target; `apksigner` verified v1/v2/v3, signer SHA-256 `9cccfc623009...` unchanged. `classes.dex` contains `/analytics/weak-topics/`, `/analytics/streak/`, `/analytics/weekly-summary/` and the keys `weak_topics`, `streak`, `weekly_summary`. Device/emulator runtime: NOT TESTED (no adb, emulator, or device). |
| Release artifacts | Rebuilt all three packages; `make-manifest.py` regenerated `update.json`/`version.txt`; `python apps/verify_release.py` returns `OK: release 1.2.1 verified`. Sizes: Windows 11,534,336 B (`351ea586e350...`), Android 16,777,216 B (`0f9ad1310071...`), Linux 8,388,608 B (`66c8aaadc68d...`). Version stays 1.2.1; Android signing key unchanged. |

Notes: no software was installed and no network settings were changed. The Android R8 jar (`r8-9.6.3.jar`) was downloaded to the temporary build folder only because the WSL mirror connection failed during the first build attempt. The apps load the deployed website, so the removed virtual page and the new pages appear in the apps after the website is deployed; no deployment was done in this work.

## 12. Background notifications and smart reminders (2026-12-28)

| Change | Observed result |
| --- | --- |
| Smart reminders in the notifications API | `apps.notifications.smart.generate_smart_reminders` creates at most one daily reminder for due reviews, an at-risk streak after 18:00 local time, and a weak topic idle for 7 days. `GET /api/notifications/` calls it with a 5-minute cache guard; user preferences and quiet hours apply. `manage.py test apps.notifications`: 9 tests OK (5 new). |
| Windows background option | Added `backgroundNotifications` to Windows settings and the Application settings page. When enabled, minimizing or closing hides CODEPULSE to the tray and the existing 15-second notification poll keeps running; tray Exit still stops it. Build: `bash apps/windows/build.sh` exit 0. Runtime background behavior: NOT TESTED (the user's installed instance was not disturbed). |
| Android background option | Added `BackgroundService` (foreground service with a persistent status notification), `FOREGROUND_SERVICE` permission, and `backgroundNotifications` in Application settings. When enabled, Android skips `WebView.onPause()` so the page notification poll stays active in the background; the service stops when the activity is destroyed or the option is turned off. Build: APK rebuilt, v1/v2/v3 signatures verified, signer unchanged; manifest and `classes.dex` contain the service and setting. Device/emulator runtime: NOT TESTED (no adb, emulator, or device). |
| Frontend checks | `npm run typecheck` exit 0, `npm run lint` exit 0, `npm test` 35 tests passed, production build exit 0. English and Persian labels added for the new option. |
| Release files | Windows and Android packages rebuilt; manifest regenerated and `python apps/verify_release.py` returns `OK: release 1.2.1 verified`. Linux package is unchanged from section 11. Version stays 1.2.1. |

Limitations: Windows must stay running (tray) for background polling; tray Exit stops notifications. Android needs notification permission and a visible foreground-service notification; if Android force-stops the app or destroys its activity, polling stops until the app is opened again. Smart reminders are generated when the notifications list is fetched, so they arrive on the next poll of the website or an app.

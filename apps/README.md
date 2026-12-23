# CODEPULSE apps

Small web-wrapper apps for Windows, Android, and Linux. They load the online CODEPULSE site (`https://codepulse-app-ten.vercel.app`) in the system web view, so the app stays tiny and always shows the latest deployed version. Each app needs an internet connection.

| Platform | File | Size | Needs |
| --- | --- | --- | --- |
| Windows (x64) | `CODEPULSE-Setup-1.1.0.exe` | ~10.6 MB | Windows 10/11, Microsoft Edge WebView2 Runtime (preinstalled on Windows 11) |
| Android | `CODEPULSE-android.apk` | ~10.3 MB | Android 5.0 or newer |
| Linux (x64) | `CODEPULSE-linux-x64.deb` | ~10.3 MB | GTK 3 and WebKit2GTK 4.1 |

The built files are in `frontend/public/downloads/` and are served by the website at `/downloads/...`. The site shows only one file per platform.

Each package has about 10 MB of inert padding data to keep the package size at 10 MB or more. The padding has no function and the apps do not read it. The build scripts make it with random bytes, so it does not compress away.

## Windows

1. Download `CODEPULSE-Setup-1.1.0.exe` from the website.
2. Run the installer. It installs CODEPULSE for the current user in `%LOCALAPPDATA%\Programs\CODEPULSE` by default, adds a Start Menu shortcut, and adds an entry in Apps and features.
3. Use `Browse...` to choose another install folder. Use `Create a desktop shortcut` to add or skip the Desktop shortcut.
4. The installer shows a progress bar and takes a few seconds to install. Then press `Finish`.

The app uses the .NET Framework 4.8 that comes with Windows and the WebView2 runtime. The installer needs no admin rights. To rebuild on Windows with Git Bash and Python:

```bash
bash apps/windows/build.sh
```

`Installer.cs` is the installer (it embeds the compressed app files, `uninstall.exe`, and the icon). `Uninstaller.cs` removes the shortcuts, the registry entry, and the install folder.

For a silent install test: `CODEPULSE-Setup-1.1.0.exe --silent --dir=C:\path`.

## Android

Download `CODEPULSE-android.apk` and open it on the phone. Allow installing apps from the browser or file manager when Android asks.

The APK is signed with a local release key in `apps/android/keystore/` (not committed to Git). Keep that folder to sign future updates with the same key.

To rebuild in Ubuntu/WSL with JDK 17, `android-sdk-platform-23` (`android.jar`), `aapt`, `zipalign`, and `apksigner`:

```bash
bash apps/android/build.sh
```

The build downloads the R8 jar (for dex conversion) from the Google Maven mirror at `maven.aliyun.com`.

## Linux

Install the `.deb` (adds the `codepulse` command and menu entry):

```bash
sudo apt install ./CODEPULSE-linux-x64.deb
```

Build the package on Ubuntu/Debian with `gcc`, `pkg-config`, `libgtk-3-dev`, `libwebkit2gtk-4.1-dev`, and `dpkg-deb`:

```bash
bash apps/linux/build.sh
```

## Update check

The Windows and Linux apps check for updates once at startup. They read `/downloads/version.txt` from the site (`frontend/public/downloads/version.txt`). If that version is newer than the app version, a small bar shows the new version and links to the download section. If the check fails, the app starts normally.

To release a new version:

1. Raise the version in `apps/windows/Program.cs` (`AppVersion`), `apps/windows/Installer.cs` (`AppVersion`) and the build script `VERSION`, `apps/linux/codepulse.c` (`APP_VERSION`), `apps/linux/build.sh` (`Version:`), and `apps/android/AndroidManifest.xml` (`versionName`, `versionCode`).
2. Raise `frontend/public/downloads/version.txt` to the new version.
3. Rebuild the apps and update the file name, size, and version text in `frontend/src/components/DownloadSection.tsx` and `frontend/src/lib/i18n.tsx`.

The Android app does not check for updates.

## Changing the site address

The default site URL is in `apps/windows/Program.cs`, `apps/linux/codepulse.c`, and `apps/android/src/app/codepulse/mobile/MainActivity.java`. For local testing, the Windows and Linux apps also accept `CODEPULSE_URL` or `--url=http://127.0.0.1:3000`.

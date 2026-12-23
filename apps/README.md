# CODEPULSE apps

Small web-wrapper apps for Windows, Android, and Linux. They load the online CODEPULSE site (`https://codepulse-app-ten.vercel.app`) in the system web view, so the app stays tiny and always shows the latest deployed version. Each app needs an internet connection.

| Platform | File | Size | Needs |
| --- | --- | --- | --- |
| Windows (x64) | `CODEPULSE-windows-x64.zip` | ~271 KB | Windows 10/11, Microsoft Edge WebView2 Runtime (preinstalled on Windows 11) |
| Android | `CODEPULSE-android.apk` | ~21 KB | Android 5.0 or newer |
| Linux (x64) | `CODEPULSE-linux-x64.deb` | ~21 KB | GTK 3 and WebKit2GTK 4.1 |
| Linux (x64) | `CODEPULSE-linux-x64.tar.gz` | ~20 KB | GTK 3 and WebKit2GTK 4.1 |

The built files are in `frontend/public/downloads/` and are served by the website at `/downloads/...`.

## Windows

1. Download `CODEPULSE-windows-x64.zip` from the website.
2. Extract the ZIP and run `CODEPULSE.exe`.

The app uses the .NET Framework 4.8 that comes with Windows and the WebView2 runtime. To rebuild on Windows with Git Bash and Python:

```bash
bash apps/windows/build.sh
```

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

Or run the archive copy:

```bash
tar -xzf CODEPULSE-linux-x64.tar.gz
./codepulse
```

Build packages on Ubuntu/Debian with `gcc`, `pkg-config`, `libgtk-3-dev`, `libwebkit2gtk-4.1-dev`, and `dpkg-deb`:

```bash
bash apps/linux/build.sh
```

## Changing the site address

The default site URL is in `apps/windows/Program.cs`, `apps/linux/codepulse.c`, and `apps/android/src/app/codepulse/mobile/MainActivity.java`. For local testing, the Windows and Linux apps also accept `CODEPULSE_URL` or `--url=http://127.0.0.1:3000`.

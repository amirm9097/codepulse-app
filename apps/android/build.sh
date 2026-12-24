#!/usr/bin/env bash
# Build the minimal Android wrapper APK.
# Needs: JDK 17, Android SDK platform android-23 android.jar, aapt, zipalign, apksigner,
# and the R8 jar (downloaded automatically) for dex conversion.
# Output: frontend/public/downloads/CODEPULSE-android.apk
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
HERE="$ROOT/apps/android"
OUT="$ROOT/frontend/public/downloads"
BUILD="${TMPDIR:-/tmp}/codepulse-android-build"
ANDROID_JAR="${ANDROID_JAR:-/usr/lib/android-sdk/platforms/android-23/android.jar}"
AAPT="${AAPT:-aapt}"
ZIPALIGN="${ZIPALIGN:-zipalign}"
APKSIGNER="${APKSIGNER:-apksigner}"
R8_VERSION="9.6.3"
R8_JAR="${R8_JAR:-$BUILD/r8.jar}"
R8_URL="${R8_URL:-https://maven.aliyun.com/repository/google/com/android/tools/r8/$R8_VERSION/r8-$R8_VERSION.jar}"
KEYSTORE_DIR="$HERE/keystore"
KEYSTORE="$KEYSTORE_DIR/codepulse.keystore"
KEYPASS_FILE="$KEYSTORE_DIR/password.txt"

export PATH="/usr/lib/jvm/java-17-openjdk-amd64/bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"

rm -rf "$BUILD"
mkdir -p "$BUILD/classes" "$BUILD/dex" "$BUILD/assets" "$KEYSTORE_DIR" "$OUT"
# Inert padding so the APK is at least 10 MB.
python3 -c "import os, sys; open(sys.argv[1], 'wb').write(os.urandom(10800000))" "$BUILD/assets/padding.bin"
# Offline page shown when the device has no connection (shared template).
cp "$ROOT/apps/shared/offline.html" "$BUILD/assets/offline.html"
if [ -d "$HERE/assets" ]; then
  cp -r "$HERE/assets/." "$BUILD/assets/"
fi

if [ ! -f "$R8_JAR" ]; then
  curl -fsSL -o "$R8_JAR" "$R8_URL"
fi

mapfile -t SOURCES < <(find "$HERE/src" -name '*.java')
javac -source 8 -target 8 -Xlint:-options -classpath "$ANDROID_JAR" -d "$BUILD/classes" "${SOURCES[@]}"

mapfile -t CLASSES < <(find "$BUILD/classes" -name '*.class')
java -cp "$R8_JAR" com.android.tools.r8.D8 --release --min-api 21 --lib "$ANDROID_JAR" --output "$BUILD/dex" "${CLASSES[@]}"

"$AAPT" package -f -M "$HERE/AndroidManifest.xml" -S "$HERE/res" -A "$BUILD/assets" -I "$ANDROID_JAR" -F "$BUILD/unaligned.apk"
(cd "$BUILD/dex" && "$AAPT" add "$BUILD/unaligned.apk" classes.dex)
"$ZIPALIGN" -f 4 "$BUILD/unaligned.apk" "$BUILD/aligned.apk"

if [ ! -f "$KEYSTORE" ]; then
  if [ ! -f "$KEYPASS_FILE" ]; then
    python3 -c "import secrets; print(secrets.token_urlsafe(24))" > "$KEYPASS_FILE"
  fi
  keytool -genkeypair -keystore "$KEYSTORE" -alias codepulse -keyalg RSA -keysize 2048 \
    -validity 10000 -storepass "$(cat "$KEYPASS_FILE")" -keypass "$(cat "$KEYPASS_FILE")" \
    -dname "CN=CODEPULSE, O=CODEPULSE, C=IR" >/dev/null 2>&1
fi

PASS="$(cat "$KEYPASS_FILE")"
"$APKSIGNER" sign --ks "$KEYSTORE" --ks-key-alias codepulse \
  --ks-pass "pass:$PASS" --key-pass "pass:$PASS" --v4-signing-enabled false \
  --out "$OUT/CODEPULSE-android.apk" "$BUILD/aligned.apk"
"$APKSIGNER" verify --verbose "$OUT/CODEPULSE-android.apk"
ls -l "$OUT/CODEPULSE-android.apk"

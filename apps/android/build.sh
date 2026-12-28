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

if [ ! -f "$KEYSTORE" ]; then
  if [ ! -f "$KEYPASS_FILE" ]; then
    python3 -c "import secrets; print(secrets.token_urlsafe(24))" > "$KEYPASS_FILE"
  fi
  keytool -genkeypair -keystore "$KEYSTORE" -alias codepulse -keyalg RSA -keysize 2048 \
    -validity 10000 -storepass "$(cat "$KEYPASS_FILE")" -keypass "$(cat "$KEYPASS_FILE")" \
    -dname "CN=CODEPULSE, O=CODEPULSE, C=IR" >/dev/null 2>&1
fi

PASS="$(cat "$KEYPASS_FILE")"

build_apk() {
  rm -f "$BUILD/unaligned.apk" "$BUILD/aligned.apk" "$OUT/CODEPULSE-android.apk"
  head -c "$PAD_SIZE" /dev/urandom > "$BUILD/assets/cp_pack.dat"
  "$AAPT" package -f -M "$HERE/AndroidManifest.xml" -S "$HERE/res" -A "$BUILD/assets" -I "$ANDROID_JAR" -F "$BUILD/unaligned.apk"
  (cd "$BUILD/dex" && "$AAPT" add "$BUILD/unaligned.apk" classes.dex)
  "$ZIPALIGN" -f 4 "$BUILD/unaligned.apk" "$BUILD/aligned.apk"
  # The signer aligns entries to 4 KiB, so a ZIP comment fills the small remainder.
  python3 - "$BUILD/aligned.apk" "$COMMENT_SIZE" <<'PYEOF'
import struct, sys
path, size = sys.argv[1], int(sys.argv[2])
data = bytearray(open(path, "rb").read())
eocd = data.rfind(b"PK\x05\x06")
if eocd < 0 or len(data) - eocd < 22:
    sys.exit("aligned APK has no EOCD record")
old_len = struct.unpack_from("<H", data, eocd + 20)[0]
if old_len:
    del data[eocd + 22:eocd + 22 + old_len]
struct.pack_into("<H", data, eocd + 20, size)
if size:
    data.extend(b"\0" * size)
open(path, "wb").write(data)
PYEOF
  "$APKSIGNER" sign --ks "$KEYSTORE" --ks-key-alias codepulse \
    --ks-pass "pass:$PASS" --key-pass "pass:$PASS" --v4-signing-enabled false \
    --out "$OUT/CODEPULSE-android.apk" "$BUILD/aligned.apk"
}

# Pad the signed APK to 16 MiB with an inert asset and a small ZIP comment.
TARGET_SIZE=$((16 * 1024 * 1024))
PAD_SIZE=$((TARGET_SIZE - 70000))
COMMENT_SIZE=0
for attempt in 1 2 3 4 5 6 7 8 9 10 11 12; do
  build_apk
  ACTUAL_SIZE=$(stat -c%s "$OUT/CODEPULSE-android.apk")
  echo "APK size attempt $attempt: pad=$PAD_SIZE comment=$COMMENT_SIZE size=$ACTUAL_SIZE target=$TARGET_SIZE"
  if [ "$ACTUAL_SIZE" -eq "$TARGET_SIZE" ]; then break; fi
  DIFF=$((TARGET_SIZE - ACTUAL_SIZE))
  if [ "$DIFF" -lt 0 ]; then
    PAD_SIZE=$((PAD_SIZE + DIFF - 4096))
    COMMENT_SIZE=0
  else
    COMMENT_SIZE=$((COMMENT_SIZE + DIFF))
  fi
  if [ "$PAD_SIZE" -le 0 ] || [ "$COMMENT_SIZE" -gt 65535 ]; then
    echo "Cannot reach the APK target size" >&2
    exit 1
  fi
done
ACTUAL_SIZE=$(stat -c%s "$OUT/CODEPULSE-android.apk")
if [ "$ACTUAL_SIZE" -ne "$TARGET_SIZE" ]; then echo "APK is $ACTUAL_SIZE bytes, expected $TARGET_SIZE" >&2; exit 1; fi
"$APKSIGNER" verify --verbose "$OUT/CODEPULSE-android.apk"
ls -l "$OUT/CODEPULSE-android.apk"

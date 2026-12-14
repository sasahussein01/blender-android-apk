#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-2.0-or-later
#
# Builds the Orbit probe APK by hand: aapt2, javac, d8, clang, zipalign, apksigner.
# No Gradle, so nothing to resolve from Maven and nothing to rate-limit.
set -euo pipefail

: "${ANDROID_HOME:?ANDROID_HOME is required}"
: "${ANDROID_NDK_ROOT:?ANDROID_NDK_ROOT is required}"
: "${JAVA_HOME:?JAVA_HOME is required}"

HERE=$(cd "$(dirname "$0")" && pwd)
OUT=${OUT:-$HERE/out}
BUILD_TOOLS=$ANDROID_HOME/build-tools/36.0.0
PLATFORM_JAR=$ANDROID_HOME/platforms/android-36/android.jar
LLVM=$ANDROID_NDK_ROOT/toolchains/llvm/prebuilt/linux-x86_64/bin
API=29
ABI=arm64-v8a
TRIPLE=aarch64-linux-android

ADRENOTOOLS_ROOT=${ADRENOTOOLS_ROOT:-}
TURNIP_DRIVER=${TURNIP_DRIVER:-}

rm -rf "$OUT"
mkdir -p "$OUT/classes" "$OUT/dex" "$OUT/lib/$ABI"

echo "== java"
"$JAVA_HOME/bin/javac" --release 11 -Xlint:-options \
  -classpath "$PLATFORM_JAR" \
  -d "$OUT/classes" \
  $(find "$HERE/src" -name '*.java')

echo "== dex"
"$BUILD_TOOLS/d8" --release --min-api "$API" --lib "$PLATFORM_JAR" \
  --output "$OUT/dex" $(find "$OUT/classes" -name '*.class')

echo "== native probe"
EXTRA_LIBS=()
DEFINES=()
if [ -n "$ADRENOTOOLS_ROOT" ]; then
  DEFINES+=("-DWITH_ADRENOTOOLS" "-I$ADRENOTOOLS_ROOT/include")
  EXTRA_LIBS+=("$ADRENOTOOLS_ROOT/build/libadrenotools.a")
  BYPASS=$(find "$ADRENOTOOLS_ROOT" -name 'liblinkernsbypass*.a' | head -1)
  if [ -n "$BYPASS" ]; then
    EXTRA_LIBS+=("$BYPASS")
  fi
fi
"$LLVM/clang" --target="$TRIPLE$API" -shared -fPIC -O2 -Wall \
  "${DEFINES[@]}" \
  -o "$OUT/lib/$ABI/libprobe.so" "$HERE/native/probe.c" \
  "${EXTRA_LIBS[@]}" -llog -landroid

if [ -n "$TURNIP_DRIVER" ]; then
  echo "== bundled driver"
  cp "$TURNIP_DRIVER" "$OUT/lib/$ABI/libvulkan_turnip.so"
  patchelf --set-soname libvulkan_turnip.so "$OUT/lib/$ABI/libvulkan_turnip.so"
  for part in CUTILS:libcutils.so HARDWARE:libhardware.so; do
    define=${part%%:*}
    name=${part##*:}
    "$LLVM/clang" --target="$TRIPLE$API" -shared -fPIC -O2 "-DSHIM_$define" \
      -o "$OUT/lib/$ABI/$name" "$HERE/native/shim.c" "-Wl,-soname,$name"
  done
  if [ -n "$ADRENOTOOLS_ROOT" ]; then
    for hook in "$ADRENOTOOLS_ROOT"/build/src/hook/*.so "$ADRENOTOOLS_ROOT"/hooks/*.so; do
      if [ -f "$hook" ]; then cp "$hook" "$OUT/lib/$ABI/"; fi
    done
  fi
fi
ls -l "$OUT/lib/$ABI"

echo "== package"
"$BUILD_TOOLS/aapt2" link \
  --manifest "$HERE/AndroidManifest.xml" \
  -I "$PLATFORM_JAR" \
  --min-sdk-version "$API" --target-sdk-version 36 \
  -o "$OUT/base.apk"

cd "$OUT"
cp dex/classes.dex classes.dex
zip -q -X base.apk classes.dex
zip -q -X -r base.apk "lib"

"$BUILD_TOOLS/zipalign" -f -p 4 base.apk aligned.apk

if [ ! -f "$OUT/probe.keystore" ]; then
  "$JAVA_HOME/bin/keytool" -genkeypair -keystore "$OUT/probe.keystore" -alias orbit \
    -storepass orbitprobe -keypass orbitprobe -keyalg RSA -keysize 2048 -validity 10000 \
    -dname "CN=Orbit Probe" >/dev/null 2>&1
fi
"$BUILD_TOOLS/apksigner" sign --ks "$OUT/probe.keystore" --ks-pass pass:orbitprobe \
  --key-pass pass:orbitprobe --out "$OUT/orbit-probe.apk" aligned.apk
"$BUILD_TOOLS/apksigner" verify --print-certs "$OUT/orbit-probe.apk" | head -3

ls -l "$OUT/orbit-probe.apk"
echo "PROBE_APK=$OUT/orbit-probe.apk"

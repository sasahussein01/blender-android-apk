# Blender for Android: build an APK from Blender's own `android` branch

This repository does one thing: it builds Blender's official Android branch into an installable
arm64 APK on a GitHub Actions runner, so the build does not have to happen on a single-core machine.

It is not a fork of Blender and it carries no Blender source. The workflow clones Blender from
`projects.blender.org`, applies three small patches, fetches Blender's own prebuilt dependency
libraries, and builds.

## What the workflow does

1. Installs a host toolchain: GCC 14 (Blender 5.x requires GCC 14 or newer for its build-time
   code generators), Ninja, git-lfs, JDK 17.
2. Clones `blender/blender` branch `android` (shallow), plus the two prebuilt library sets Blender
   needs: `lib-android_arm64` (the cross-compiled dependencies) and `lib-linux_x64` (the host
   libraries its code-generation tools link against, which `make update` deliberately skips).
3. Applies `blender-android.patch`.
4. Copies the newer Vulkan headers from the host library set over the NDK's older ones.
5. Installs Android NDK r29 and the SDK platform 36 / build-tools 36. The NDK version is not
   arbitrary: Blender's prebuilt Android libraries are built with LLVM 20.1.8 (see
   `lib/android_arm64/deps.md`), so their libc++ symbols only resolve against NDK r29. With NDK
   r27 the final link of `libblender.so` fails on `std::__ndk1::__hash_memory`.
6. Runs `make android release ninja`, then `ninja gradle_assemble`, and uploads the APK as an
   artifact.

## The three patches

`blender-android.patch` contains all of them; they are upstream Blender source, nothing private.

1. **`paint_image_3d.cc`: replace `std::atomic_ref` with `__atomic` builtins.**
   libc++ only gained `std::atomic_ref` in LLVM 19, so an older NDK cannot compile it. The file
   uses it for a tile-pushed flag, so the code does not compile against the NDK as shipped. The
   replacement is the same atomic load/store with acquire/release ordering, via the compiler
   builtins that have existed for decades.

2. **`kdtree.cc`: add the `template` keyword to a dependent template call.**
   `allocator->allocate_array<Node>` is not valid C++ for a dependent name; GCC 14 accepts it,
   Clang rejects it. This only matters when the build-time tools are compiled with Clang, which is
   the case if you follow Blender's own recommendation of Clang 17+.

3. **`CMakeLists.txt`: lower the GCC version check from 14 to 11.**
   Only needed if the host compiler is older than GCC 14. The workflow installs GCC 14, so this
   patch is a no-op there and exists for anyone building on an older host.

## Running it

Push to `main` or run the workflow manually from the Actions tab. The APK arrives as the
`blender-android-apk` artifact. Expect roughly 1 to 1.5 hours on a 4-core runner.

## Known limits of the result

- The APK is **stock Blender** with upstream's SDL window layer: arm64 only, Android 12 or newer,
  and it needs a Vulkan driver. There is no OpenGL fallback.
- Upstream's Android layer has **pen input but no finger gestures** (the only touch-aware path is
  `GHOST_SystemSDL.cc`, `SDL_PenTouchEvent`). Finger gestures and the touch-oriented UI live in the
  `android-demo` branch (`Brainzman/blender`) and in community builds such as `simfeo/blender`.
- The build is signed with a debug key, so it installs as its own app and does not update over a
  community build.

## What this build is, exactly

- Upstream: `https://projects.blender.org/blender/blender` branch `android`, commit
  `2ca6aa7b2800179e5e80ceff261168b274265e7a` (30 Nov 2026), plus `blender-android.patch`.
- Output: `org.blender.blender`, versionName `5.3.0-alpha`, arm64-v8a only, minSdk 29
  (Android 10+), targetSdk 36, about 306 MiB, signed with Gradle's debug key.
- Toolchain: GCC 14 for the host code generators, Android NDK r30, SDK platform 36 and
  build-tools 36, JDK 17.

## Licence

Blender is GPL-2.0-or-later. Any build produced from this repository is a modified Blender and,
if it is shared with anyone, the corresponding source has to travel with it: that means this
repository (the patches and the exact workflow) plus the upstream commit named above, which
together reproduce the binary. Do not redistribute a build from here without them.

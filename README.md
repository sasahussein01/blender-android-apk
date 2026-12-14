# Orbit - Blender for Android, rebranded

Orbit is an unofficial Android build of [Blender](https://www.blender.org/), renamed and restyled.
It is not made or endorsed by the Blender Foundation.

## What this build is built from

The app is built from the community Android port [simfeo/blender](https://github.com/simfeo/blender),
which is the version of the port that runs on phones whose Vulkan driver stops at 1.1 - Adreno 618 and
its siblings included. That port is a fork of Blender's own Android branch with the device support
work that makes those phones start at all.

Base commit, pinned:

```
repository: https://github.com/simfeo/blender.git
branch:     android
commit:     ee5957e36dc9330f84fa0b8569748f98b05233d9   (30 Nov 2026)
```

Our changes on top of it are in `orbit/`, applied by `orbit/apply_orbit.py`:

| Path (inside the Blender tree) | Change |
| --- | --- |
| `build_files/android/apk/app/src/main/AndroidManifest.xml` | app id `org.orbit.app`, label `Orbit`, theme `Theme.Orbit` |
| `build_files/android/apk/app/src/main/res/values/themes.xml` | flat light launch background `#F6F7FA`, no translucency |
| `build_files/android/apk/app/src/main/res/values/ic_launcher_background.xml` | same background for the adaptive icon |
| `build_files/android/apk/app/src/main/res/drawable/ic_launcher_foreground.xml` | Orbit mark: ring and dot |
| `build_files/android/apk/app/src/main/res/drawable/ic_launcher_monochrome.xml` | the same mark, single colour |
| `build_files/android/apk/app/src/main/res/drawable/ic_splash_logo.xml` | the same mark for the system splash |
| `build_files/android/apk/app/src/main/java/org/blender/blender/BlenderActivity.java` | a launch that fails shows its startup log on screen with a copy button instead of closing silently |
| `scripts/startup/orbit_ui.py` | phone scale and the light theme, applied once per launch |
| `source/blender/windowmanager/intern/wm_window.cc` | window title `Orbit` |

Nothing else is changed. The Vulkan 1.1 compatibility work, the touch interface and every device fix
belong to the base tree.

## Building

`.github/workflows/build-android-apk.yml` does it: fetch the pinned base commit and its prebuilt
libraries, apply `orbit/`, install NDK r30 and build-tools 35.0.1, then run the base tree's own
`build_files/android/build_apk.sh full`.

## Earlier builds

Releases up to v0.4 were built from Blender's own Android branch (`projects.blender.org`, commit
`2ca6aa7b2800179e5e80ceff261168b274265e7a`) with the patches still kept here for reference:
`blender-android.patch`, `patches/` and `orbit.patch`. They are superseded and no longer used by the
workflow, but they remain the corresponding source for those releases.

## Licence

Blender is GPL-2.0-or-later, and so is this build and everything in `orbit/`. The bundled Mesa Turnip
driver used in earlier releases is MIT. Corresponding source for every release is this repository plus
the pinned upstream commits above.

## Signing

`orbit/orbit-release.keystore` is committed here on purpose: Android only installs an update over an
app signed with the same key, and a per-run throwaway key would make every build an uninstall first.
It is a self-signed key for an unofficial personal build, alias `orbit`, and it is public, which means
anyone could sign something that installs over this app. Nothing here is distributed as trusted
software, so that is the trade.

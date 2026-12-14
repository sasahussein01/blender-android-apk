#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Put the Orbit identity on top of the Blender Android tree.

Run from the root of the Blender checkout, after the base commit has been checked out:

    python3 <this repo>/orbit/apply_orbit.py <path-to-orbit-dir>

It changes, and only changes, these files:

  build_files/android/apk/app/src/main/AndroidManifest.xml   app id, label, theme
  build_files/android/apk/app/src/main/res/values/themes.xml
  build_files/android/apk/app/src/main/res/values/ic_launcher_background.xml
  build_files/android/apk/app/src/main/res/drawable/ic_launcher_foreground.xml
  build_files/android/apk/app/src/main/res/drawable/ic_launcher_monochrome.xml
  build_files/android/apk/app/src/main/res/drawable/ic_splash_logo.xml
  build_files/android/apk/app/src/main/java/org/blender/blender/BlenderActivity.java
  scripts/startup/orbit_ui.py                                  (new)
  source/blender/windowmanager/intern/wm_window.cc             window title

Everything else, including the Vulkan 1.1 work and the touch interface, is the base tree's.
"""

import os
import shutil
import sys

ORBIT_DIR = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
    os.path.dirname(os.path.abspath(__file__)))
ANDROID = os.path.join('build_files', 'android', 'apk', 'app', 'src', 'main')

APP_ID = 'org.orbit.app'
APP_LABEL = 'Orbit'
THEME = '@style/Theme.Orbit'


def fail(message):
    print('orbit: ERROR: ' + message, file=sys.stderr)
    raise SystemExit(1)


def read(path):
    with open(path, encoding='utf-8') as handle:
        return handle.read()


def write(path, text):
    with open(path, 'w', encoding='utf-8') as handle:
        handle.write(text)


def copy(src, dst):
    if not os.path.isfile(src):
        fail('missing source file ' + src)
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    shutil.copyfile(src, dst)


# ---------------------------------------------------------------- resources
copy(os.path.join(ORBIT_DIR, 'android', 'themes.xml'),
     os.path.join(ANDROID, 'res', 'values', 'themes.xml'))
copy(os.path.join(ORBIT_DIR, 'android', 'ic_launcher_background.xml'),
     os.path.join(ANDROID, 'res', 'values', 'ic_launcher_background.xml'))
for name in ('ic_launcher_foreground.xml', 'ic_launcher_monochrome.xml', 'ic_splash_logo.xml'):
    copy(os.path.join(ORBIT_DIR, 'android', name),
         os.path.join(ANDROID, 'res', 'drawable', name))

# ----------------------------------------------------------------- manifest
manifest_path = os.path.join(ANDROID, 'AndroidManifest.xml')
manifest = read(manifest_path)
# Android wants a version code on the manifest: without one every build is version 0, which
# cannot install over anything and is treated as a downgrade by the installer.
manifest = manifest.replace(
    '<manifest xmlns:android="http://schemas.android.com/apk/res/android"',
    '<manifest xmlns:android="http://schemas.android.com/apk/res/android"\n'
    '    android:versionCode="7"\n'
    '    android:versionName="0.7"',
    1)
manifest = manifest.replace('package="org.blender.blender"', 'package="%s"' % APP_ID, 1)
manifest = manifest.replace('android:label="Blender"', 'android:label="%s"' % APP_LABEL)
manifest = manifest.replace('@style/Theme.Blender', THEME)
if APP_ID not in manifest or APP_LABEL not in manifest or THEME not in manifest:
    fail('the manifest did not take the app id, label and theme')
write(manifest_path, manifest)

# ----------------------------------------------------------------- activity
activity_path = os.path.join(
    ANDROID, 'java', 'org', 'blender', 'blender', 'BlenderActivity.java')
activity = read(activity_path)
if 'orbitMarker()' in activity:
    fail('the activity already carries the Orbit additions')

# The Python startup script needs a writable path it can leave a marker at, and it cannot
# discover the app's private directory on its own.
anchor = '    chooseLogPath();'
if anchor not in activity:
    fail('could not find chooseLogPath() in onCreate')
activity = activity.replace(
    anchor,
    anchor + '\n'
    '    /* Orbit: where the Python startup script records that a window exists. */\n'
    '    try {\n'
    '      Os.setenv("ORBIT_MARKER_FILE", orbitMarker().getAbsolutePath(), true);\n'
    '    }\n'
    '    catch (Exception orbitError) {\n'
    '      Log.w(TAG, "Orbit: could not set the marker path", orbitError);\n'
    '    }',
    1)

additions = read(os.path.join(ORBIT_DIR, 'android', 'java_additions.java'))
# Insert before the final closing brace of the class.
index = activity.rstrip().rfind('\n}')
if index < 0:
    fail('could not find the end of the activity class')
activity = activity[:index] + '\n' + additions + activity[index:]
write(activity_path, activity)

# ------------------------------------------------------------ startup script
copy(os.path.join(ORBIT_DIR, 'scripts', 'orbit_ui.py'),
     os.path.join('scripts', 'startup', 'orbit_ui.py'))

# ------------------------------------------------------------- window title
title_path = os.path.join(
    'source', 'blender', 'windowmanager', 'intern', 'wm_window.cc')
title = read(title_path)
if 'append(StringRef("Blender"))' not in title:
    fail('could not find the window title in wm_window.cc')
write(title_path, title.replace('append(StringRef("Blender"))',
                                'append(StringRef("Orbit"))', 1))

print('orbit: identity applied to the Blender tree')

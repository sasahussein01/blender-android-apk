# SPDX-License-Identifier: GPL-2.0-or-later
"""Orbit: the phone look and the phone scale.

Imported at startup by Blender's ``scripts/startup`` loader. Importing this
module does nothing: every side effect is deferred to a timer that runs once the
window and the Python context exist, and every step is guarded so a renamed
preference field can never take the app down. What it writes is a marker file,
so a launch that never reaches Python is distinguishable from one that does.

Cost: preference state only, applied once per launch. No transparency, no
per-frame work.
"""

import os
import traceback

import bpy

ACCENT = (0.976, 0.451, 0.086)      # #F97316
PANEL = (0.949, 0.953, 0.965)       # #F2F3F6
PANEL_DARK = (0.918, 0.925, 0.941)  # #EAECF0
OUTLINE = (0.831, 0.847, 0.878)     # #D4D8E0
TEXT = (0.067, 0.094, 0.153)        # #111827
WHITE = (1.0, 1.0, 1.0)

UI_SCALE = 1.35

_state = {"done": False}


def _log_paths():
    """Every file this script writes, most useful first.

    ``ORBIT_LOG_FILE`` is set by the Android activity to the launch log it publishes to Downloads, so the
    Java and Python halves of a launch land in one file. The config directory is the fallback.
    """
    paths = []
    env_path = os.environ.get("ORBIT_LOG_FILE")
    if env_path:
        paths.append(env_path)
    try:
        config = bpy.utils.user_resource("CONFIG", create=True)
    except Exception:
        config = None
    if not config:
        config = os.path.expanduser("~")
    try:
        os.makedirs(config, exist_ok=True)
    except Exception:
        pass
    paths.append(os.path.join(config, "orbit_startup.log"))
    return paths


def _mark_running():
    """Leave a marker next to the log once the window exists.

    The Android side reads it at its heartbeats and remembers which driver and tunables got this far,
    so a launch that dies is followed by the next configuration instead of the same one again.
    """
    try:
        log_file = os.environ.get("ORBIT_LOG_FILE")
        if not log_file:
            return
        marker = os.path.join(os.path.dirname(log_file), "orbit_ok.marker")
        with open(marker, "w", encoding="utf-8") as handle:
            handle.write("orbit reached the window\n")
    except Exception:
        pass


def _log(line):
    """Append one line to the files the user can send us. Never raises."""
    text = line.rstrip() + "\n"
    for path in _log_paths():
        try:
            with open(path, "a", encoding="utf-8") as handle:
                handle.write(text)
        except Exception:
            pass


def _set(obj, attr, value):
    try:
        setattr(obj, attr, value)
    except Exception:
        pass


def _widget(container, name, inner, outline, text):
    widget = getattr(container, name, None)
    if widget is None:
        return
    _set(widget, "inner", inner)
    _set(widget, "outline", outline)
    _set(widget, "text", text)
    _set(widget, "item", OUTLINE)
    _set(widget, "inner_sel", ACCENT)
    _set(widget, "text_sel", WHITE)


def _apply_scale(prefs):
    _set(prefs.system, "ui_scale", UI_SCALE)
    _set(prefs.view, "ui_line_width", "THICK")
    _set(prefs.view, "show_splash", False)


def _apply_theme(theme):
    ui = getattr(theme, "user_interface", None)
    if ui is not None:
        for name in (
            "wcol_regular",
            "wcol_tool",
            "wcol_toolbar_item",
            "wcol_num",
            "wcol_numslider",
            "wcol_pulldown",
            "wcol_menu",
            "wcol_menu_back",
            "wcol_menu_item",
            "wcol_tooltip",
        ):
            _widget(ui, name, PANEL, OUTLINE, TEXT)
        _widget(ui, "wcol_text", WHITE, OUTLINE, TEXT)
        _set(ui, "panel", PANEL)
        _set(ui, "panel_header", PANEL_DARK)
        _set(ui, "panel_text", TEXT)
        _set(ui, "panel_title", TEXT)

    regions = getattr(theme, "regions", None)
    if regions is not None:
        _widget(regions, "wcol_tab", PANEL_DARK, OUTLINE, TEXT)
        _set(regions, "panel", PANEL)

    view_3d = getattr(theme, "view_3d", None)
    if view_3d is not None:
        space = getattr(view_3d, "space", None)
        if space is not None:
            _set(space, "background_type", "THEME")
            gradients = getattr(space, "gradients", None)
            if gradients is not None:
                _set(gradients, "high_gradient", (0.945, 0.949, 0.961))
                _set(gradients, "low_gradient", (0.988, 0.988, 0.996))
        _set(view_3d, "grid", (0.78, 0.79, 0.82))
        _set(view_3d, "wire", (0.25, 0.27, 0.31))
        _set(view_3d, "text", TEXT)


def _apply():
    """Runs once, after the window exists. Returns None so the timer stops."""
    if _state["done"]:
        return None
    _state["done"] = True
    try:
        _mark_running()
        _log("orbit: startup script reached, bpy " + getattr(bpy.app, "version_string", "?"))
        try:
            import gpu
            _log("orbit: gpu backend=" + str(gpu.platform.backend_type_get()) +
                 " vendor=" + str(gpu.platform.vendor_get()) +
                 " renderer=" + str(gpu.platform.renderer_get()) +
                 " version=" + str(gpu.platform.version_get()))
        except Exception:
            _log("orbit: gpu info unavailable\n" + traceback.format_exc())
        prefs = bpy.context.preferences
        _apply_scale(prefs)
        try:
            if len(prefs.themes):
                _apply_theme(prefs.themes[0])
        except Exception:
            _log("orbit: theme skipped\n" + traceback.format_exc())
        _log("orbit: ui_scale and theme applied")
    except Exception:
        _log("orbit: startup script failed\n" + traceback.format_exc())
    return None


def register():
    """Arm the timer. Safe to call more than once."""
    try:
        bpy.app.timers.register(_apply, first_interval=0.4, persistent=False)
        _log("orbit: timer armed")
    except Exception:
        _log("orbit: timer could not be armed\n" + traceback.format_exc())


register()

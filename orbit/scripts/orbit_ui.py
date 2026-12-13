# SPDX-License-Identifier: GPL-2.0-or-later
"""Orbit: the phone look and the phone scale.

Imported at startup by Blender's ``scripts/startup`` loader. Everything here is
preference state, applied once per launch and idempotent: it changes colours and
a scale factor, nothing that runs per frame. No transparency, no backdrop
compositing, so the overlay costs the same as Blender's own chrome.
"""

import bpy

# Palette. One warm accent on a light, flat surface.
ACCENT = (0.976, 0.451, 0.086)      # #F97316
PANEL = (0.949, 0.953, 0.965)       # #F2F3F6
PANEL_DARK = (0.918, 0.925, 0.941)  # #EAECF0
OUTLINE = (0.831, 0.847, 0.878)     # #D4D8E0
TEXT = (0.067, 0.094, 0.153)        # #111827
TEXT_MUTED = (0.420, 0.447, 0.502)  # #6B7280
WHITE = (1.0, 1.0, 1.0)

# A 1080x2400 phone at ~400 dpi wants everything about a third larger than the
# desktop default. This is a layout number, set once, not a per-frame cost.
UI_SCALE = 1.35


def _set(obj, attr, value):
    """Set an attribute if this Blender has it. Theme layouts change between
    versions, so a missing name must never break startup."""
    try:
        setattr(obj, attr, value)
    except Exception:
        pass


def _widget(container, name, inner, outline, text, selected=None):
    widget = getattr(container, name, None)
    if widget is None:
        return
    _set(widget, "inner", inner)
    _set(widget, "outline", outline)
    _set(widget, "text", text)
    _set(widget, "item", OUTLINE)
    _set(widget, "inner_sel", selected or ACCENT)
    _set(widget, "text_sel", WHITE)


def _apply_scale(prefs):
    _set(prefs.system, "ui_scale", UI_SCALE)
    _set(prefs.view, "ui_line_width", "THICK")
    # Blender's own splash carries Blender's branding, so it never shows.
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
        _widget(ui, "wcol_tab", PANEL_DARK, OUTLINE, TEXT)
        _set(ui, "panel", PANEL)
        _set(ui, "panel_header", PANEL_DARK)
        _set(ui, "panel_text", TEXT)
        _set(ui, "panel_title", TEXT)
        _set(ui, "gradient_high", PANEL_DARK)
        _set(ui, "gradient_low", PANEL)

    regions = getattr(theme, "regions", None)
    if regions is not None:
        _widget(regions, "wcol_tab", PANEL_DARK, OUTLINE, TEXT)
        _widget(regions, "wcol_navbar", PANEL, OUTLINE, TEXT)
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

    topbar = getattr(theme, "topbar", None)
    if topbar is not None:
        space = getattr(topbar, "space", None)
        if space is not None:
            _set(space, "header", PANEL)
            _set(space, "text", TEXT)


def _maximize_viewport():
    """One workspace, not a grid of editor areas. Runs in the UI context; if it
    is not available (headless, or a different area type) it does nothing."""
    try:
        screen = bpy.context.window.screen
        if screen is None:
            return
        area = next((a for a in screen.areas if a.type == "VIEW_3D"), None)
        if area is None or len(screen.areas) == 1:
            return
        with bpy.context.temp_override(window=bpy.context.window, screen=screen, area=area):
            bpy.ops.screen.screen_full_area(use_hide_panels=False)
    except Exception:
        pass


def register():
    try:
        prefs = bpy.context.preferences
    except Exception:
        return
    _apply_scale(prefs)
    try:
        theme = prefs.themes[0] if len(prefs.themes) else None
    except Exception:
        theme = None
    if theme is not None:
        _apply_theme(theme)


register()
_maximize_viewport()

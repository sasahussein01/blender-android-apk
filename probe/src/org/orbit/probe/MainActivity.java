package org.orbit.probe;

import android.app.Activity;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.content.Context;
import android.graphics.Typeface;
import android.os.Bundle;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

import java.io.File;
import java.io.FileOutputStream;
import java.nio.charset.StandardCharsets;

/**
 * Shows, on the screen, what this phone's Vulkan driver can and cannot do.
 *
 * No Blender, no 3D, no asset extraction: it exists so a phone that cannot run the engine can still
 * tell us why, without adb, logcat or a 300 MB download.
 */
public class MainActivity extends Activity {
    private TextView output;
    private String report = "";

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);

        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);

        Button copy = new Button(this);
        copy.setText("Copy report");
        copy.setOnClickListener(v -> {
            ClipboardManager clipboard = (ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
            if (clipboard != null) {
                clipboard.setPrimaryClip(ClipData.newPlainText("Orbit probe", report));
            }
        });
        root.addView(copy, new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        output = new TextView(this);
        output.setTextSize(TypedValue.COMPLEX_UNIT_SP, 12);
        output.setTypeface(Typeface.MONOSPACE);
        output.setGravity(Gravity.START);
        output.setTextIsSelectable(true);
        output.setText("Running the checks...\n");

        ScrollView scroll = new ScrollView(this);
        scroll.addView(output);
        root.addView(scroll, new LinearLayout.LayoutParams(
            ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));

        setContentView(root);

        new Thread(() -> {
            String text;
            try {
                text = Probe.nativeProbe(getApplicationInfo().nativeLibraryDir,
                                         getFilesDir().getAbsolutePath());
            }
            catch (Throwable e) {
                text = "The probe itself failed: " + e + "\n";
            }
            report = text;
            try {
                File file = new File(getExternalFilesDir(null), "probe-report.txt");
                try (FileOutputStream out = new FileOutputStream(file)) {
                    out.write(text.getBytes(StandardCharsets.UTF_8));
                }
            }
            catch (Throwable ignored) {
            }
            final String shown = text;
            runOnUiThread(() -> output.setText(shown));
        }, "probe").start();
    }
}

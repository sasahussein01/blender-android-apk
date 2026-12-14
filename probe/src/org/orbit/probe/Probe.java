package org.orbit.probe;

public final class Probe {
    static {
        System.loadLibrary("probe");
    }

    private Probe() {}

    /* Runs the whole check in one call and returns the report as text. */
    public static native String nativeProbe(String nativeLibDir, String filesDir);
}

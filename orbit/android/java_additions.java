  /* ------------------------------------------------------------------ Orbit */

  /* Written by scripts/startup/orbit_ui.py the moment the window exists and the event loop runs.
   * If it is still missing when the activity finishes, the engine never got that far, and the
   * reason has to be shown rather than the app closing on the user in silence. */
  private File orbitMarker() {
    return new File(getFilesDir(), "orbit_ok.marker");
  }

  private boolean orbitAllowFinish = false;

  @Override
  public void finish() {
    if (!orbitAllowFinish && !orbitMarker().isFile()) {
      runOnUiThread(new Runnable() {
        @Override
        public void run() {
          showOrbitFailureScreen();
        }
      });
      return;
    }
    super.finish();
  }

  private void showOrbitFailureScreen() {
    try {
      if (isFinishing()) {
        return;
      }
      android.widget.LinearLayout root = new android.widget.LinearLayout(this);
      root.setOrientation(android.widget.LinearLayout.VERTICAL);

      android.widget.TextView heading = new android.widget.TextView(this);
      heading.setText("Orbit could not start. Copy this and send it.");
      heading.setTextSize(16);
      root.addView(heading);

      android.widget.Button copy = new android.widget.Button(this);
      copy.setText("Copy report");
      root.addView(copy);

      android.widget.Button close = new android.widget.Button(this);
      close.setText("Close");
      root.addView(close);

      final android.widget.TextView body = new android.widget.TextView(this);
      body.setTextSize(10);
      body.setTypeface(android.graphics.Typeface.MONOSPACE);
      body.setTextIsSelectable(true);
      android.widget.ScrollView scroll = new android.widget.ScrollView(this);
      scroll.addView(body);
      root.addView(scroll, new ViewGroup.LayoutParams(
          ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));

      final String report = orbitReport();
      body.setText(report);

      copy.setOnClickListener(new View.OnClickListener() {
        @Override
        public void onClick(View view) {
          android.content.ClipboardManager clipboard =
              (android.content.ClipboardManager) getSystemService(Context.CLIPBOARD_SERVICE);
          if (clipboard != null) {
            clipboard.setPrimaryClip(
                android.content.ClipData.newPlainText("Orbit report", report));
          }
        }
      });
      close.setOnClickListener(new View.OnClickListener() {
        @Override
        public void onClick(View view) {
          orbitAllowFinish = true;
          finish();
        }
      });

      setContentView(root);
    }
    catch (Throwable error) {
      Log.e(TAG, "Orbit could not show the failure screen", error);
    }
  }

  private String orbitReport() {
    StringBuilder text = new StringBuilder();
    text.append("device: ").append(Build.MANUFACTURER).append(' ').append(Build.MODEL)
        .append("   android ").append(Build.VERSION.RELEASE)
        .append("   sdk ").append(Build.VERSION.SDK_INT).append('\n');
    text.append("abis: ").append(String.join(",", Build.SUPPORTED_ABIS)).append('\n');
    text.append("log: ").append(logPath == null ? "(none)" : logPath).append('\n');
    if (logPath != null) {
      try {
        java.util.List<String> lines = java.nio.file.Files.readAllLines(
            new File(logPath).toPath(), java.nio.charset.StandardCharsets.UTF_8);
        int from = Math.max(0, lines.size() - 200);
        text.append("\nstartup log (last part)\n");
        text.append("-----------------------\n");
        for (int i = from; i < lines.size(); i++) {
          text.append(lines.get(i)).append('\n');
        }
      }
      catch (Throwable error) {
        text.append("\n(could not read the log: ").append(error).append(")\n");
      }
    }
    return text.toString();
  }


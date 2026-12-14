// SPDX-License-Identifier: MIT
package org.crysirror.player;

import android.app.Activity;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.util.Log;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.SurfaceHolder;
import android.view.SurfaceView;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.view.View;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.TextView;
import com.github.luben.zstd.ZstdInputStream;
import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;
import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileNotFoundException;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.HashSet;
import java.util.List;
import java.util.Set;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public final class MainActivity extends Activity implements SurfaceHolder.Callback {
    static final String ASSET_PAK = "game.pak";
    static final String ASSET_INPUT_PROFILE = "input-profile.json";
    static final byte[] PAK_MAGIC = {'P', 'C', '2', 'A', 'P', 'A', 'K', '1'};
    static final int PAK_VERSION = 1;
    static final int PAK_NAME_LIMIT = 0xFFFF;
    static final int PAK_MAX_ENTRIES = 1_000_000;
    private final Handler main = new Handler(Looper.getMainLooper());
    private final ExecutorService io = Executors.newSingleThreadExecutor();
    private TextView status;
    private SurfaceHolder activeSurface;
    private String game;
    private long session;
    private long generation;
    private int surfaceWidth;
    private int surfaceHeight;
    private boolean surfaceReady;
    private boolean gameReady;
    private boolean resumed;
    private long down;
    // Bits currently held by the on-screen pad alone, so hiding the pad can
    // release them (a GONE view delivers no ACTION_UP).
    private long padDown;
    private PadLayer padLayer;
    private FrameLayout padPanel;
    private Button padHandle;
    private Button[] padButtons;
    private boolean[] padEnabled;
    private float padAlpha = 0.35f;
    private float padHandleCollapsedAlpha = 0.25f;
    private float px, py;
    private android.window.OnBackInvokedCallback backCallback;
    // Last translation counters printed to logcat; -1 so the first mounted
    // report is always emitted. The tag P2ATranslation is the device harness
    // contract (skills/pc2android/README.md, 「验收与证据」).
    private long translationMatched = -1;
    private long translationMissed = -1;
    private long translationMissingGlyphs = -1;

    private final Runnable poll = new Runnable() { public void run() {
        if (session != 0) {
            JSONObject result = command(object("op", "status"));
            String phase = result.optString("phase");
            if (phase.equals("failed")) {
                status.setText(result.optString("message"));
                status.setVisibility(View.VISIBLE);
            } else if (phase.equals("running")) {
                status.setVisibility(View.GONE);
            } else if (phase.equals("waiting_surface")) {
                status.setText(result.optString("message", "Waiting for display…"));
                status.setVisibility(View.VISIBLE);
            } else if (phase.equals("paused")) {
                status.setText("Paused");
                status.setVisibility(View.VISIBLE);
            } else if (phase.equals("stopped")) {
                status.setText("Stopped");
                status.setVisibility(View.VISIBLE);
            }
            JSONObject translation = result.optJSONObject("translation");
            if (translation != null) {
                long matched = translation.optLong("matched", 0);
                long missed = translation.optLong("missed", 0);
                long glyphs = translation.optLong("missing_glyphs", 0);
                if (matched != translationMatched || missed != translationMissed
                        || glyphs != translationMissingGlyphs) {
                    translationMatched = matched;
                    translationMissed = missed;
                    translationMissingGlyphs = glyphs;
                    Log.i("P2ATranslation", "matched=" + matched + " missed=" + missed
                            + " missing_glyphs=" + glyphs);
                }
            }
        }
        main.postDelayed(this, 250);
    }};

    static JSONObject object(Object... pairs) {
        JSONObject result = new JSONObject();
        try {
            for (int i = 0; i < pairs.length; i += 2) result.put((String) pairs[i], pairs[i + 1]);
        } catch (JSONException error) {
            throw new IllegalArgumentException(error);
        }
        return result;
    }

    static JSONObject parse(String value) {
        try {
            return new JSONObject(value);
        } catch (JSONException error) {
            return object("error", error.toString());
        }
    }

    JSONObject command(JSONObject request) {
        return session == 0 ? new JSONObject() : parse(Native.command(session, request.toString()));
    }

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        FrameLayout root = new FrameLayout(this);
        setContentView(root);
        hideSystemBars();
        registerBackHandler();
        SurfaceView view = new SurfaceView(this);
        root.addView(view, new FrameLayout.LayoutParams(-1, -1));
        activeSurface = view.getHolder();
        activeSurface.addCallback(this);
        status = new TextView(this);
        status.setText("Loading game data…");
        root.addView(status, new FrameLayout.LayoutParams(-2, -2, Gravity.TOP | Gravity.CENTER_HORIZONTAL));
        buildPad(root);
        view.setOnTouchListener((surface, event) -> {
            if (session == 0) return false;
            px = event.getX();
            py = event.getY();
            int action = event.getActionMasked();
            boolean pressed = action != MotionEvent.ACTION_UP && action != MotionEvent.ACTION_CANCEL;
            if (pressed) down |= 1L << 16;
            else down &= ~(1L << 16);
            command(object("op", "input", "x", px, "y", py, "down", down));
            return true;
        });
        JSONObject init = parse(Native.initialize(getApplicationContext()));
        if (init.has("error")) {
            status.setText(init.optString("error"));
            return;
        }
        io.execute(() -> {
            try {
                String path = prepareBundledGame();
                seedBundledSaves(new File(path));
                main.post(() -> {
                    game = path;
                    gameReady = true;
                    startIfReady();
                });
            } catch (Exception error) {
                main.post(() -> {
                    status.setText("Bundled game preparation failed: " + error.getMessage());
                    status.setVisibility(View.VISIBLE);
                });
            }
        });
        main.post(poll);
    }

    void hideSystemBars() {
        if (Build.VERSION.SDK_INT >= 30) {
            getWindow().setDecorFitsSystemWindows(false);
            WindowInsetsController controller = getWindow().getInsetsController();
            if (controller != null) {
                controller.hide(WindowInsets.Type.statusBars() | WindowInsets.Type.navigationBars());
                controller.setSystemBarsBehavior(WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
                return;
            }
        }
        getWindow().getDecorView().setSystemUiVisibility(
            View.SYSTEM_UI_FLAG_FULLSCREEN
                | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                | View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY
        );
    }

    String prepareBundledGame() throws IOException {
        File target = new File(getFilesDir(), "games/bundled");
        String build = readAssetText("game/pc2android-build.txt");
        String installed = readText(new File(target, "pc2android-build.txt"));
        if (build != null && !build.equals(installed)) {
            deleteTree(target);
        }
        if (!target.isDirectory() || target.list() == null || target.list().length == 0) {
            if (hasBundledPak()) unpackBundledPak(target, build);
            else copyAssetTree("game", target);
        }
        return target.getAbsolutePath();
    }

    boolean hasBundledPak() {
        try (InputStream ignored = getAssets().open(ASSET_PAK)) {
            return true;
        } catch (IOException missing) {
            return false;
        }
    }

    // Header: PC2APAK1, u32 version, u32 count, then {u16 name_len, name, u64 size},
    // all little-endian; a single ZstdInputStream follows over concatenated bytes.
    void unpackBundledPak(File target, String build) throws IOException {
        File parent = target.getParentFile();
        if (parent != null && !parent.isDirectory() && !parent.mkdirs()) {
            throw new IOException("Create " + parent);
        }
        File staging = new File(parent, target.getName() + ".tmp");
        deleteTree(staging);
        List<String> names = new ArrayList<>();
        long headerBytes;
        long[] sizes;
        try (InputStream raw = getAssets().open(ASSET_PAK)) {
            byte[] magic = new byte[PAK_MAGIC.length];
            readFully(raw, magic);
            if (!Arrays.equals(magic, PAK_MAGIC)) {
                throw new IOException("Asset pak magic mismatch: " + ASSET_PAK);
            }
            headerBytes = PAK_MAGIC.length;
            long version = readPakUnsigned(raw, 4);
            headerBytes += 4;
            if (version != PAK_VERSION) {
                throw new IOException("Asset pak version unsupported: " + version);
            }
            long count = readPakUnsigned(raw, 4);
            headerBytes += 4;
            if (count <= 0 || count > PAK_MAX_ENTRIES) {
                throw new IOException("Asset pak entry count out of range: " + count);
            }
            sizes = new long[(int) count];
            String root = staging.getCanonicalPath();
            for (int index = 0; index < count; index++) {
                long nameLength = readPakUnsigned(raw, 2);
                headerBytes += 2;
                if (nameLength <= 0 || nameLength > PAK_NAME_LIMIT) {
                    throw new IOException("Asset pak name length out of range: " + nameLength);
                }
                byte[] nameBytes = new byte[(int) nameLength];
                readFully(raw, nameBytes);
                headerBytes += nameLength;
                String name = new String(nameBytes, StandardCharsets.UTF_8);
                validatePakName(name, staging, root);
                names.add(name);
                long size = readPakUnsigned(raw, 8);
                headerBytes += 8;
                if (size < 0) {
                    throw new IOException("Asset pak entry too large: " + name);
                }
                sizes[index] = size;
            }
        }
        try (InputStream raw = getAssets().open(ASSET_PAK)) {
            skipFully(raw, headerBytes);
            try (ZstdInputStream stream = new ZstdInputStream(raw)) {
                byte[] buffer = new byte[131072];
                String root = staging.getCanonicalPath();
                for (int index = 0; index < names.size(); index++) {
                    File file = pakTarget(staging, root, names.get(index));
                    File folder = file.getParentFile();
                    if (folder != null && !folder.isDirectory() && !folder.mkdirs()) {
                        throw new IOException("Create " + folder);
                    }
                    long remaining = sizes[index];
                    try (OutputStream out = new FileOutputStream(file)) {
                        while (remaining > 0) {
                            int want = (int) Math.min(buffer.length, remaining);
                            int read = stream.read(buffer, 0, want);
                            if (read < 0) {
                                throw new IOException("Asset pak is truncated at " + names.get(index));
                            }
                            out.write(buffer, 0, read);
                            remaining -= read;
                        }
                    }
                }
            }
        }
        if (build != null) {
            try (OutputStream out = new FileOutputStream(new File(staging, "pc2android-build.txt"))) {
                out.write(build.getBytes(StandardCharsets.UTF_8));
            }
        }
        deleteTree(target);
        if (!staging.renameTo(target)) {
            throw new IOException("Rename " + staging + " to " + target);
        }
    }

    static void validatePakName(String name, File root, String rootPath) throws IOException {
        if (name.indexOf('\0') >= 0 || name.indexOf('\\') >= 0 || name.startsWith("/")) {
            throw new IOException("Asset pak name is not a relative POSIX path: " + name);
        }
        for (String part : name.split("/", -1)) {
            if (part.isEmpty() || part.equals(".") || part.equals("..")) {
                throw new IOException("Asset pak name escapes the game root: " + name);
            }
        }
        pakTarget(root, rootPath, name);
    }

    static File pakTarget(File root, String rootPath, String name) throws IOException {
        File file = new File(root, name);
        if (!file.getCanonicalPath().startsWith(rootPath + File.separator)) {
            throw new IOException("Asset pak name escapes the game root: " + name);
        }
        return file;
    }

    static long readPakUnsigned(InputStream in, int bytes) throws IOException {
        long value = 0;
        for (int index = 0; index < bytes; index++) {
            int next = in.read();
            if (next < 0) throw new IOException("Truncated asset pak header");
            value |= (long) next << (8 * index);
        }
        return value;
    }

    static void readFully(InputStream in, byte[] data) throws IOException {
        int offset = 0;
        while (offset < data.length) {
            int read = in.read(data, offset, data.length - offset);
            if (read < 0) throw new IOException("Truncated asset pak header");
            offset += read;
        }
    }

    static void skipFully(InputStream in, long bytes) throws IOException {
        long remaining = bytes;
        while (remaining > 0) {
            long skipped = in.skip(remaining);
            if (skipped <= 0) {
                if (in.read() < 0) throw new IOException("Truncated asset pak header");
                skipped = 1;
            }
            remaining -= skipped;
        }
    }

    String readAssetText(String path) {
        try (InputStream in = getAssets().open(path)) {
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            byte[] buffer = new byte[8192];
            int count;
            while ((count = in.read(buffer)) != -1) out.write(buffer, 0, count);
            return out.toString("UTF-8").trim();
        } catch (IOException missing) {
            return null;
        }
    }

    String readText(File file) {
        if (!file.isFile()) return null;
        try (InputStream in = new FileInputStream(file)) {
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            byte[] buffer = new byte[8192];
            int count;
            while ((count = in.read(buffer)) != -1) out.write(buffer, 0, count);
            return out.toString("UTF-8").trim();
        } catch (IOException unreadable) {
            return null;
        }
    }

    void deleteTree(File file) throws IOException {
        if (!file.exists()) return;
        if (file.isDirectory()) {
            String[] children = file.list();
            if (children == null) throw new IOException("Read " + file);
            for (String child : children) deleteTree(new File(file, child));
        }
        if (!file.delete() && file.exists()) throw new IOException("Delete " + file);
    }

    void copyTree(File source, File target) throws IOException {
        if (source.isDirectory()) {
            if (!target.isDirectory() && !target.mkdirs()) throw new IOException("Create " + target);
            String[] children = source.list();
            if (children == null) throw new IOException("Read " + source);
            for (String child : children) copyTree(new File(source, child), new File(target, child));
            return;
        }
        if (!target.getParentFile().isDirectory() && !target.getParentFile().mkdirs()) {
            throw new IOException("Create " + target.getParentFile());
        }
        try (InputStream in = new FileInputStream(source); OutputStream out = new FileOutputStream(target)) {
            byte[] buffer = new byte[131072];
            int count;
            while ((count = in.read(buffer)) != -1) out.write(buffer, 0, count);
        }
    }

    void seedBundledSaves(File game) throws IOException {
        File saves = new File(getFilesDir(), "saves/" + game.getName());
        if (saves.isDirectory() && saves.list() != null && saves.list().length > 0) return;
        for (String name : new String[]{"SaveData", "save", "saves"}) {
            File bundled = new File(game, name);
            if (bundled.isDirectory() && bundled.list() != null && bundled.list().length > 0) {
                copyTree(bundled, saves);
                return;
            }
        }
    }

    void copyAssetTree(String path, File target) throws IOException {
        android.content.res.AssetManager assets = getAssets();
        try (InputStream in = assets.open(path)) {
            try (OutputStream out = new FileOutputStream(target)) {
                byte[] buffer = new byte[131072];
                int count;
                while ((count = in.read(buffer)) != -1) out.write(buffer, 0, count);
            }
            return;
        } catch (FileNotFoundException notAFile) {
            // Directory entry; recurse below.
        }
        if (!target.isDirectory() && !target.mkdirs()) throw new IOException("Create " + target);
        String[] children = assets.list(path);
        if (children == null) throw new IOException("Read " + path);
        for (String child : children) copyAssetTree(path + "/" + child, new File(target, child));
    }

    void startIfReady() {
        if (session != 0 || !gameReady || !surfaceReady || surfaceWidth <= 0 || surfaceHeight <= 0 || activeSurface == null || game == null) return;
        String saves = new File(getFilesDir(), "saves/" + new File(game).getName()).getAbsolutePath();
        // The build writes pc2android-l10n.tsv into the staged root; mounting is
        // explicit, so a tree without the artifact keeps the previous request
        // byte for byte.
        File translation = new File(game, "pc2android-l10n.tsv");
        JSONObject request = translation.isFile()
            ? object("game", game, "state_dir", saves, "nls", "auto",
                "translation", translation.getAbsolutePath())
            : object("game", game, "state_dir", saves, "nls", "auto");
        JSONObject result = parse(Native.start(
            request.toString(),
            activeSurface.getSurface(), surfaceWidth, surfaceHeight
        ));
        session = result.optLong("session", 0);
        generation = result.optLong("surface_generation", 0);
        if (result.has("error")) {
            status.setText(result.optString("error"));
            status.setVisibility(View.VISIBLE);
        }
        command(object("op", "pause", "paused", !resumed));
    }

    @Override public void surfaceCreated(SurfaceHolder holder) {
        if (holder == activeSurface) hideSystemBars();
    }

    @Override public void surfaceChanged(SurfaceHolder holder, int format, int width, int height) {
        if (holder != activeSurface) return;
        surfaceWidth = width;
        surfaceHeight = height;
        surfaceReady = true;
        if (session == 0) {
            startIfReady();
            return;
        }
        if (holder.getSurface() == null) return;
        JSONObject result = parse(Native.attach(session, holder.getSurface(), width, height));
        generation = result.optLong("surface_generation", 0);
        if (result.has("error")) {
            status.setText(result.optString("error"));
            status.setVisibility(View.VISIBLE);
        }
    }

    @Override public void surfaceDestroyed(SurfaceHolder holder) {
        if (holder != activeSurface) return;
        surfaceReady = false;
        down = 0;
        padDown = 0;
        if (session != 0 && generation != 0) {
            Native.detach(session, generation);
            generation = 0;
        }
    }

    @Override public boolean onGenericMotionEvent(MotionEvent event) {
        if (session == 0 || event.getActionMasked() != MotionEvent.ACTION_SCROLL) {
            return super.onGenericMotionEvent(event);
        }
        float vertical = event.getAxisValue(MotionEvent.AXIS_VSCROLL);
        if (vertical == 0) return true;
        px = event.getX();
        py = event.getY();
        long wheel = vertical > 0 ? 1L << 47 : 1L << 48;
        command(object("op", "input", "x", px, "y", py, "down", down | wheel));
        command(object("op", "input", "x", px, "y", py, "down", down));
        return true;
    }

    long keyMask(int key) {
        switch (key) {
            case KeyEvent.KEYCODE_ENTER: return 1;
            case KeyEvent.KEYCODE_SPACE: return 2;
            case KeyEvent.KEYCODE_DPAD_LEFT: return 1L << 2;
            case KeyEvent.KEYCODE_DPAD_RIGHT: return 1L << 3;
            case KeyEvent.KEYCODE_DPAD_UP: return 1L << 4;
            case KeyEvent.KEYCODE_DPAD_DOWN: return 1L << 5;
            case KeyEvent.KEYCODE_TAB: return 1L << 6;
            case KeyEvent.KEYCODE_PAGE_UP: return 1L << 23;
            case KeyEvent.KEYCODE_PAGE_DOWN: return 1L << 24;
            case KeyEvent.KEYCODE_SHIFT_LEFT:
            case KeyEvent.KEYCODE_SHIFT_RIGHT: return 1L << 11;
            case KeyEvent.KEYCODE_CTRL_LEFT:
            case KeyEvent.KEYCODE_CTRL_RIGHT: return 1L << 12;
            case KeyEvent.KEYCODE_ESCAPE: return 1L << 19;
            default: return 0;
        }
    }

    @Override public boolean onKeyDown(int key, KeyEvent event) {
        long mask = keyMask(key);
        if (session != 0 && mask != 0) {
            setKey(key, true);
            return true;
        }
        return super.onKeyDown(key, event);
    }

    @Override public boolean onKeyUp(int key, KeyEvent event) {
        long mask = keyMask(key);
        if (session != 0 && mask != 0) {
            setKey(key, false);
            return true;
        }
        return super.onKeyUp(key, event);
    }

    // Hardware keys (onKeyDown/onKeyUp) and the on-screen pad share this single
    // press/release path: same keyMask table, same down-mask frame request.
    void setKey(int key, boolean pressed) {
        long mask = keyMask(key);
        if (session == 0 || mask == 0) return;
        if (pressed) down |= mask;
        else down &= ~mask;
        command(object("op", "input", "x", px, "y", py, "down", down));
    }

    // On-screen keypad. A touch-only phone has no hardware channel for
    // ENTER/DPAD/ESC, so the pad synthesizes the same per-key down-mask frames
    // as the physical keys. The full button table tracks keyMask() bit for bit;
    // assets/input-profile.json selects initial visibility, handle visibility,
    // and the active key subset per game while keeping every enabled key at its
    // deterministic layoutPad cell. Mirrored by scripts/crysirror_pad.py and
    // pinned by tests/test_crysirror_host_input.py.
    static final String[] PAD_IDS = {
        "up", "down", "left", "right", "ok", "esc",
        "ctrl", "shift", "space", "tab", "pgup", "pgdn",
    };
    static final int[] PAD_KEY_CODES = {
        KeyEvent.KEYCODE_DPAD_UP, KeyEvent.KEYCODE_DPAD_DOWN,
        KeyEvent.KEYCODE_DPAD_LEFT, KeyEvent.KEYCODE_DPAD_RIGHT,
        KeyEvent.KEYCODE_ENTER, KeyEvent.KEYCODE_ESCAPE,
        KeyEvent.KEYCODE_CTRL_LEFT, KeyEvent.KEYCODE_SHIFT_LEFT,
        KeyEvent.KEYCODE_SPACE, KeyEvent.KEYCODE_TAB,
        KeyEvent.KEYCODE_PAGE_UP, KeyEvent.KEYCODE_PAGE_DOWN,
    };
    static final String[] PAD_LABELS = {
        "UP", "DOWN", "LEFT", "RIGHT", "OK", "ESC",
        "CTRL", "SHIFT", "SPACE", "TAB", "PGUP", "PGDN",
    };

    static final class PadConfig {
        final String inputClass;
        final String mode;
        final boolean visible;
        final boolean handle;
        final boolean[] enabled;
        final float alpha;
        final float handleAlpha;

        PadConfig(String inputClass, String mode, boolean visible, boolean handle,
                  boolean[] enabled, float alpha, float handleAlpha) {
            this.inputClass = inputClass;
            this.mode = mode;
            this.visible = visible;
            this.handle = handle;
            this.enabled = enabled;
            this.alpha = alpha;
            this.handleAlpha = handleAlpha;
        }

        String enabledKeySummary() {
            StringBuilder out = new StringBuilder();
            for (int i = 0; i < PAD_IDS.length; i++) {
                if (!enabled[i]) continue;
                if (out.length() > 0) out.append(',');
                out.append(PAD_IDS[i]);
            }
            return out.length() > 0 ? out.toString() : "none";
        }
    }

    static float clampPadAlpha(double value, float fallback) {
        if (Double.isNaN(value) || Double.isInfinite(value)) return fallback;
        float clamped = (float) value;
        if (clamped < 0.10f) return 0.10f;
        if (clamped > 1.0f) return 1.0f;
        return clamped;
    }

    static PadConfig parsePadConfig(String json) {
        boolean[] enabled = new boolean[PAD_IDS.length];
        Arrays.fill(enabled, true);
        String inputClass = "default";
        String mode = "full";
        boolean visible = true;
        boolean handle = true;
        float alpha = 0.35f;
        float handleAlpha = 0.35f;
        if (json == null || json.isEmpty()) {
            return new PadConfig(inputClass, mode, visible, handle, enabled, alpha, handleAlpha);
        }
        try {
            JSONObject root = new JSONObject(json);
            inputClass = root.optString("class", "default");
            JSONObject pad = root.optJSONObject("pad");
            if (pad != null) {
                mode = pad.optString("mode", inputClass);
                visible = pad.optBoolean("visible", !"touch".equals(inputClass));
                handle = pad.optBoolean("handle", true);
                alpha = clampPadAlpha(pad.optDouble("alpha", 0.35), 0.35f);
                handleAlpha = clampPadAlpha(
                        pad.optDouble("handle_alpha", visible ? alpha : 0.25),
                        visible ? alpha : 0.25f);
                JSONArray keys = pad.optJSONArray("keys");
                if (keys != null) {
                    Set<String> allowed = new HashSet<>();
                    for (int i = 0; i < keys.length(); i++) {
                        String id = keys.optString(i, "");
                        if (!id.isEmpty()) allowed.add(id);
                    }
                    for (int i = 0; i < PAD_IDS.length; i++) {
                        enabled[i] = allowed.contains(PAD_IDS[i]);
                    }
                }
            } else {
                mode = inputClass;
                visible = !"touch".equals(inputClass);
                handle = true;
                handleAlpha = visible ? alpha : 0.25f;
                JSONArray recommended = root.optJSONArray("recommended_keys");
                if (recommended != null && recommended.length() > 0) {
                    Set<String> allowed = new HashSet<>();
                    for (int i = 0; i < recommended.length(); i++) {
                        String id = recommended.optString(i, "");
                        if (!id.isEmpty()) allowed.add(id);
                    }
                    for (int i = 0; i < PAD_IDS.length; i++) {
                        enabled[i] = allowed.contains(PAD_IDS[i]);
                    }
                }
            }
        } catch (JSONException ignored) {
            return new PadConfig("default", "full", true, true, enabled, 0.35f, 0.35f);
        }
        boolean anyEnabled = false;
        for (boolean item : enabled) {
            if (item) {
                anyEnabled = true;
                break;
            }
        }
        if (!anyEnabled) {
            visible = false;
            handle = false;
        }
        return new PadConfig(inputClass, mode, visible, handle, enabled, alpha, handleAlpha);
    }

    void buildPad(FrameLayout root) {
        PadConfig config = parsePadConfig(readAssetText(ASSET_INPUT_PROFILE));
        Log.i("P2AInput", "class=" + config.inputClass + " mode=" + config.mode
                + " visible=" + config.visible + " handle=" + config.handle
                + " keys=" + config.enabledKeySummary());
        if (!config.visible && !config.handle) {
            padLayer = null;
            padPanel = null;
            padHandle = null;
            padButtons = null;
            padEnabled = null;
            return;
        }
        padEnabled = config.enabled;
        padAlpha = config.alpha;
        padHandleCollapsedAlpha = config.handleAlpha;
        padButtons = new Button[PAD_KEY_CODES.length];
        padPanel = new FrameLayout(this);
        for (int index = 0; index < PAD_KEY_CODES.length; index++) {
            Button button = new Button(this);
            final int keyCode = PAD_KEY_CODES[index];
            button.setText(PAD_LABELS[index]);
            button.setFocusable(false);
            button.setSoundEffectsEnabled(false);
            // 格宽只有 unit：默认按钮内边距会把 CTRL 挤成 "CT"，去掉边距并
            // 缩字号让四字母标签完整可见。
            button.setPadding(0, 0, 0, 0);
            button.setAllCaps(false);
            button.setVisibility(padEnabled[index] ? View.VISIBLE : View.GONE);
            button.setOnTouchListener((target, event) -> {
                int action = event.getActionMasked();
                if (action == MotionEvent.ACTION_DOWN) {
                    target.setPressed(true);
                    padPress(keyCode, true);
                } else if (action == MotionEvent.ACTION_UP || action == MotionEvent.ACTION_CANCEL) {
                    target.setPressed(false);
                    padPress(keyCode, false);
                }
                return true;
            });
            padPanel.addView(button, new FrameLayout.LayoutParams(0, 0));
            padButtons[index] = button;
        }
        padPanel.setAlpha(padAlpha);
        padPanel.setVisibility(config.visible ? View.VISIBLE : View.GONE);
        padHandle = new Button(this);
        padHandle.setText("KEY");
        padHandle.setFocusable(false);
        padHandle.setSoundEffectsEnabled(false);
        padHandle.setAlpha(config.visible ? padAlpha : padHandleCollapsedAlpha);
        padHandle.setVisibility(config.handle ? View.VISIBLE : View.GONE);
        padHandle.setOnLongClickListener(target -> {
            togglePad();
            return true;
        });
        padLayer = new PadLayer(this);
        padLayer.addView(padPanel, new FrameLayout.LayoutParams(-1, -1));
        padLayer.addView(padHandle, new FrameLayout.LayoutParams(0, 0));
        root.addView(padLayer, new FrameLayout.LayoutParams(-1, -1));
    }

    // ACTION_DOWN sets the key bit, ACTION_UP/CANCEL clears it, so one tap is a
    // press frame plus a release frame, exactly like the physical key pair.
    void padPress(int key, boolean pressed) {
        long mask = keyMask(key);
        if (session == 0 || mask == 0) return;
        if (pressed) padDown |= mask;
        else padDown &= ~mask;
        setKey(key, pressed);
    }

    void releasePadKeys() {
        if (padDown == 0) return;
        long held = padDown;
        padDown = 0;
        down &= ~held;
        if (session != 0) command(object("op", "input", "x", px, "y", py, "down", down));
    }

    void togglePad() {
        if (padPanel == null) return;
        boolean show = padPanel.getVisibility() != View.VISIBLE;
        if (!show) releasePadKeys();
        padPanel.setVisibility(show ? View.VISIBLE : View.GONE);
        if (padHandle != null) {
            padHandle.setAlpha(show ? padAlpha : padHandleCollapsedAlpha);
        }
        if (show && padLayer != null && padLayer.getWidth() > 0 && padLayer.getHeight() > 0) {
            padLayer.requestLayout();
        }
    }

    // Deterministic geometry in view pixels, integer division only: button side
    // 9% of the short edge, gap 1/4 of that, margins 2% of width / 3% of height.
    // The harness recomputes tap points from the same fractions (README).
    void layoutPad(int w, int h) {
        if (padPanel == null || padButtons == null) return;
        int m = Math.min(w, h);
        int unit = 9 * m / 100;
        int gap = unit / 4;
        int mx = 2 * w / 100;
        int my = 3 * h / 100;
        int c0 = mx, c1 = mx + unit + gap, c2 = mx + 2 * (unit + gap);
        int r0 = h - my - 3 * unit - 2 * gap, r1 = r0 + unit + gap, r2 = r0 + 2 * (unit + gap);
        int right = w - mx - unit, bottom = h - my - unit;
        int[][] cells = {
            {c1, r0}, {c1, r2}, {c0, r1}, {c2, r1},          // UP DOWN LEFT RIGHT
            {right - unit - gap, bottom}, {right, bottom},   // OK ESC
            {mx, my}, {mx + unit + gap, my}, {mx + 2 * (unit + gap), my},
            {mx + 3 * (unit + gap), my}, {mx + 4 * (unit + gap), my},
            {mx + 5 * (unit + gap), my},                     // CTRL SHIFT SPACE TAB PGUP PGDN
        };
        if (padPanel.getVisibility() != View.GONE) {
            int buttonSpec = View.MeasureSpec.makeMeasureSpec(unit, View.MeasureSpec.EXACTLY);
            for (int index = 0; index < padButtons.length; index++) {
                if (padButtons[index].getVisibility() == View.GONE) continue;
                FrameLayout.LayoutParams params = new FrameLayout.LayoutParams(unit, unit);
                params.leftMargin = cells[index][0];
                params.topMargin = cells[index][1];
                padButtons[index].setLayoutParams(params);
                // 明确尺寸以本趟 onLayout 的直接 measure+layout() 为准：首趟遍历里
                // setLayoutParams 发生在测量之后，子视图会停在 (0,0) 尺寸。
                padButtons[index].measure(buttonSpec, buttonSpec);
                padButtons[index].layout(cells[index][0], cells[index][1],
                        cells[index][0] + unit, cells[index][1] + unit);
                padButtons[index].setTextSize(TypedValue.COMPLEX_UNIT_PX, unit * 0.22f);
            }
        }
        int handleSide = 7 * m / 100;
        if (padHandle != null && padHandle.getVisibility() != View.GONE) {
            FrameLayout.LayoutParams handle = new FrameLayout.LayoutParams(handleSide, handleSide);
            handle.leftMargin = w - mx - handleSide;
            handle.topMargin = my;
            padHandle.setLayoutParams(handle);
            int handleSpec = View.MeasureSpec.makeMeasureSpec(handleSide, View.MeasureSpec.EXACTLY);
            padHandle.measure(handleSpec, handleSpec);
            padHandle.layout(w - mx - handleSide, my,
                    w - mx - handleSide + handleSide, my + handleSide);
            padHandle.setTextSize(TypedValue.COMPLEX_UNIT_PX, handleSide * 0.3f);
        }
    }

    final class PadLayer extends FrameLayout {
        PadLayer(android.content.Context context) {
            super(context);
        }

        // onLayout 而不是 onSizeChanged：尺寸设置必须发生在子视图测量之后，
        // 同趟 layout() 直接生效（模拟器实测：onSizeChanged 里设参，首趟后
        // 子视图停留 0x0，12 键全不可见也不可点）。
        @Override protected void onLayout(boolean changed, int l, int t, int r, int b) {
            super.onLayout(changed, l, t, r, b);
            layoutPad(r - l, b - t);
        }
    }

    @Override protected void onPause() {
        resumed = false;
        down = 0;
        padDown = 0;
        command(object("op", "pause", "paused", true));
        super.onPause();
    }

    @Override protected void onResume() {
        super.onResume();
        resumed = true;
        hideSystemBars();
        command(object("op", "pause", "paused", false));
    }

    @Override public void onWindowFocusChanged(boolean hasFocus) {
        super.onWindowFocusChanged(hasFocus);
        if (hasFocus) hideSystemBars();
    }

    @Override protected void onDestroy() {
        main.removeCallbacks(poll);
        if (session != 0) {
            if (generation != 0) Native.detach(session, generation);
            Native.destroy(session);
        }
        io.shutdownNow();
        super.onDestroy();
    }

    // targetSdk 36 turns predictive back on by default: without this registration the
    // platform finishes the Activity on BACK and the key never reaches the engine
    // (2026-12-08 Pasture four-plane run: BACK put the launcher on top).
    void registerBackHandler() {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.TIRAMISU) return;
        backCallback = this::onBackInvoked;
        getOnBackInvokedDispatcher().registerOnBackInvokedCallback(
                android.window.OnBackInvokedDispatcher.PRIORITY_DEFAULT, backCallback);
    }

    // BACK carries no InputFrame bit, so it is the shared cancel pulse: MOUSE_RIGHT
    // (1<<17) for one input call, then the held mask back, so BACK never drops a key
    // or touch that is still down.
    void pulseBack() {
        long held = down;
        command(object("op", "input", "x", px, "y", py, "down", held | (1L << 17)));
        command(object("op", "input", "x", px, "y", py, "down", held));
    }

    // Predictive back (API 33+, default at targetSdk 36) routes BACK to the dispatcher
    // and stops calling onBackPressed, so this callback is the delivered path; the
    // override below stays for pre-33 and for a platform that ignores the flag. A
    // session keeps BACK as game input; with no session it stays the platform's exit.
    void onBackInvoked() {
        if (session == 0) {
            finish();
            return;
        }
        pulseBack();
    }

    @Override public void onBackPressed() {
        if (session != 0) {
            pulseBack();
            return;
        }
        super.onBackPressed();
    }
}

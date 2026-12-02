#!/usr/bin/env python3
"""pc2android: package HTML5 / RPG Maker MV/MZ / Electron games into a single Android APK.

Usage:
    python3 pc2android.py /path/to/game

Missing JDK, Android SDK components, Gradle, Chrome for Testing and Python
dependencies are installed automatically into ~/.pc2android and verified.
Exit code 0 means the APK passed build verification and the local preflight.
"""
import argparse
import base64
import hashlib
import http.server
import io
import json
import math
import mimetypes
import os
import platform
import re
import shutil
import socket
import struct
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import types
import urllib.parse
import urllib.request
import zipfile
from xml.sax.saxutils import escape
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))
from localization import LocalizationCatalog
from localization_dispatch import localize_game
from qlie_localization import localize_qlie_game

WEB_DIRS = ['audio', 'data', 'effects', 'fonts', 'icon', 'img', 'locales', 'models', 'css', 'credits.html']
BACKUP_PATTERNS = ('*.bak*', '*.before-*', '.mz-timeline-backups', '_backup_*')
CRYSIRROR_IGNORE = ('.git', '.DS_Store', '__MACOSX', '*.zip', '*.xlsx', 'UnInstall.exe', 'エンジン設定.exe')
QLIE_CONFIG_MARKER = 'QLIE l2 permits an empty thumb'
QLIE_CONFIG_POSITION_MARKER = 'let mut position = o.position;'
CRYSIRROR_AUDIO_QUEUE_MARKER = 'Mobile session ticks are bursty'
CRYSIRROR_AUDIO_CATCHUP_MARKER = 'audio_remainder_us = elapsed_us % 1000;'
CRYSIRROR_QLIE_EXTERNAL_MARKER = 'pub external_scale: [f32; 32],'
CRYSIRROR_SNAPSHOT_MARKER = 'pub const MAX_SNAPSHOT_NESTING: usize = 8;'
LEGACY_QLIE_TRANSLATION_MARKER = 'const TRANSLATION_FILE: &str = "qlie-translations.json";'
CRYSIRROR_QLIE_POSITION_TARGET_MARKER = 'for (i, value) in self.objects[&id].position.into_iter().enumerate() {'
CRYSIRROR_QLIE_BUTTON_MARKER = 'fn pending_system_button(&self) -> bool {'
CRYSIRROR_QLIE_COLLISION_PLACEHOLDER_MARKER = 'fn collision_placeholder(&mut self, quad:'
CRYSIRROR_QLIE_INPUT_THREAD_MARKER = 'let poll_thread = self.input_thread();'
CRYSIRROR_QLIE_SYSTEM_CLEANUP_MARKER = 'if let Some(object) = self.objects.remove(&id) {'
CRYSIRROR_QLIE_SOUND_FALLBACK_MARKER = '// Some QLIE scripts replace a window sound before the'
TOOLCHAIN_HOME = Path(os.environ.get('PC2ANDROID_HOME') or (Path.home() / '.pc2android')).expanduser()
REMEDIATION = []
NEG_ZERO = '__PC2ANDROID_NEG_ZERO__'


def record_remediation(message):
    REMEDIATION.append(message)
    print(f'[remediation] {message}', flush=True)

COMPAT_JS = r'''(function () {
    'use strict';
    function urlPath(value) {
        return String(value || '').replace(/^file:\/\//, '');
    }
    function xhr(path, method) {
        const request = new XMLHttpRequest();
        request.open(method || 'GET', urlPath(path), false);
        try {
            request.send();
            return { status: request.status, text: request.responseText || '' };
        } catch (error) {
            return { status: 0, text: '' };
        }
    }
    function exists(path) {
        const result = xhr(path, 'HEAD');
        return result.status > 0 && result.status < 400;
    }
    function dirname(path) {
        const value = urlPath(path).replace(/\\/g, '/');
        const index = value.lastIndexOf('/');
        return index < 0 ? '.' : index === 0 ? '/' : value.slice(0, index);
    }
    function join() {
        const parts = Array.from(arguments).filter(value => value !== undefined && value !== null && value !== '');
        if (!parts.length) return '.';
        return parts.join('/').replace(/\/{2,}/g, '/');
    }
    let assetIndexCache = null;
    function assetIndex() {
        if (assetIndexCache === null) {
            const files = new Set();
            const dirs = new Set();
            let available = false;
            try {
                const response = xhr('asset-index.json', 'GET');
                if (response.status >= 200 && response.status < 400) {
                    JSON.parse(response.text).forEach(function (path) {
                        files.add(path);
                        const parts = path.split('/');
                        for (let i = 1; i < parts.length; i++) {
                            dirs.add(parts.slice(0, i).join('/'));
                        }
                    });
                    available = true;
                }
            } catch (error) {
                available = false;
            }
            assetIndexCache = { files: files, dirs: dirs, available: available };
        }
        return assetIndexCache;
    }
    function assetPath(value) {
        return urlPath(value).replace(/\\/g, '/').replace(/^\.\//, '').replace(/^\/+/, '');
    }
    function assetExists(path) {
        const index = assetIndex();
        // Packages without a manifest keep the permissive shim behaviour.
        if (!index.available) return true;
        const value = assetPath(path);
        return index.files.has(value) || index.dirs.has(value);
    }
    const fs = {
        constants: { R_OK: 4, W_OK: 2, X_OK: 1, F_OK: 0 },
        accessSync: function (path) {
            if (!assetExists(path)) {
                const error = new Error('ENOENT: no such file or directory, access ' + path);
                error.code = 'ENOENT';
                throw error;
            }
        },
        existsSync: exists,
        readFileSync: function (path) { return xhr(path, 'GET').text; },
        readdirSync: function () { return []; },
        statSync: function () {
            return { isFile: function () { return true; }, isDirectory: function () { return false; } };
        },
        writeFileSync: function () {},
        mkdirSync: function () {},
        renameSync: function () {},
        unlinkSync: function () {},
        writeFile: function (path, data, callback) {
            if (typeof callback === 'function') callback(null);
        },
        mkdir: function (path, options, callback) {
            if (typeof callback === 'function') callback(null);
        },
        createReadStream: function () { return { pipe: function () {} }; },
        createWriteStream: function () {
            return { write: function () {}, end: function () {} };
        },
        promises: {
            mkdir: async function () {},
            writeFile: async function () {},
            readFile: async function (path) { return xhr(path, 'GET').text; }
        }
    };
    window.require = function (name) {
        if (name === 'fs') return fs;
        if (name === 'path') return { dirname: dirname, join: join, resolve: join, sep: '/' };
        if (name === 'child_process') return { exec: function () {} };
        if (name === 'os') return { platform: function () { return 'android'; }, tmpdir: function () { return '/tmp'; } };
        return {};
    };
    window.process = function () {};
    window.process.mainModule = { filename: 'index.html' };
    window.process.cwd = function () { return '.'; };
    window.process.platform = 'android';
    window.process.env = {};
    window.global = window;
    window.__dirname = '.';
    window.electronApp = {
        reveal: function () {},
        quit: function () {
            if (window.Android && typeof window.Android.quit === 'function') window.Android.quit();
        }
    };
})();
'''

ELECTRON_HEAD_MARKUP = '''<base href="../base.asar/"><style id="electron-player-mode-style">html.electron-player-mode,html.electron-player-mode body{width:100%;height:100%;margin:0;overflow:hidden;background:#000}html.electron-player-mode body>header{display:none!important}html.electron-player-mode body>main{width:100%;height:100%;margin:0;padding:0!important}html.electron-player-mode #settings{display:none!important}html.electron-player-mode #preview.view{display:flex!important;align-items:center;justify-content:center;width:100%;height:100%;max-width:none!important;margin:0!important;background:#000}html.electron-player-mode #preview>.wrap{display:flex!important;align-items:center;justify-content:center;width:100%;height:100%;margin:0!important;padding:0!important;border:0!important}html.electron-player-mode #stage.stage{flex:0 0 auto;width:1024px!important;height:830px!important;margin:0!important;aspect-ratio:auto!important;outline:0!important}html.electron-player-mode #preview>.card{display:none!important}html.electron-player-mode #preview>.wrap{transform-origin:center center!important;transform:scale(var(--electron-stage-scale,1))!important}</style>'''

ELECTRON_BOOTSTRAP_JS = r'''(() => {
    const apply = () => {
        document.documentElement.classList.add('electron-player-mode');
        const scale = Math.min(window.innerWidth / 1024, window.innerHeight / 830);
        document.documentElement.style.setProperty('--electron-stage-scale', String(scale));
    };
    if (document.documentElement) apply();
    else document.addEventListener('DOMContentLoaded', apply, { once: true });
})();'''

ELECTRON_START_JS = r'''(() => {
    const applyStageZoom = () => {
        const scale = Math.min(window.innerWidth / 1024, window.innerHeight / 830);
        document.documentElement.style.setProperty('--electron-stage-scale', String(scale));
    };
    window.addEventListener('resize', applyStageZoom, { passive: true });
    let startedFromBootButton = false;
    const bootButton = document.getElementById('v293BootDbg');
    if (bootButton) {
        bootButton.click();
        startedFromBootButton = true;
    }
    if (!startedFromBootButton) {
        document.getElementById('tabP')?.click();
        if (typeof window.v293PlaySplash === 'function') window.v293PlaySplash();
    }
    requestAnimationFrame(() => requestAnimationFrame(() => window.electronApp?.reveal()));
})();'''

NOTICES = '''This application uses compatibility patterns and Android WebView integration approaches from:

1. alabaster-android — https://github.com/moronigranja/alabaster-android (MIT)
2. rpgmaker-to-android — https://github.com/cellicom/rpgmaker-to-android (MIT)
3. Ludens — https://github.com/yoimerdr/ludens (Apache-2.0)
4. AndroidX WebKit — https://github.com/androidx/androidx (Apache-2.0)

The game code, images, audio, and other game assets remain the property of their respective rights holders.
'''

MAIN_ACTIVITY = r'''package app.rpgmport;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.content.res.AssetManager;
import android.content.res.Configuration;
import android.graphics.Color;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.view.WindowManager;
import android.webkit.ConsoleMessage;
import android.webkit.JavascriptInterface;
import android.webkit.RenderProcessGoneDetail;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.TextView;

import androidx.webkit.WebViewAssetLoader;
import androidx.webkit.WebViewCompat;
import androidx.webkit.WebViewFeature;

import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.Collections;

public class MainActivity extends Activity {
    private static final String GAME_URL = "https://appassets.androidplatform.net/__GAME_ENTRY__";
    private static final String GAME_HOST = "appassets.androidplatform.net";
    private static final boolean IS_ELECTRON = __IS_ELECTRON__;
    private static final boolean USE_VIRTUAL_KEYS = __USE_VIRTUAL_KEYS__;

    private FrameLayout root;
    private LinearLayout loadingOverlay;
    private WebView webView;
    private WebViewAssetLoader assetLoader;
    private AlertDialog errorDialog;
    private android.window.OnBackInvokedCallback backCallback;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);

        root = new FrameLayout(this);
        root.setBackgroundColor(Color.BLACK);
        loadingOverlay = new LinearLayout(this);
        loadingOverlay.setOrientation(LinearLayout.VERTICAL);
        loadingOverlay.setGravity(Gravity.CENTER);
        loadingOverlay.setBackgroundColor(Color.BLACK);
        ProgressBar progress = new ProgressBar(this);
        loadingOverlay.addView(progress);
        TextView status = new TextView(this);
        status.setText("正在加载游戏…");
        status.setTextColor(Color.WHITE);
        status.setTextSize(18);
        status.setPadding(0, 32, 0, 0);
        loadingOverlay.addView(status);
        root.addView(loadingOverlay, new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.MATCH_PARENT));
        setContentView(root);
        setImmersiveMode();

        assetLoader = new WebViewAssetLoader.Builder()
                .addPathHandler("/", new WebViewAssetLoader.AssetsPathHandler(this))
                .build();
        createWebView();
        registerBackHandler();
    }

    private void createWebView() {
        webView = new WebView(this);
        webView.setBackgroundColor(Color.BLACK);
        webView.setFocusable(true);
        webView.setFocusableInTouchMode(true);
        webView.setOverScrollMode(View.OVER_SCROLL_NEVER);
        webView.setVerticalScrollBarEnabled(false);
        webView.setHorizontalScrollBarEnabled(false);
        webView.addJavascriptInterface(new AndroidBridge(), "Android");
        if ((getApplicationInfo().flags & android.content.pm.ApplicationInfo.FLAG_DEBUGGABLE) != 0) {
            WebView.setWebContentsDebuggingEnabled(true);
        }

        WebSettings settings = webView.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setDatabaseEnabled(true);
        settings.setMediaPlaybackRequiresUserGesture(false);
        settings.setAllowFileAccess(false);
        settings.setAllowContentAccess(false);
        settings.setSupportZoom(false);
        settings.setBuiltInZoomControls(false);
        settings.setUseWideViewPort(false);
        settings.setLoadWithOverviewMode(false);
        settings.setNeedInitialFocus(true);
        settings.setCacheMode(WebSettings.LOAD_DEFAULT);
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.M) {
            settings.setOffscreenPreRaster(true);
        }

        webView.setWebChromeClient(new WebChromeClient() {
            @Override
            public boolean onConsoleMessage(ConsoleMessage message) {
                android.util.Log.d("RPGMPort", message.message());
                return true;
            }
        });
        webView.setWebViewClient(new GameWebViewClient());
        injectCompatibilityScript();
        root.addView(webView, 0, new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.MATCH_PARENT));
        loadingOverlay.setVisibility(View.VISIBLE);
        webView.loadUrl(GAME_URL);
    }

    private void injectCompatibilityScript() {
        try {
            String script = readAsset("compat.js");
            if (WebViewFeature.isFeatureSupported(WebViewFeature.DOCUMENT_START_SCRIPT)) {
                WebViewCompat.addDocumentStartJavaScript(
                        webView, script, Collections.singleton("https://" + GAME_HOST));
            }
        }
        catch (Exception error) {
            android.util.Log.w("RPGMPort", "Document-start shim unavailable", error);
        }
    }

    private final class GameWebViewClient extends WebViewClient {
        @Override
        public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
            Uri uri = request.getUrl();
            if (!GAME_HOST.equals(uri.getHost())) return null;
            return assetLoader.shouldInterceptRequest(uri);
        }

        @Override
        public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
            Uri uri = request.getUrl();
            if (GAME_HOST.equals(uri.getHost())) return false;
            try {
                startActivity(new Intent(Intent.ACTION_VIEW, uri));
            }
            catch (Exception ignored) {
            }
            return true;
        }

        @Override
        public void onPageStarted(WebView view, String url, android.graphics.Bitmap favicon) {
            if (GAME_URL.equals(url)) loadingOverlay.setVisibility(View.VISIBLE);
        }

        @Override
        public void onPageFinished(WebView view, String url) {
            if (!GAME_URL.equals(url)) return;
            loadingOverlay.setVisibility(View.GONE);
            view.requestFocus();
            if (IS_ELECTRON) {
                try {
                    view.evaluateJavascript(readAsset("electron-start.js"), null);
                }
                catch (IOException error) {
                    android.util.Log.w("RPGMPort", "Electron startup script unavailable", error);
                }
            }
            if (USE_VIRTUAL_KEYS) {
                try {
                    view.evaluateJavascript(readAsset("virtual-keys.js"), null);
                }
                catch (IOException error) {
                    android.util.Log.w("RPGMPort", "Virtual keyboard unavailable", error);
                }
            }
            view.evaluateJavascript(
                    "if (typeof StorageManager !== 'undefined') {"
                            + "StorageManager.isLocalMode = function() { return false; };"
                            + "}", null);
        }

        @Override
        public void onReceivedError(WebView view, WebResourceRequest request, WebResourceError error) {
            if (request.isForMainFrame()) showLoadError(error.getDescription());
        }

        @Override
        public boolean onRenderProcessGone(WebView view, RenderProcessGoneDetail detail) {
            if (view != webView) return false;
            root.post(() -> {
                if (webView != null) {
                    root.removeView(webView);
                    webView.destroy();
                    webView = null;
                }
                createWebView();
            });
            return true;
        }
    }

    private void showLoadError(CharSequence description) {
        if (isFinishing() || isDestroyed()) return;
        if (errorDialog != null && errorDialog.isShowing()) errorDialog.dismiss();
        errorDialog = new AlertDialog.Builder(this)
                .setTitle("游戏加载失败")
                .setMessage(description)
                .setPositiveButton("重试", (dialog, which) -> {
                    if (webView != null) webView.reload();
                })
                .setNegativeButton("退出", (dialog, which) -> finish())
                .setCancelable(false)
                .show();
    }

    private void registerBackHandler() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            backCallback = this::handleBack;
            getOnBackInvokedDispatcher().registerOnBackInvokedCallback(
                    android.window.OnBackInvokedDispatcher.PRIORITY_DEFAULT, backCallback);
        }
    }

    private void handleBack() {
        if (webView == null) {
            finish();
            return;
        }
        String escape = "window.dispatchEvent(new KeyboardEvent('keydown',{key:'Escape',code:'Escape',keyCode:27,which:27,bubbles:true}));"
                + "window.dispatchEvent(new KeyboardEvent('keyup',{key:'Escape',code:'Escape',keyCode:27,which:27,bubbles:true}));";
        webView.evaluateJavascript(escape, null);
    }

    @Override
    public void onBackPressed() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU) {
            super.onBackPressed();
        }
        else handleBack();
    }

    private String readAsset(String name) throws IOException {
        AssetManager assets = getAssets();
        try (InputStream input = assets.open(name);
             ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[8192];
            int count;
            while ((count = input.read(buffer)) != -1) output.write(buffer, 0, count);
            return output.toString(StandardCharsets.UTF_8.name());
        }
    }

    private void setImmersiveMode() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.R) {
            getWindow().setDecorFitsSystemWindows(false);
            WindowInsetsController controller = getWindow().getInsetsController();
            if (controller != null) {
                controller.hide(WindowInsets.Type.systemBars());
                controller.setSystemBarsBehavior(WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
            }
        }
        else {
            getWindow().getDecorView().setSystemUiVisibility(
                    View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY
                            | View.SYSTEM_UI_FLAG_FULLSCREEN
                            | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                            | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN
                            | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION);
        }
    }

    @Override
    public void onConfigurationChanged(Configuration newConfig) {
        super.onConfigurationChanged(newConfig);
        setImmersiveMode();
    }

    @Override
    protected void onResume() {
        super.onResume();
        if (webView != null) webView.onResume();
    }

    @Override
    protected void onPause() {
        if (webView != null) webView.onPause();
        super.onPause();
    }

    @Override
    protected void onDestroy() {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU && backCallback != null) {
            getOnBackInvokedDispatcher().unregisterOnBackInvokedCallback(backCallback);
        }
        if (errorDialog != null && errorDialog.isShowing()) errorDialog.dismiss();
        if (webView != null) {
            root.removeView(webView);
            webView.destroy();
            webView = null;
        }
        super.onDestroy();
    }

    private final class AndroidBridge {
        @JavascriptInterface
        public void quit() {
            runOnUiThread(MainActivity.this::finish);
        }
    }
}
'''


def run(command, env=None, cwd=None):
    print('+ ' + ' '.join(map(str, command)), flush=True)
    subprocess.run(list(map(str, command)), check=True, env=env, cwd=cwd)


def game_root(source):
    source = source.resolve()
    if (source / 'data_Win').is_dir():
        return source / 'data_Win'
    if (source / 'www').is_dir():
        return source / 'www'
    return source


def detect_crysirror_engine(source):
    root = game_root(source)

    def has(name):
        return (root / name).is_file()

    def has_any(pattern):
        return any(root.glob(pattern))

    signatures = [
        ('KiriKiri', has_any('*.xp3')),
        ('QLIE', ((root / 'GameData').is_dir() and any((root / 'GameData').glob('data*.pack')))
            or has('system/etc/game.dat')),
        ('Siglus', has('Gameexe.dat') or (has('Gameexe.ini') and has('Scene.pck'))),
        ('RealLive', has('Gameexe.ini') and has('Seen.txt')),
        ('AVG32', has_any('*.pdt') and has('SAVE.INI')),
        ('BGI/Ethornell', has('system.arc') or ((root / 'Install').is_dir() and any((root / 'Install').rglob('*.arc')))),
        ('SoftPAL', has('archive.dat') and has('Script.src')),
        ('RFVP', has_any('*.hcb')),
        ('NScripter', has('nscript.dat') or (has('0.txt') and has_any('*.nsa'))),
        ('Circus', has_any('*.crxg') or has_any('*.xpcm')),
        ('CatSystem2', has_any('*.int') and has_any('*.cst')),
        ('Majiro', has('start.mjo') or (has_any('*.mjo') and has_any('*.arc'))),
        ('AliceSoft System 4', has('System40.ini') or has('AliceStart.ini')),
        ('System-NNN', has('spt/sys.spt') or has('init2/game.fxf')),
        ('SugarPot', has('start.scr') and has('title.scr')),
        ('codeX RScript', has('APINI') and (has_any('*.gsc') or has_any('*.lwg'))),
        ('N-System', has('start.msd') and (has_any('*.mgd') or has_any('*.fjsys'))),
        ('N2System', has('nss.npa') and has('system.npa')),
        ('Malie', has('malie.ini') and has('data1.dat')),
        ('WillPlus/AdvHD', has_any('*.ws2') and has_any('*.arc')),
        ('CMVS', has('cmvs.cfg') or has('cvns.cfg') or has('cmvs.exe') or has('cvns.exe')),
        ('ExHibit', has('ExHIBIT.ini')),
        ('minori', has('scr.paz')),
        ('CVNS', has('cvns.cfg') and (has_any('*.pss0') or has_any('*.cpz1'))),
        ('CM3D2', (root / 'CM3D2x64_Data').is_dir() and (root / 'GameData').is_dir()
            and any((root / 'GameData').glob('*.arc'))),
        ('COM3D2', (root / 'COM3D2x64_Data/globalgamemanagers').is_file() and has('paths.dat')),
        ('AmanatsuLocation', (root / 'AmanatsuLocation_Data').is_dir() and (root / 'lib').is_dir()
            and has('GameAssembly.dll') and (root / 'AmanatsuLocation_Data/globalgamemanagers').is_file()),
        ('KiriKiri plugins', has('DLL/wuvorbis.dll') or has('DLL/TheoraLib.dll')),
    ]
    for _, matched in signatures:
        if matched:
            return 'crysirror'
    return None


def detect_engine(source):
    root = game_root(source)
    try:
        from godot_backend import detect_godot_source
    except ImportError:
        from .godot_backend import detect_godot_source
    if detect_godot_source(source):
        return 'godot'
    crysirror = detect_crysirror_engine(source)
    if crysirror:
        return crysirror
    if (root / 'js/rmmz_core.js').is_file():
        return 'rmmz'
    if (root / 'js/rpg_core.js').is_file():
        return 'rmmv'
    if (root / 'app.asar').is_file() or (source / 'Data/resources/base.asar').is_file():
        return 'electron'
    if (root / 'package.json').is_file() and (root / 'index.html').is_file():
        return 'nwjs'
    if (root / 'Game.exe').is_file():
        return 'windows'
    return 'unknown'


def find_crysirror_source(explicit=None):
    candidates = [
        Path(explicit).expanduser() if explicit else None,
        Path(os.environ['CRYSIRROR_SOURCE']).expanduser() if os.environ.get('CRYSIRROR_SOURCE') else None,
        TOOLCHAIN_HOME / 'crysirror',
    ]
    for candidate in candidates:
        if not candidate:
            continue
        path = candidate.resolve()
        if (path / 'crates/crysirror-mobile').is_dir() and (path / 'Cargo.toml').is_file():
            return path
    raise RuntimeError(
        'CrySirror source not found. Clone https://github.com/xmoezzz/CrySirror.git '
        'into ~/.pc2android/crysirror, set CRYSIRROR_SOURCE, or pass --crysirror-source.'
    )


def rust_version(env=None):
    try:
        output = subprocess.check_output(['rustc', '--version'], text=True, stderr=subprocess.STDOUT, timeout=30, env=env)
    except (OSError, subprocess.SubprocessError):
        return (0, 0)
    match = re.search(r'rustc (\d+)\.(\d+)', output)
    return (int(match.group(1)), int(match.group(2))) if match else (0, 0)


def _replace_patch(text, old, new, path):
    old_count = text.count(old)
    new_count = text.count(new)
    if old_count == 1 and new_count == 0:
        return text.replace(old, new, 1)
    if old_count == 0 and new_count == 1:
        return text
    raise RuntimeError(f'CrySirror source patch does not match {path}')


def patch_crysirror_qlie_config(source):
    render = Path(source) / 'crates/crysirror-qlie/src/adapter/render.rs'
    bar = Path(source) / 'crates/crysirror-qlie/src/adapter/objects/bar.rs'
    render_text = render.read_text(encoding='utf-8')
    bar_text = bar.read_text(encoding='utf-8')
    original_render = render_text
    original_bar = bar_text
    replacements = (
        (
            '        let thumb_id = child("thumb").context("QLIE scrollbar has no thumb resource")?;',
            '        let thumb_id = child("thumb");',
        ),
        (
            '''        let now = vm.visual_time(bar.thread, bar.started, host_now);
        let child = |part: &str| {
            bar.properties
                .get(&format!("bar/{part}_id"))
                .and_then(|v| v.first())
                .map(Value::text)
        };
        let thumb_id = child("thumb");
        let track_id = child("track").context("QLIE scrollbar has no track resource")?;
        let fill_id = child("fill");
        if !bar.visible {
            if bar.ui_registered {
                ui.push(json!({"op":"set_visible","id":bar.layer,"visible":false}));
            }
            continue;
        }''',
            '''        if !bar.visible {
            if bar.ui_registered {
                ui.push(json!({"op":"set_visible","id":bar.layer,"visible":false}));
            }
            continue;
        }
        let now = vm.visual_time(bar.thread, bar.started, host_now);
        let child = |part: &str| {
            bar.properties
                .get(&format!("bar/{part}_id"))
                .and_then(|v| v.first())
                .map(Value::text)
        };
        let thumb_id = child("thumb");
        let track_id = child("track").context("QLIE scrollbar has no track resource")?;
        let fill_id = child("fill");''',
        ),
        (
            '''        let thumb = image_extent(
            vm.objects
                .get(&thumb_id)
                .context("QLIE scrollbar thumb object")?,
        );''',
            '''        // QLIE l2 permits an empty thumb; retain track/fill and slider input.
        let thumb = match thumb_id.as_deref() {
            Some(id) => image_extent(
                vm.objects
                    .get(id)
                    .context("QLIE scrollbar thumb object")?,
            ),
            None => [0., 0.],
        };''',
        ),
        (
            '            (Some(thumb_id), thumb_position, 10, false),',
            '            (thumb_id, thumb_position, 10, false),',
        ),
    )
    for old, new in replacements:
        render_text = _replace_patch(render_text, old, new, render)
    bar_text = _replace_patch(
        bar_text,
        '''            "?p" => {
                for (i, value) in self.objects[id].position.into_iter().enumerate() {
                    m.result(i, Value::Int(value));
                }
            }''',
        '''            "?p" => {
                let o = &self.objects[id];
                let mut position = o.position;
                if o.created {
                    let layer: serde_json::Value = serde_json::from_slice(
                        &h.query_engine(self.client, EngineQuery::Layer(o.layer))?,
                    )?;
                    position[0] =
                        layer["rect"][0].as_f64().context("QLIE position query X")? as i32;
                    position[1] =
                        layer["rect"][1].as_f64().context("QLIE position query Y")? as i32;
                }
                for (i, value) in position.into_iter().enumerate() {
                    m.result(i, Value::Int(value));
                }
            }''',
        bar,
    )
    if render_text != original_render:
        render.write_text(render_text, encoding='utf-8')
    if bar_text != original_bar:
        bar.write_text(bar_text, encoding='utf-8')


def patch_crysirror_qlie_position_semantics(source):
    objects = Path(source) / 'crates/crysirror-qlie/src/adapter/objects.rs'
    text = objects.read_text(encoding='utf-8')
    old = '''                "?p" => {
                    let o = &self.objects[&id];
                    let mut position = o.position;
                    if o.created {
                        let layer: serde_json::Value = serde_json::from_slice(
                            &h.query_engine(self.client, EngineQuery::Layer(o.layer))?,
                        )?;
                        position[0] =
                            layer["rect"][0].as_f64().context("QLIE position query X")? as i32;
                        position[1] =
                            layer["rect"][1].as_f64().context("QLIE position query Y")? as i32;
                    }
                    for (i, value) in position.into_iter().enumerate() {
                        m.result(i, Value::Int(value));
                    }
                }'''
    new = '''                "?p" => {
                    for (i, value) in self.objects[&id].position.into_iter().enumerate() {
                        m.result(i, Value::Int(value));
                    }
                }'''
    if CRYSIRROR_QLIE_POSITION_TARGET_MARKER in text:
        if old in text:
            raise RuntimeError(f'CrySirror source patch marker collision {objects}')
        return
    objects.write_text(_replace_patch(text, old, new, objects), encoding='utf-8')


def patch_crysirror_qlie_button_dispatch(source):
    adapter = Path(source) / 'crates/crysirror-qlie/src/adapter.rs'
    render = Path(source) / 'crates/crysirror-qlie/src/adapter/render.rs'
    text = adapter.read_text(encoding='utf-8')
    render_text = render.read_text(encoding='utf-8')
    original = text
    original_render = render_text
    if CRYSIRROR_QLIE_BUTTON_MARKER not in text:
        text = _replace_patch(
            text,
            '''    fn run(&mut self, h: &mut dyn HostServices, budget: u32) -> Result<VmYield> {
        if self.random.is_none() {''',
            '''    fn pending_system_button(&self) -> bool {
        self.button_callbacks
            .front()
            .and_then(|id| self.objects.get(id))
            .is_some_and(|object| {
                object
                    .properties
                    .get("us")
                    .and_then(|values| values.get(2))
                    .map(Value::text)
                    .is_none_or(|file| !file.eq_ignore_ascii_case("self"))
            })
    }
    fn run(&mut self, h: &mut dyn HostServices, budget: u32) -> Result<VmYield> {
        if self.random.is_none() {''',
            adapter,
        )
    gate_marker = 'let system_button_pending = self.pending_system_button();'
    old_gate = '''            if self.frame_event.is_none()
                && self.cross_host.is_none()
                && self.last_frame_event != Some(h.now_ms())'''
    new_gate = '''            let system_button_pending = self.pending_system_button();
            if (self.frame_event.is_none() || system_button_pending)
                && self.cross_host.is_none()
                && (self.last_frame_event != Some(h.now_ms()) || system_button_pending)'''
    if gate_marker in text:
        if old_gate in text:
            raise RuntimeError(f'CrySirror source patch marker collision {adapter}')
    else:
        text = _replace_patch(text, old_gate, new_gate, adapter)
    pending_marker = 'insert("input/pending_click".into(), vec![Value::Int(1)])'
    old_activation = '''                    if button_wait && activated && vm.button_clicked.is_none() {
                        vm.button_clicked = Some(object_id.clone());
                    } else if o.kind == "sbtn" && activated {
                        ensure!(
                            vm.button_callbacks.len() < 256,
                            "QLIE pending button callback budget"
                        );
                        vm.button_callbacks.push_back(object_id.clone());
                    }'''
    new_activation = '''                    if button_wait && activated && vm.button_clicked.is_none() {
                        vm.button_clicked = Some(object_id.clone());
                    } else if activated {
                        if o.kind == "btn" {
                            o.properties
                                .insert("input/pending_click".into(), vec![Value::Int(1)]);
                        } else if o.kind == "sbtn" {
                            ensure!(
                                vm.button_callbacks.len() < 256,
                                "QLIE pending button callback budget"
                            );
                            vm.button_callbacks.push_back(object_id.clone());
                        }
                    }'''
    if pending_marker in render_text:
        if old_activation in render_text:
            raise RuntimeError(f'CrySirror source patch marker collision {render}')
    else:
        render_text = _replace_patch(render_text, old_activation, new_activation, render)
    if text != original:
        adapter.write_text(text, encoding='utf-8')
    if render_text != original_render:
        render.write_text(render_text, encoding='utf-8')


def patch_crysirror_qlie_input_thread(source):
    objects = Path(source) / 'crates/crysirror-qlie/src/adapter/objects.rs'
    text = objects.read_text(encoding='utf-8')
    marker = CRYSIRROR_QLIE_INPUT_THREAD_MARKER
    old_filter = 'o.thread == self.objects[&id].thread'
    anchor = '                    let selected = if op == "gbc" {'
    if marker in text:
        if old_filter in text or anchor not in text:
            raise RuntimeError(f'CrySirror source patch marker collision {objects}')
        return
    if text.count(old_filter) != 3 or text.count(anchor) != 1:
        raise RuntimeError(f'CrySirror source patch does not match {objects}')
    text = text.replace(
        anchor,
        f'                    let poll_thread = self.input_thread();\n{anchor}',
        1,
    ).replace(old_filter, 'o.thread == poll_thread')
    objects.write_text(text, encoding='utf-8')


def patch_crysirror_qlie_system_cleanup(source):
    thread = Path(source) / 'crates/crysirror-qlie/src/adapter/thread.rs'
    text = thread.read_text(encoding='utf-8')
    old = '''        for id in ids {
            let object = self.objects.remove(&id).unwrap();
            self.free_object(h, object)?;
        }'''
    new = '''        for id in ids {
            if let Some(object) = self.objects.remove(&id) {
                self.free_object(h, object)?;
            }
        }'''
    if CRYSIRROR_QLIE_SYSTEM_CLEANUP_MARKER in text:
        if old in text:
            raise RuntimeError(f'CrySirror source patch marker collision {thread}')
        return
    thread.write_text(_replace_patch(text, old, new, thread), encoding='utf-8')


def patch_crysirror_qlie_sound_fallback(source):
    objects = Path(source) / 'crates/crysirror-qlie/src/adapter/objects.rs'
    text = objects.read_text(encoding='utf-8')
    old = '''                    let bundle = self
                        .objects
                        .get_mut(&id)
                        .unwrap()
                        .bundle
                        .as_mut()
                        .context("QLIE sound replacement needs animation")?;'''
    new = '''                    let Some(bundle) = self
                        .objects
                        .get_mut(&id)
                        .unwrap()
                        .bundle
                        .as_mut()
                    else {
                        // Some QLIE scripts replace a window sound before the
                        // object has an ABMP animation bundle. The command has
                        // no slot to attach to; keep the VM running and leave
                        // the requested path recorded in `ls/{index}`.
                        return Ok(true);
                    };'''
    if CRYSIRROR_QLIE_SOUND_FALLBACK_MARKER in text:
        if old in text:
            raise RuntimeError(f'CrySirror source patch marker collision {objects}')
        return
    objects.write_text(_replace_patch(text, old, new, objects), encoding='utf-8')


def patch_crysirror_qlie_collision_placeholder(source):
    render = Path(source) / 'crates/crysirror-qlie/src/adapter/render.rs'
    text = render.read_text(encoding='utf-8')
    anchor = '''        Ok(frame.quad(&transform,[sample.position[0]-pivot[0],sample.position[1]-pivot[1]],
            [0.,0.,size[0],size[1]],self.canvas.map(|value|value as f32)))
    }
    fn blend_mode(&self,sample:&animation::Sample)->u8 {'''
    helper = '''        Ok(frame.quad(&transform,[sample.position[0]-pivot[0],sample.position[1]-pivot[1]],
            [0.,0.,size[0],size[1]],self.canvas.map(|value|value as f32)))
    }
    fn collision_placeholder(&mut self, quad:[[f32;2];4]) -> Result<()> {
        let plane=crysirror_scene::ui::WidgetHitMask {
            size:[1,1],coverage:Arc::from([255u8]),threshold:1,
            strict_bounds:false,source_from_local:None,regions:Vec::new(),
        };
        if let Some((bounds,mask))=plane.projected_source(quad,[0.,0.,self.canvas[0]as f32,self.canvas[1]as f32])? {
            ensure!(self.collision_regions.len()<256,"QLIE collision region budget");
            self.collision_regions.push((bounds,mask));
        }
        Ok(())
    }
    fn blend_mode(&self,sample:&animation::Sample)->u8 {'''
    pending = '''                    let Some(mask) = self.object.hit_mask_job.as_mut().unwrap().1.try_take()? else {
                        self.collision_pending = true;
                        continue;
                    };'''
    pending_ready = '''                    let Some(mask) = self.object.hit_mask_job.as_mut().unwrap().1.try_take()? else {
                        self.collision_pending = true;
                        self.collision_placeholder(quad)?;
                        continue;
                    };'''
    other_pending = '''                        //coverage as this draw's successful collision result.
                        self.collision_pending = true;
                        continue;
                    }'''
    other_ready = '''                        //coverage as this draw's successful collision result.
                        self.collision_pending = true;
                        self.collision_placeholder(quad)?;
                        continue;
                    }'''
    handler = '''        if collision_pending {
            //A native collision pass publishes one complete table. A subset
            //whose sibling source is pending cannot replace a live gesture.
            o.hit_bounds = previous_hit.0;
            o.hit_mask = previous_hit.1;
            o.hit_world_space = previous_hit.2;
        } else if collision_pass {'''
    ready_handler = '''        if collision_pending {
            //A native collision pass publishes one complete table. A subset
            //whose sibling source is pending cannot replace a live gesture.
            if previous_hit.0.is_some() {
                o.hit_bounds = previous_hit.0;
                o.hit_mask = previous_hit.1;
                o.hit_world_space = previous_hit.2;
            } else if let Some((bounds,mask))=crysirror_scene::ui::WidgetHitMask::union(&collision_regions,
                [0.,0.,vm.config.canvas[0]as f32,vm.config.canvas[1]as f32])? {
                o.hit_bounds=Some(bounds);o.hit_mask=Some(mask);o.hit_world_space=true;
            }
        } else if collision_pass {'''
    if CRYSIRROR_QLIE_COLLISION_PLACEHOLDER_MARKER in text:
        if any(old in text for old in (pending, other_pending, handler)):
            raise RuntimeError(f'CrySirror source patch marker collision {render}')
        return
    for old, new in (
        (anchor, helper),
        (pending, pending_ready),
        (other_pending, other_ready),
        (handler, ready_handler),
    ):
        text = _replace_patch(text, old, new, render)
    render.write_text(text, encoding='utf-8')


def patch_crysirror_qlie_external_values(source):
    animation = Path(source) / 'crates/crysirror-qlie/src/adapter/animation.rs'
    render = Path(source) / 'crates/crysirror-qlie/src/adapter/render.rs'
    animation_text = animation.read_text(encoding='utf-8')
    render_text = render.read_text(encoding='utf-8')
    original_animation = animation_text
    original_render = render_text

    def apply(text, old, new, marker, path):
        if marker in text:
            if old in text:
                raise RuntimeError(f'CrySirror source patch marker collision {path}')
            return text
        return _replace_patch(text, old, new, path)

    animation_text = apply(
        animation_text,
        '''    pub motions: Vec<Motion>,
    pub capture_both: bool,
    /// Header memo (TABMPData+3C), assigned to a list by `mem`.
    pub memo: String,
}''',
        '''    pub motions: Vec<Motion>,
    pub capture_both: bool,
    /// `*value[n]` defaults in the same raw units the script writes through
    /// `exv`; the third field is the display scale applied by the value bank.
    pub external: [f32; 32],
    pub external_scale: [f32; 32],
    /// Header memo (TABMPData+3C), assigned to a list by `mem`.
    pub memo: String,
}''',
        CRYSIRROR_QLIE_EXTERNAL_MARKER,
        animation,
    )
    animation_text = apply(
        animation_text,
        '''        let metadata = r.text()?;
        let capture_both = metadata
            .lines()
            .any(|line| line.trim().eq_ignore_ascii_case("*CaptureFadein=1"));
        let count = r.byte()?;''',
        '''        let metadata = r.text()?;
        let capture_both = metadata
            .lines()
            .any(|line| line.trim().eq_ignore_ascii_case("*CaptureFadein=1"));
        // `*value[n]=default[,unused][,scale]` declares the initial raw value
        // written through `exv` and the scale the animation applies to it.
        let mut external = [0.; 32];
        let mut external_scale = [1.; 32];
        for line in metadata.lines().map(str::trim) {
            let Some(rest) = line.strip_prefix("*value[") else {
                continue;
            };
            let Some((index, rest)) = rest.split_once(']') else {
                continue;
            };
            let Some(rest) = rest.strip_prefix('=') else {
                continue;
            };
            let Ok(index) = index.trim().parse::<usize>() else {
                continue;
            };
            if index >= external.len() {
                continue;
            }
            let fields = rest.split(',').map(str::trim).collect::<Vec<_>>();
            let default = fields[0]
                .parse::<f32>()
                .with_context(|| format!("ABMP external default {line}"))?;
            let scale = fields
                .get(2)
                .filter(|value| !value.is_empty())
                .map_or(Ok(1.), |value| {
                    value
                        .parse::<f32>()
                        .with_context(|| format!("ABMP external scale {line}"))
                })?;
            ensure!(
                default.is_finite() && scale.is_finite(),
                "ABMP external value is not finite"
            );
            external[index] = default;
            external_scale[index] = scale;
        }
        let count = r.byte()?;''',
        'let mut external = [0.; 32];',
        animation,
    )
    animation_text = apply(
        animation_text,
        '''            motions,
            capture_both,
            memo: metadata,
        })''',
        '''            motions,
            capture_both,
            external,
            external_scale,
            memo: metadata,
        })''',
        '''            external,
            external_scale,
            memo: metadata,''',
        animation,
    )
    render_text = apply(
        render_text,
        '''        let mut external = [0.; 32];
        for (index, value) in external.iter_mut().enumerate() {
            if let Some(argument) = self
                .object
                .properties
                .get(&format!("exv/{index}"))
                .and_then(|a| a.first())
            {
                *value = argument
                    .text()
                    .parse::<f32>()
                    .context("QLIE external animation number")?;
                ensure!(
                    value.is_finite(),
                    "QLIE external animation number is not finite"
                );
            }
        }''',
        '''        let mut external = bundle.animation.external;
        for (index, value) in external.iter_mut().enumerate() {
            if let Some(argument) = self
                .object
                .properties
                .get(&format!("exv/{index}"))
                .and_then(|a| a.first())
            {
                *value = argument
                    .text()
                    .parse::<f32>()
                    .context("QLIE external animation number")?;
                ensure!(
                    value.is_finite(),
                    "QLIE external animation number is not finite"
                );
            }
            *value *= bundle.animation.external_scale[index];
        }''',
        'let mut external = bundle.animation.external;',
        render,
    )
    if 'external_scale: [1.; 32],' not in render_text:
        test_literal = '''                capture_both: false,
                memo: String::new(),'''
        if render_text.count(test_literal) == 1:
            render_text = render_text.replace(
                test_literal,
                '''                capture_both: false,
                external: [0.; 32],
                external_scale: [1.; 32],
                memo: String::new(),''',
                1,
            )
    if animation_text != original_animation:
        animation.write_text(animation_text, encoding='utf-8')
    if render_text != original_render:
        render.write_text(render_text, encoding='utf-8')


def patch_crysirror_snapshot_nesting(source):
    layer = Path(source) / 'crates/crysirror-scene/src/layer.rs'
    text = layer.read_text(encoding='utf-8')
    old = '''/// Snapshots may contain snapshot draws (a captured tree that already held a
/// frozen region); renderers rasterize inner payloads first. Bounded so that
/// validation and rasterization recursion stay small.
pub const MAX_SNAPSHOT_NESTING: usize = 3;'''
    new = '''/// Snapshots may contain snapshot draws (a captured tree that already held a
/// frozen region); renderers rasterize inner payloads first. QLIE config/save
/// captures can wrap transition and message snapshots, so keep the recursion
/// bound above that native composition depth.
pub const MAX_SNAPSHOT_NESTING: usize = 8;'''
    if CRYSIRROR_SNAPSHOT_MARKER in text:
        if old in text:
            raise RuntimeError(f'CrySirror source patch marker collision {layer}')
        return
    layer.write_text(_replace_patch(text, old, new, layer), encoding='utf-8')


def patch_crysirror_audio(source):
    output = Path(source) / 'crates/crysirror-audio/src/pcm_output.rs'
    embedded = Path(source) / 'crates/crysirror-desktop/src/app/embedded.rs'
    output_text = output.read_text(encoding='utf-8')
    embedded_text = embedded.read_text(encoding='utf-8')
    original_output = output_text
    original_embedded = embedded_text
    output_text = output_text.replace(
        '// Mobile session ticks are bursty; a larger queue prevents callback underruns.',
        '// Mobile session ticks are bursty; retain two seconds of output to reduce callback underruns.',
        1,
    )
    replacements = (
        (
            'pub const OUTPUT_CAPACITY: usize = OUTPUT_RATE as usize / 4;',
            '''// Mobile session ticks are bursty; retain two seconds of output to reduce callback underruns.
pub const OUTPUT_CAPACITY: usize = OUTPUT_RATE as usize * 2;
#[cfg(target_os = "android")]
const OUTPUT_START_SILENCE: usize = OUTPUT_RATE as usize * 120 / 1000;''',
        ),
        (
            '''            if !tail.iter().flatten().any(|s| s.is_finite() && *s != 0.) {
                return Ok(());
            }
        }
        self.shared.push(frames);''',
            '''            if !tail.iter().flatten().any(|s| s.is_finite() && *s != 0.) {
                return Ok(());
            }
            #[cfg(target_os = "android")]
            self.shared.push(&vec![[0.; 2]; OUTPUT_START_SILENCE]);
        }
        self.shared.push(frames);''',
        ),
    )
    for old, new in replacements:
        output_text = _replace_patch(output_text, old, new, output)
    remainder_var = 'let mut audio_remainder_us = 0u64;'
    legacy_vars = '''        let mut frames = 0u64;
        let mut pointer_activity = None;'''
    if remainder_var in embedded_text:
        if legacy_vars in embedded_text:
            raise RuntimeError(f'CrySirror source patch marker collision {embedded}')
    else:
        embedded_text = _replace_patch(
            embedded_text,
            legacy_vars,
            '''        let mut frames = 0u64;
        let mut audio_remainder_us = 0u64;
        let mut pointer_activity = None;''',
            embedded,
        )
    baseline_clock = '''                let now = Instant::now();
                let ms = now.duration_since(previous).as_millis().min(100) as u64;
                previous = now;'''
    prior_patch_clock = '''                let now = Instant::now();
                let ms = now.duration_since(previous).as_millis().min(2000) as u64;
                previous = now;'''
    stale_clocks = [
        clock for clock in (baseline_clock, prior_patch_clock)
        if clock in embedded_text
    ]
    if CRYSIRROR_AUDIO_CATCHUP_MARKER in embedded_text:
        if stale_clocks:
            raise RuntimeError(f'CrySirror source patch marker collision {embedded}')
    else:
        if len(stale_clocks) != 1:
            raise RuntimeError(f'CrySirror source patch does not match {embedded}')
        embedded_text = embedded_text.replace(
            stale_clocks[0],
            '''                let now = Instant::now();
                let elapsed_us = (now.duration_since(previous).as_micros().min(2_000_000) as u64)
                    .saturating_add(audio_remainder_us);
                previous = now;
                let ms = elapsed_us / 1000;
                audio_remainder_us = elapsed_us % 1000;''',
            1,
        )
    if output_text != original_output:
        output.write_text(output_text, encoding='utf-8')
    if embedded_text != original_embedded:
        embedded.write_text(embedded_text, encoding='utf-8')


def remove_legacy_translation_patch(source):
    source = Path(source)
    message = source / 'crates/crysirror-qlie/src/adapter/message.rs'
    adapter = source / 'crates/crysirror-qlie/src/adapter.rs'
    texts = {
        message: message.read_text(encoding='utf-8') if message.is_file() else '',
        adapter: adapter.read_text(encoding='utf-8') if adapter.is_file() else '',
    }
    if LEGACY_QLIE_TRANSLATION_MARKER not in texts[message]:
        return
    for path in (message, adapter):
        relative = path.relative_to(source).as_posix()
        base = subprocess.check_output(
            ['git', '-C', str(source), 'show', f'HEAD:{relative}'],
        )
        path.write_bytes(base)
    record_remediation('removed the legacy engine-side QLIE translation patch from cached CrySirror source')


def ensure_crysirror_source():
    try:
        source = find_crysirror_source()
    except RuntimeError:
        git = shutil.which('git')
        if not git:
            raise RuntimeError('git is required to fetch the CrySirror source automatically')
        target = TOOLCHAIN_HOME / 'crysirror'
        if target.is_dir():
            shutil.rmtree(target)
        elif target.exists():
            target.unlink()
        target.parent.mkdir(parents=True, exist_ok=True)
        run([git, 'clone', '--depth', '1', 'https://github.com/xmoezzz/CrySirror.git', str(target)])
        source = find_crysirror_source()
    remove_legacy_translation_patch(source)
    patch_crysirror_qlie_config(source)
    patch_crysirror_qlie_position_semantics(source)
    patch_crysirror_qlie_button_dispatch(source)
    patch_crysirror_qlie_input_thread(source)
    patch_crysirror_qlie_system_cleanup(source)
    patch_crysirror_qlie_sound_fallback(source)
    patch_crysirror_qlie_collision_placeholder(source)
    patch_crysirror_qlie_external_values(source)
    patch_crysirror_snapshot_nesting(source)
    patch_crysirror_audio(source)
    return source


def ensure_rust_toolchain():
    if rust_version() >= (1, 95):
        return None
    rustup = shutil.which('rustup')
    if not rustup:
        raise RuntimeError('Rust 1.95+ is required. Install rustup and run: rustup toolchain install 1.95.0')
    run([rustup, 'toolchain', 'install', '1.95.0', '--profile', 'minimal'])
    output = subprocess.check_output(
        [rustup, 'run', '1.95.0', 'rustc', '--version'],
        text=True, stderr=subprocess.STDOUT, timeout=60
    )
    match = re.search(r'rustc (\d+)\.(\d+)', output)
    if not match or (int(match.group(1)), int(match.group(2))) < (1, 95):
        raise RuntimeError('Rust 1.95.0 installation did not produce a usable rustc')
    return '1.95.0'


def install_ndk(sdk, java_home=None):
    import xml.etree.ElementTree as ElementTree
    sdk = Path(sdk)
    base = 'https://dl.google.com/android/repository/'
    curl = shutil.which('curl')
    if not curl:
        raise RuntimeError('curl is required for NDK download')
    result = subprocess.run(
        [curl, '-fsSL', '--max-time', '180', base + 'repository2-3.xml'],
        stdout=subprocess.PIPE, check=True
    )
    root = ElementTree.fromstring(result.stdout)
    host_os = 'macosx' if platform.system() == 'Darwin' else 'linux'
    packages = []
    for package in root.iter():
        if not package.tag.endswith('remotePackage'):
            continue
        path = package.get('path', '')
        if not path.startswith('ndk;'):
            continue
        version = path.split(';', 1)[1]
        if not re.fullmatch(r'\d+(?:\.\d+)+', version):
            continue
        for archive in package.iter():
            if not archive.tag.endswith('archive'):
                continue
            host = next((child.text.strip() for child in archive if child.tag.endswith('host-os')), '')
            if host and host != host_os:
                continue
            complete = next(child for child in archive if child.tag.endswith('complete'))
            meta = {child.tag.split('}')[-1]: (child.text or '').strip() for child in complete}
            packages.append((tuple(int(part) for part in version.split('.')), version, meta))
            break
    if not packages:
        raise RuntimeError('No stable Android NDK found in the Google repository')
    _, version, meta = max(packages, key=lambda item: item[0])
    archive = TOOLCHAIN_HOME / 'downloads' / Path(meta['url']).name
    download_file(base + meta['url'], archive)
    if str(archive.stat().st_size) != meta['size']:
        raise RuntimeError(f'Size mismatch for NDK {version}')
    if hashlib.sha1(archive.read_bytes()).hexdigest() != meta['checksum']:
        raise RuntimeError(f'Checksum mismatch for NDK {version}')
    temp = TOOLCHAIN_HOME / 'downloads' / ('extract-ndk-' + version)
    shutil.rmtree(temp, ignore_errors=True)
    extract_archive(archive, temp)
    archive.unlink(missing_ok=True)
    target = sdk / 'ndk' / version
    shutil.rmtree(target, ignore_errors=True)
    target.parent.mkdir(parents=True, exist_ok=True)
    entries = list(temp.iterdir())
    if len(entries) == 1 and entries[0].is_dir():
        shutil.move(str(entries[0]), target)
    else:
        target.mkdir(parents=True, exist_ok=True)
        for item in entries:
            shutil.move(str(item), target / item.name)
    shutil.rmtree(temp, ignore_errors=True)
    if not (target / 'toolchains/llvm/prebuilt').is_dir():
        raise RuntimeError('NDK install did not produce a usable LLVM toolchain')
    print(f'Installed Android NDK {version} at {target}', flush=True)
    record_remediation(f'installed Android NDK {version}')
    return target

def ensure_ndk(sdk, java_home=None):
    try:
        return find_ndk(sdk)
    except RuntimeError:
        if not sdk:
            raise
        install_ndk(sdk, java_home)
        return find_ndk(sdk)


def find_ndk(sdk):
    candidates = [
        Path(os.environ['ANDROID_NDK_HOME']).expanduser() if os.environ.get('ANDROID_NDK_HOME') else None,
        Path(os.environ['ANDROID_NDK_ROOT']).expanduser() if os.environ.get('ANDROID_NDK_ROOT') else None,
    ]
    if sdk:
        candidates += sorted((Path(sdk) / 'ndk').glob('*'), key=lambda path: path.name, reverse=True)
    for candidate in candidates:
        if not candidate:
            continue
        path = Path(candidate).expanduser()
        if (path / 'toolchains/llvm/prebuilt').is_dir():
            return path.resolve()
    raise RuntimeError(
        'Android NDK not found. Install an NDK with Android Studio/SDK Manager and set ANDROID_NDK_HOME.'
    )


def ensure_cargo_ndk(toolchain=None):
    if (Path.home() / '.cargo/bin/cargo-ndk').is_file():
        return
    try:
        subprocess.check_output(['cargo', 'ndk', '--version'], text=True, stderr=subprocess.STDOUT, timeout=30)
        return
    except (OSError, subprocess.SubprocessError):
        pass
    env = os.environ.copy()
    command = ['cargo', 'install', 'cargo-ndk', '--locked']
    if toolchain:
        command = ['rustup', 'run', toolchain] + command
        env['PATH'] = str(Path.home() / '.cargo/bin') + os.pathsep + env.get('PATH', '')
    run(command, env=env)


def install_gradle9(home):
    archive = home / 'downloads/gradle-9.1.0-bin.zip'
    download_file('https://services.gradle.org/distributions/gradle-9.1.0-bin.zip', archive)
    target = home / 'gradle-9.1.0'
    shutil.rmtree(target, ignore_errors=True)
    extract_archive(archive, home)
    archive.unlink(missing_ok=True)
    binary = target / 'bin/gradle'
    version = gradle_version(binary)
    if not binary.is_file() or not version or tuple(map(int, version.split('.')[:2])) < (9, 1):
        raise RuntimeError('Gradle install did not produce Gradle 9.1+')
    binary.chmod(0o755)
    print(f'Installed Gradle 9.1 at {target}', flush=True)
    record_remediation(f'installed Gradle 9.1 at {target}')
    return binary


def find_gradle9(explicit=None):
    candidates = [
        Path(explicit).expanduser() if explicit else None,
        Path(os.environ['CRYSIRROR_GRADLE']).expanduser() if os.environ.get('CRYSIRROR_GRADLE') else None,
        TOOLCHAIN_HOME / 'gradle-9.1.0/bin/gradle',
        Path('.tools/gradle-9.1.0/bin/gradle').resolve(),
        shutil.which('gradle'),
    ]
    candidates += [
        path
        for path in (Path.home() / '.gradle/wrapper/dists/gradle-9.1.0-bin').glob('*/gradle-9.1.0/bin/gradle')
    ]
    for candidate in candidates:
        if not candidate or not Path(candidate).is_file():
            continue
        version = gradle_version(Path(candidate))
        if version and tuple(map(int, version.split('.')[:2])) >= (9, 1):
            return Path(candidate).expanduser().resolve()
    return install_gradle9(TOOLCHAIN_HOME)


def ensure_sdk_licenses(sdk):
    licenses = Path(sdk) / 'licenses'
    licenses.mkdir(parents=True, exist_ok=True)
    (licenses / 'android-sdk-license').write_text(
        '\n8933bad161af4178b1185d1a37fbf41ea5269c55\n24333f8a63b6825ea9c5514f83c2829b004d1fee\n',
        encoding='utf-8'
    )
    (licenses / 'android-sdk-preview-license').write_text(
        '\n84831b9409646a918e30573bab4c9c91346d8abd\n', encoding='utf-8'
    )


def ensure_crysirror_toolchain(args):
    source = ensure_crysirror_source()
    rust_toolchain = ensure_rust_toolchain()
    ensure_cargo_ndk(rust_toolchain)
    if args.sdk:
        ensure_sdk_licenses(args.sdk)
    ndk = ensure_ndk(args.sdk, args.java_home)
    gradle = find_gradle9(getattr(args, 'crysirror_gradle', None))
    return {'source': source, 'ndk': ndk, 'gradle': gradle, 'rust_toolchain': rust_toolchain}


def remove_backup_files(root):
    for pattern in BACKUP_PATTERNS:
        for path in root.rglob(pattern):
            if path.is_file():
                path.unlink()
            elif path.is_dir():
                shutil.rmtree(path)
    for path in root.rglob('.DS_Store'):
        path.unlink()
    for name in ['tools', 'swiftshader', 'save']:
        directory = root / name
        if directory.is_dir():
            shutil.rmtree(directory)
    for path in root.rglob('*'):
        if path.is_file() and (path.suffix.lower() in ('.exe', '.dll') or path.name in {
            'node.dll', 'nw.dll', 'icudtl.dat', 'snapshot_blob.bin', 'v8_context_snapshot.bin',
            'resources.pak', 'chrome_100_percent.pak', 'chrome_200_percent.pak',
            'nw_100_percent.pak', 'nw_200_percent.pak', 'notification_helper.exe'
        }):
            path.unlink()


def copy_common(source, destination):
    destination.mkdir(parents=True, exist_ok=True)
    for name in WEB_DIRS:
        item = source / name
        if item.is_dir():
            shutil.copytree(item, destination / name, dirs_exist_ok=True, copy_function=copy_file)
        elif item.is_file():
            shutil.copy2(item, destination / name)
    js = source / 'js'
    if js.is_dir():
        # split_large_plugin_images rewrites js/plugins.js in place, so the
        # js tree must not share inodes with the source game.
        shutil.copytree(js, destination / 'js', dirs_exist_ok=True, copy_function=shutil.copy2)
    for name in ['index.html', 'package.json', 'compat.js', 'THIRD_PARTY_NOTICES.txt']:
        item = source / name
        if item.is_file():
            shutil.copy2(item, destination / name)
    remove_backup_files(destination)


def extract_asar(archive, destination):
    destination.mkdir(parents=True, exist_ok=True)
    run(['npx', '--yes', '@electron/asar', 'extract', str(archive), str(destination)])


def stage_electron(source, destination):
    destination.mkdir(parents=True, exist_ok=True)
    base = source / 'Data/resources/base.asar'
    overlay = source / 'Data/resources/app.asar'
    if not overlay.exists():
        overlay = source / 'app.asar'
    if base.exists():
        extract_asar(base, destination / 'base.asar')
    else:
        base = source / 'base.asar'
        if base.exists():
            extract_asar(base, destination / 'base.asar')
    if overlay.exists():
        extract_asar(overlay, destination / 'app.asar')
    if not (destination / 'base.asar').is_dir() and not (destination / 'app.asar').is_dir():
        raise RuntimeError('No base.asar or app.asar content extracted')
    if not (destination / 'base.asar').is_dir():
        raise RuntimeError('Expected base.asar content under base.asar/')
    if not (destination / 'app.asar').is_dir():
        raise RuntimeError('Expected app.asar content under app.asar/')
    overlay_entry = destination / 'app.asar/GameMain.html'
    if overlay_entry.is_file() and '__BSE_APP_DIR__' in overlay_entry.read_text(encoding='utf-8'):
        html = overlay_entry.read_text(encoding='utf-8')
        marker = ELECTRON_HEAD_MARKUP
        if marker not in html:
            html, count = re.subn(r'(<head(?:\s[^>]*)?>)', r'\1' + marker, html, count=1)
            if count != 1:
                raise RuntimeError('Unable to insert static Electron base URL')
            overlay_entry.write_text(html, encoding='utf-8')
    copy_common(source, destination)


def copy_file(source, destination):
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    if not destination.exists():
        os.link(source, destination)


def replace_image_reference(value, target, chunks):
    if isinstance(value, list):
        result = []
        count = 0
        for item in value:
            if item == target:
                result.extend(chunks)
                count += 1
            else:
                replaced, nested = replace_image_reference(item, target, chunks)
                result.append(replaced)
                count += nested
        return result, count
    if isinstance(value, dict):
        result = {}
        count = 0
        for key, item in value.items():
            replaced, nested = replace_image_reference(item, target, chunks)
            result[key] = replaced
            count += nested
        return result, count
    return value, 0


def split_large_plugin_images(assets, max_height=2048):
    plugins_file = assets / 'js/plugins.js'
    system_file = assets / 'data/System.json'
    image_root = assets / 'img/system'
    if not plugins_file.is_file() or not system_file.is_file() or not image_root.is_dir():
        return
    system = json.loads(system_file.read_text(encoding='utf-8'))
    if not system.get('hasEncryptedImages'):
        return
    key = bytes.fromhex(system.get('encryptionKey', ''))
    if len(key) != 16:
        return
    match = re.search(r'var \$plugins\s*=\s*(\[.*\])\s*;?\s*$', plugins_file.read_text(encoding='utf-8'), re.S)
    if not match:
        return
    plugins = json.loads(match.group(1))
    changed = False
    for path in sorted(image_root.rglob('*.png_')):
        raw = path.read_bytes()
        if len(raw) < 40:
            continue
        header = bytearray(raw[:40])
        for index in range(16):
            header[16 + index] ^= key[index]
        if not header[16:24] == b'\x89PNG\r\n\x1a\n':
            continue
        width, height = struct.unpack('>II', header[32:40])
        if height <= max_height:
            continue
        relative = path.relative_to(image_root).as_posix()[:-5]
        chunks = [f'{relative}_part{index:02d}' for index in range((height + max_height - 1) // max_height)]
        refs = 0
        for plugin in plugins:
            parameters = plugin.get('parameters', {})
            for name, value in parameters.items():
                if not isinstance(value, str) or relative not in value:
                    continue
                try:
                    parsed = json.loads(value)
                except json.JSONDecodeError:
                    continue
                replaced, count = replace_image_reference(parsed, relative, chunks)
                if count:
                    parameters[name] = json.dumps(replaced, ensure_ascii=False)
                    refs += count
        if not refs:
            continue
        try:
            from PIL import Image
        except ImportError as error:
            raise RuntimeError('Splitting large plugin images requires Pillow: python3 -m pip install Pillow') from error
        data = bytearray(raw[16:])
        for index in range(16):
            data[index] ^= key[index]
        with Image.open(io.BytesIO(data)) as image:
            for index, top in enumerate(range(0, height, max_height)):
                part = image.crop((0, top, width, min(top + max_height, height)))
                buffer = io.BytesIO()
                part.save(buffer, format='PNG')
                payload = bytearray(buffer.getvalue())
                for offset in range(16):
                    payload[offset] ^= key[offset]
                chunk_path = path.with_name(f'{path.name[:-5]}_part{index:02d}.png_')
                chunk_path.write_bytes(bytes.fromhex('5250474d560000000003010000000000') + payload)
        changed = True
        print(f'Split large plugin image: {relative} {width}x{height} -> {len(chunks)} parts')
    if changed:
        plugins_file.write_text('var $plugins = ' + json.dumps(plugins, ensure_ascii=False, separators=(',', ':')) + ';\n', encoding='utf-8')


def uses_access_sync(assets):
    for path in (assets / 'js').rglob('*.js'):
        text = path.read_text(encoding='utf-8', errors='ignore')
        if '.accessSync(' in text:
            return True
    return False


def write_asset_manifest(assets):
    manifest = assets / 'asset-index.json'
    paths = sorted(
        path.relative_to(assets).as_posix()
        for path in assets.rglob('*')
        if path.is_file() and path != manifest
    )
    manifest.write_text(json.dumps(paths, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    print(f'Asset index: {len(paths)} files')


def entry_path(assets, engine='auto'):
    names = ('app.asar/GameMain.html', 'base.asar/GameMain.html', 'index.html') if engine == 'electron' else ('index.html', 'app.asar/GameMain.html', 'base.asar/GameMain.html')
    for name in names:
        if (assets / name).is_file():
            return name
    raise RuntimeError('No index.html or Electron GameMain.html found')


def write_launcher_icons(app, candidates):
    try:
        from PIL import Image
    except ImportError as error:
        raise RuntimeError('Launcher icon generation requires Pillow: python3 -m pip install Pillow') from error

    def pixel_area(path):
        with Image.open(path) as image:
            return image.width * image.height

    with Image.open(max(candidates, key=pixel_area)) as opened:
        image = opened.convert('RGBA')
    side = min(image.size)
    if image.width != image.height:
        left = (image.width - side) // 2
        top = (image.height - side) // 2
        image = image.crop((left, top, left + side, top + side))
    res = app / 'src/main/res'
    for density, size in {'mdpi': 48, 'hdpi': 72, 'xhdpi': 96, 'xxhdpi': 144, 'xxxhdpi': 192}.items():
        directory = res / f'mipmap-{density}'
        directory.mkdir(parents=True, exist_ok=True)
        scaled = image.resize((size, size), Image.LANCZOS)
        scaled.save(directory / 'ic_launcher.png')
        scaled.save(directory / 'ic_launcher_round.png')
    foreground_size = 432
    safe_size = 280
    foreground = Image.new('RGBA', (foreground_size, foreground_size), (0, 0, 0, 0))
    offset = (foreground_size - safe_size) // 2
    foreground.alpha_composite(image.resize((safe_size, safe_size), Image.LANCZOS), (offset, offset))
    (res / 'mipmap-xxxhdpi').mkdir(parents=True, exist_ok=True)
    foreground.save(res / 'mipmap-xxxhdpi/ic_launcher_foreground.png')
    from collections import Counter
    opaque = [pixel for pixel in image.getdata() if pixel[3] > 200]
    if opaque:
        buckets = Counter((pixel[0] // 16, pixel[1] // 16, pixel[2] // 16) for pixel in opaque)
        bucket = buckets.most_common(1)[0][0]
        members = [pixel for pixel in opaque if (pixel[0] // 16, pixel[1] // 16, pixel[2] // 16) == bucket]
        background = tuple(sum(pixel[index] for pixel in members) // len(members) for index in range(3))
    else:
        background = (255, 255, 255)
    (res / 'values').mkdir(parents=True, exist_ok=True)
    (res / 'values/colors.xml').write_text(
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<resources>\n'
        f'    <color name="ic_launcher_background">#{background[0]:02X}{background[1]:02X}{background[2]:02X}</color>\n'
        '</resources>\n',
        encoding='utf-8',
    )
    adaptive = (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<adaptive-icon xmlns:android="http://schemas.android.com/apk/res/android">\n'
        '    <background android:drawable="@color/ic_launcher_background" />\n'
        '    <foreground android:drawable="@mipmap/ic_launcher_foreground" />\n'
        '</adaptive-icon>\n'
    )
    anydpi = res / 'mipmap-anydpi-v26'
    anydpi.mkdir(parents=True, exist_ok=True)
    (anydpi / 'ic_launcher.xml').write_text(adaptive, encoding='utf-8')
    (anydpi / 'ic_launcher_round.xml').write_text(adaptive, encoding='utf-8')


STANDARD_ACTIONS = {
    'ok', 'cancel', 'escape', 'shift', 'control', 'tab', 'pageup', 'pagedown',
    'left', 'right', 'up', 'down', 'menu', 'debug'
}


def key_def(identifier, label, key_code, code, key, group='extra'):
    return {'id': identifier, 'label': label, 'keyCode': key_code, 'code': code, 'key': key, 'group': group}


def base_virtual_keys():
    return [
        key_def('up', '↑', 38, 'ArrowUp', 'ArrowUp', 'dpad'),
        key_def('down', '↓', 40, 'ArrowDown', 'ArrowDown', 'dpad'),
        key_def('left', '←', 37, 'ArrowLeft', 'ArrowLeft', 'dpad'),
        key_def('right', '→', 39, 'ArrowRight', 'ArrowRight', 'dpad'),
        key_def('ok', 'OK', 13, 'Enter', 'Enter', 'action'),
        key_def('cancel', 'ESC', 27, 'Escape', 'Escape', 'action'),
        key_def('shift', 'DASH', 16, 'ShiftLeft', 'Shift', 'action'),
    ]


def analyze_input_profile(assets, engine):
    plugin_dir = assets / 'js/plugins'
    plugin_text = ''
    plugin_names = []
    if plugin_dir.is_dir():
        for path in plugin_dir.glob('*.js'):
            plugin_text += path.read_text(encoding='utf-8', errors='ignore')
        plugins_file = assets / 'js/plugins.js'
        if plugins_file.is_file():
            match = re.search(r'var \$plugins\s*=\s*(\[.*\])\s*;?\s*$', plugins_file.read_text(encoding='utf-8', errors='ignore'), re.S)
            if match:
                try:
                    plugin_names = [item.get('name', '') for item in json.loads(match.group(1)) if item.get('status')]
                except ValueError:
                    pass
    mz3d = 'mz3d' in plugin_names
    pointer_lock = 'pointerLockElement' in plugin_text
    command_buttons = 'CommandButton' in plugin_text or 'Sprite_InputHandle' in plugin_text
    continuous = mz3d or pointer_lock
    action_freq = {}
    for name in re.findall(r"Input\.is(?:Triggered|Pressed|Down|Repeated)\(['\"]([^'\"]+)", plugin_text):
        action_freq[name] = action_freq.get(name, 0) + 1
    for name in re.findall(r'INPUT_CLASS_([A-Z_]+)', plugin_text):
        name = name.lower()
        action_freq[name] = action_freq.get(name, 0) + 1
    custom_actions = sorted(set(action_freq) - STANDARD_ACTIONS)
    if action_freq:
        total = sum(action_freq.values())
        entropy = -sum((count / total) * math.log2(count / total) for count in action_freq.values())
        h_norm = entropy / math.log2(len(action_freq)) if len(action_freq) > 1 else 0.0
    else:
        h_norm = 0.0
    if continuous:
        klass, confidence = 'rich', 0.95
    elif command_buttons:
        klass, confidence = 'touch', 0.85
    elif len(custom_actions) >= 4:
        klass, confidence = 'rich', 0.65
    else:
        klass, confidence = 'touch', 0.6
    keys = base_virtual_keys()
    if 'tab' in action_freq or 'messageskip' in plugin_text.lower():
        keys.append(key_def('tab', 'SKIP', 9, 'Tab', 'Tab'))
    if 'MessageSkip' in plugin_names:
        if mz3d:
            keys.append(key_def('auto_m', 'AUTO', 77, 'KeyM', 'm'))
        else:
            keys.append(key_def('auto_a', 'AUTO', 65, 'KeyA', 'a'))
    elif 'INPUT_CLASS_AUTO' in plugin_text:
        keys.append(key_def('auto_q', 'AUTO', 81, 'KeyQ', 'q'))
    if 'AltRight' in plugin_text:
        keys.append(key_def('alt_right', 'LOG', 18, 'AltRight', 'Alt'))
    if mz3d:
        keys.append(key_def('camera_q', 'Q', 81, 'KeyQ', 'q'))
        keys.append(key_def('camera_e', 'E', 69, 'KeyE', 'e'))
    if 'INPUT_CLASS_SELECT' in plugin_text:
        keys.append(key_def('select_e', 'SEL', 69, 'KeyE', 'e'))
    if 'INPUT_CLASS_START' in plugin_text:
        keys.append(key_def('start_r', 'START', 82, 'KeyR', 'r'))
    if 'INPUT_CLASS_MENU' in plugin_text:
        keys.append(key_def('menu_c', 'MENU', 67, 'KeyC', 'c'))
    if 'INPUT_CLASS_CTRL' in plugin_text and not mz3d:
        keys.append(key_def('ctrl', 'CTRL', 17, 'ControlLeft', 'Control'))
    if 'TMCommonEventKey' in plugin_names:
        for digit in (0, 1, 9):
            if f'commonKey{digit}' in plugin_text:
                keys.append(key_def(f'digit{digit}', str(digit), 48 + digit, f'Digit{digit}', str(digit)))
    evidence = []
    if mz3d:
        evidence.append('MZ3D')
    if pointer_lock:
        evidence.append('pointerLock')
    if command_buttons:
        evidence.append('touchButtons')
    if custom_actions:
        evidence.append('customActions=' + str(len(custom_actions)))
    return {
        'class': klass,
        'confidence': confidence,
        'entropy': {
            'H_norm': round(h_norm, 4),
            'H_res': 1.0 if continuous else round(min(len(custom_actions) / 8, 1.0), 4),
            'rate_ratio': 1.0 if continuous else 0.2,
        },
        'evidence': evidence,
        'recommended_keys': [key['id'] for key in keys],
        'keys': keys,
    }


VIRTUAL_KEYS_TEMPLATE = r'''(() => {
  'use strict';
  if (window.__pc2aVirtualKeysInstalled) return;
  window.__pc2aVirtualKeysInstalled = true;
  const PROFILE = __PROFILE_JSON__;
  const keys = PROFILE.keys;
  const byId = Object.fromEntries(keys.map(k => [k.id, k]));
  const pressed = new Set();
  const root = document.createElement('div');
  root.id = 'pc2a-virtual-keys';
  ['touchstart', 'touchmove', 'touchend', 'touchcancel'].forEach(type => root.addEventListener(type, event => event.stopPropagation(), {capture: true, passive: true}));
  const style = document.createElement('style');
  style.textContent = `
    #pc2a-virtual-keys{position:fixed;inset:0;z-index:2147483000;pointer-events:none;--vk-size:56px;--vk-gap:8px;--vk-alpha:.28;font-family:sans-serif;-webkit-user-select:none;user-select:none;-webkit-tap-highlight-color:transparent}
    .pc2a-vk-cluster{position:absolute;display:grid;gap:var(--vk-gap);pointer-events:none;grid-auto-rows:var(--vk-size)}
    .pc2a-vk-btn{width:var(--vk-size);height:var(--vk-size);border-radius:50%;border:1px solid rgba(255,255,255,.4);background:rgba(0,0,0,var(--vk-alpha));color:#fff;display:flex;align-items:center;justify-content:center;font-size:11px;font-weight:600;pointer-events:auto;touch-action:none;box-sizing:border-box}
    .pc2a-vk-btn.pc2a-vk-active{background:rgba(255,255,255,calc(var(--vk-alpha) + .3));color:#000}
    #pc2a-vk-toggle{position:absolute;top:8px;right:8px;width:44px;height:38px;border-radius:10px;border:1px solid rgba(255,255,255,.4);background:rgba(0,0,0,var(--vk-alpha));color:#fff;pointer-events:auto;touch-action:none;font-size:10px}
    #pc2a-vk-opacity{position:absolute;top:18px;right:60px;width:110px;pointer-events:auto;touch-action:none}
    #pc2a-virtual-keys.pc2a-vk-hidden .pc2a-vk-cluster{display:none}
  `;
  function fire(type, def) {
    const target = document.querySelector('canvas') || document.body || document.documentElement;
    const event = new KeyboardEvent(type, {bubbles: true, cancelable: true, key: def.key, code: def.code});
    Object.defineProperty(event, 'keyCode', {value: def.keyCode});
    Object.defineProperty(event, 'which', {value: def.keyCode});
    Object.defineProperty(event, 'charCode', {value: 0});
    target.dispatchEvent(event);
  }
  function down(def) { if (!pressed.has(def.id)) { pressed.add(def.id); fire('keydown', def); } }
  function up(def) { if (pressed.delete(def.id)) fire('keyup', def); }
  function releaseAll() { [...pressed].forEach(id => up(byId[id])); }
  function makeButton(def) {
    const button = document.createElement('div');
    button.className = 'pc2a-vk-btn';
    button.textContent = def.label;
    button.dataset.id = def.id;
    button.addEventListener('pointerdown', event => {
      event.preventDefault(); event.stopPropagation();
      try { button.setPointerCapture(event.pointerId); } catch (_) {}
      button.classList.add('pc2a-vk-active');
      down(def);
    });
    ['pointerup', 'pointercancel', 'lostpointercapture'].forEach(type => button.addEventListener(type, event => {
      event.preventDefault(); event.stopPropagation();
      button.classList.remove('pc2a-vk-active');
      up(def);
    }));
    button.addEventListener('contextmenu', event => event.preventDefault());
    return button;
  }
  function cluster() { const el = document.createElement('div'); el.className = 'pc2a-vk-cluster'; return el; }
  function pinCluster(el, rows) {
    el.style.width = 'calc(3 * var(--vk-size) + 2 * var(--vk-gap))';
    el.style.height = `calc(${rows} * var(--vk-size) + ${rows - 1} * var(--vk-gap))`;
    el.style.overflow = 'visible';
  }
  function fitRoot() {
    const viewport = window.visualViewport;
    const width = viewport ? viewport.width : (window.innerWidth || 0);
    const height = viewport ? viewport.height : (window.innerHeight || 0);
    root.style.left = `${viewport ? viewport.offsetLeft : 0}px`;
    root.style.top = `${viewport ? viewport.offsetTop : 0}px`;
    root.style.width = `${width}px`;
    root.style.height = `${height}px`;
    root.style.right = 'auto';
    root.style.bottom = 'auto';
  }
  function build() {
    if (!document.body) { document.addEventListener('DOMContentLoaded', build, {once: true}); return; }
    document.body.appendChild(style);
    document.body.appendChild(root);
    const dpad = cluster();
    dpad.style.left = '16px'; dpad.style.bottom = '16px';
    dpad.style.gridTemplateColumns = 'repeat(3, var(--vk-size))';
    const layout = [null, 'up', null, 'left', null, 'right', null, 'down', null];
    layout.forEach(id => {
      if (id) dpad.appendChild(makeButton(byId[id]));
      else { const spacer = document.createElement('div'); spacer.style.width = 'var(--vk-size)'; spacer.style.height = 'var(--vk-size)'; dpad.appendChild(spacer); }
    });
    pinCluster(dpad, 3);
    const right = cluster();
    right.style.right = '16px'; right.style.bottom = '16px';
    right.style.gridTemplateColumns = 'repeat(3, var(--vk-size))';
    const extras = keys.filter(k => k.group === 'extra');
    const actions = keys.filter(k => k.group === 'action');
    extras.concat(actions).forEach(def => right.appendChild(makeButton(def)));
    pinCluster(right, Math.ceil(right.children.length / 3));
    const toggle = document.createElement('button');
    toggle.id = 'pc2a-vk-toggle'; toggle.textContent = 'KEYS';
    toggle.addEventListener('click', () => root.classList.toggle('pc2a-vk-hidden'));
    const opacity = document.createElement('input');
    opacity.id = 'pc2a-vk-opacity'; opacity.type = 'range'; opacity.min = '0.1'; opacity.max = '0.7'; opacity.step = '0.05';
    try { opacity.value = localStorage.getItem('pc2a-vk-alpha') || '0.28'; } catch (_) { opacity.value = '0.28'; }
    root.style.setProperty('--vk-alpha', opacity.value);
    opacity.addEventListener('input', () => {
      root.style.setProperty('--vk-alpha', opacity.value);
      try { localStorage.setItem('pc2a-vk-alpha', opacity.value); } catch (_) {}
    });
    root.append(dpad, right, toggle, opacity);
    fitRoot();
    window.addEventListener('resize', fitRoot);
    if (window.visualViewport) {
      window.visualViewport.addEventListener('resize', fitRoot);
      window.visualViewport.addEventListener('scroll', fitRoot);
    }
    window.addEventListener('blur', releaseAll);
    document.addEventListener('visibilitychange', () => { if (document.hidden) releaseAll(); });
  }
  window.__pc2aVirtualKeys = {
    root,
    down(id) { if (byId[id]) down(byId[id]); },
    up(id) { if (byId[id]) up(byId[id]); },
    press(id) { if (byId[id]) { down(byId[id]); setTimeout(() => up(byId[id]), 60); } },
    releaseAll
  };
  build();
})();
'''


def build_virtual_keys_js(profile):
    payload = json.dumps({'keys': profile['keys']}, ensure_ascii=False)
    return VIRTUAL_KEYS_TEMPLATE.replace('__PROFILE_JSON__', payload)


def fix_message_skip_conflicts(assets):
    plugins_file = assets / 'js/plugins.js'
    if not plugins_file.is_file():
        return False
    text = plugins_file.read_text(encoding='utf-8', errors='ignore')
    if 'MessageSkip' not in text or 'mz3d' not in text:
        return False
    new_text, count = re.subn(r'"オートキー"\s*:\s*"A"', '"オートキー":"M"', text)
    if not count:
        new_text, count = re.subn(r'"AutoKey"\s*:\s*"A"', '"AutoKey":"M"', new_text)
    if count:
        plugins_file.write_text(new_text, encoding='utf-8')
        record_remediation('remapped MessageSkip auto key A->M to avoid MZ3D movement conflict')
        return True
    return False


def write_project(workdir, args, engine):
    app = workdir / 'app'
    (app / 'src/main/java/app/rpgmport').mkdir(parents=True, exist_ok=True)
    (app / 'src/main/assets').mkdir(parents=True, exist_ok=True)
    (app / 'src/main/res/drawable').mkdir(parents=True, exist_ok=True)
    entry = entry_path(app / 'src/main/assets', engine)
    fix_message_skip_conflicts(app / 'src/main/assets')
    profile = getattr(args, 'input_profile', None) or analyze_input_profile(app / 'src/main/assets', engine)
    args.input_profile = profile
    assets_dir = app / 'src/main/assets'
    (assets_dir / 'input-profile.json').write_text(json.dumps(profile, ensure_ascii=False, indent=2), encoding='utf-8')
    use_virtual_keys = profile['class'] == 'rich'
    if use_virtual_keys:
        (assets_dir / 'virtual-keys.js').write_text(build_virtual_keys_js(profile), encoding='utf-8')
    (app / 'src/main/java/app/rpgmport/MainActivity.java').write_text(
        MAIN_ACTIVITY.replace('__GAME_ENTRY__', urllib.parse.quote(entry)).replace('__IS_ELECTRON__', 'true' if engine == 'electron' else 'false').replace('__USE_VIRTUAL_KEYS__', 'true' if use_virtual_keys else 'false'), encoding='utf-8')
    (app / 'src/main/assets/compat.js').write_text(
        COMPAT_JS + ('\n' + ELECTRON_BOOTSTRAP_JS if engine == 'electron' else ''), encoding='utf-8')
    if engine == 'electron':
        (app / 'src/main/assets/electron-start.js').write_text(ELECTRON_START_JS, encoding='utf-8')
    (app / 'src/main/assets/THIRD_PARTY_NOTICES.txt').write_text(NOTICES, encoding='utf-8')
    (workdir / 'settings.gradle').write_text('''pluginManagement {
    repositories {
        google()
        mavenCentral()
        gradlePluginPortal()
    }
}

dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        google()
        mavenCentral()
    }
}

rootProject.name = 'RPGMPortWebView'
include ':app'
''', encoding='utf-8')
    (workdir / 'build.gradle').write_text('''buildscript {
    repositories {
        google()
        mavenCentral()
    }
    dependencies {
        classpath 'com.android.tools.build:gradle:8.13.2'
    }
}
''', encoding='utf-8')
    (workdir / 'gradle.properties').write_text('''android.useAndroidX=true
android.builder.sdkDownload=false
android.nonTransitiveRClass=true
org.gradle.jvmargs=-Xmx4g -Dfile.encoding=UTF-8
''', encoding='utf-8')
    (workdir / 'local.properties').write_text(f'sdk.dir={args.sdk or ""}\n', encoding='utf-8')
    (app / 'build.gradle').write_text(f'''apply plugin: 'com.android.application'

android {{
    namespace 'app.rpgmport'
    compileSdk 36
    buildToolsVersion '36.0.0'

    defaultConfig {{
        applicationId '{args.application_id}'
        resValue 'string', 'app_name', '{args.name}'
        minSdk 26
        targetSdk 36
        versionCode 1
        versionName '1.0'
    }}

    androidResources {{
        noCompress 'json', 'ogg', 'ogg_', 'mp3', 'm4a', 'm4a_', 'png', 'png_', 'jpg', 'jpg_', 'webp', 'webm', 'wasm', 'woff', 'woff2', 'ttf', 'otf', 'asar'
    }}

    compileOptions {{
        sourceCompatibility JavaVersion.VERSION_17
        targetCompatibility JavaVersion.VERSION_17
    }}

    buildTypes {{
        debug {{
            minifyEnabled false
        }}
    }}
}}

dependencies {{
    implementation 'androidx.webkit:webkit:1.17.1'
}}
''', encoding='utf-8')
    (app / 'src/main/AndroidManifest.xml').write_text(f'''<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <uses-permission android:name="android.permission.INTERNET" />
    <uses-feature android:glEsVersion="0x00020000" android:required="true" />
    <application
        android:allowBackup="false"
        android:enableOnBackInvokedCallback="true"
        android:hardwareAccelerated="true"
        android:icon="@mipmap/ic_launcher"
        android:roundIcon="@mipmap/ic_launcher_round"
        android:label="@string/app_name"
        android:largeHeap="true"
        android:resizeableActivity="true"
        android:supportsRtl="true"
        android:theme="@android:style/Theme.Material.NoActionBar.Fullscreen"
        android:usesCleartextTraffic="false">
        <activity
            android:name=".MainActivity"
            android:configChanges="orientation|screenSize|keyboard|keyboardHidden|smallestScreenSize|screenLayout|density|navigation|uiMode"
            android:exported="true"
            android:launchMode="singleTask"
            android:screenOrientation="sensorLandscape">
            <intent-filter>
                <action android:name="android.intent.action.MAIN" />
                <category android:name="android.intent.category.LAUNCHER" />
            </intent-filter>
        </activity>
    </application>
</manifest>
''', encoding='utf-8')
    if engine == 'electron':
        icon_candidates = (
            sorted((app / 'src/main/assets/base.asar/Assets').glob('AppIcon_*.png')) +
            sorted((app / 'src/main/assets/app.asar/Assets').glob('AppIcon_*.png')) +
            [game_root(args.source) / 'icon/icon.png']
        )
    else:
        icon_candidates = [game_root(args.source) / 'icon/icon.png']
    candidates = [candidate for candidate in icon_candidates if candidate.is_file()]
    if not candidates:
        raise RuntimeError('No suitable PNG launcher icon found')
    write_launcher_icons(app, candidates)


def build_crysirror_native(args, toolchain, workdir, abi):
    output = workdir / 'jniLibs'
    shutil.rmtree(output, ignore_errors=True)
    rust_target = {'arm64-v8a': 'aarch64-linux-android', 'x86_64': 'x86_64-linux-android'}[abi]
    if toolchain.get('rust_toolchain'):
        run(['rustup', 'target', 'add', '--toolchain', toolchain['rust_toolchain'], rust_target])
    else:
        run(['rustup', 'target', 'add', rust_target])
    env = os.environ.copy()
    env['ANDROID_HOME'] = str(args.sdk)
    env['ANDROID_NDK_HOME'] = str(toolchain['ndk'])
    env['ANDROID_NDK_ROOT'] = str(toolchain['ndk'])
    if toolchain.get('rust_toolchain'):
        env['RUSTUP_TOOLCHAIN'] = toolchain['rust_toolchain']
    command = [
        'cargo', 'ndk', '--link-libcxx-shared', '-P', '28', '-t', abi, '-o', str(output),
        'rustc', '--release', '-p', 'crysirror-mobile', '--lib', '--crate-type', 'cdylib',
        '--', '-l', 'dylib=c++_shared',
    ]
    if toolchain.get('rust_toolchain'):
        command = ['rustup', 'run', toolchain['rust_toolchain']] + command
        env['PATH'] = str(Path.home() / '.cargo/bin') + os.pathsep + env.get('PATH', '')
    run(command, cwd=toolchain['source'], env=env)
    for library in ('libcrysirror_mobile.so', 'libc++_shared.so'):
        if not (output / abi / library).is_file():
            raise RuntimeError(f'CrySirror native library missing: {abi}/{library}')
    tools = list((toolchain['ndk'] / 'toolchains/llvm/prebuilt').glob('*/bin/llvm-nm'))
    if tools:
        symbols = subprocess.check_output(
            [str(tools[0]), '-D', '--defined-only', str(output / abi / 'libcrysirror_mobile.so')],
            text=True
        )
        for method in ('initialize', 'probe', 'start', 'attach', 'detach', 'command', 'destroy'):
            if 'Java_org_crysirror_player_Native_' + method not in symbols:
                raise RuntimeError(f'CrySirror native library is missing JNI {method}')
    return output


def write_crysirror_dependency_licenses(source, licenses, abi):
    target = {'arm64-v8a': 'aarch64-linux-android', 'x86_64': 'x86_64-linux-android'}[abi]
    env = os.environ.copy()
    env['PATH'] = str(Path.home() / '.cargo/bin') + os.pathsep + env.get('PATH', '')
    command = ['cargo', 'tree', '--manifest-path', str(Path(source) / 'Cargo.toml'),
               '-p', 'crysirror-mobile', '--target', target, '-e', 'normal,build',
               '--prefix', 'none', '--format', '{p}|{l}']
    if shutil.which('rustup'):
        command = ['rustup', 'run', '1.95.0'] + command
    try:
        result = subprocess.run(command, cwd=source, env=env, text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=300)
        if result.returncode != 0:
            raise RuntimeError(result.stderr.strip()[-1000:])
        lines = sorted({line.strip() for line in result.stdout.splitlines() if '|' in line})
        body = '\n'.join(lines) or 'No dependencies reported.'
        text = ('CrySirror mobile dependency licenses\n'
                f'Target: {target}\n'
                'Format: package|license\n'
                'Full license texts remain in the corresponding source packages.\n\n' + body + '\n')
    except Exception as error:
        text = ('CrySirror mobile dependency licenses\n'
                f'Target: {target}\n'
                f'Dependency scan unavailable: {error}\n')
        record_remediation(f'CrySirror dependency license scan unavailable: {error}')
    (licenses / 'CRYIRROR-DEPENDENCIES.txt').write_text(text, encoding='utf-8')
    deps = licenses / 'dependencies'
    deps.mkdir(parents=True, exist_ok=True)
    metadata_command = ['cargo', 'metadata', '--format-version', '1', '--locked',
                        '--manifest-path', str(Path(source) / 'Cargo.toml')]
    if shutil.which('rustup'):
        metadata_command = ['rustup', 'run', '1.95.0'] + metadata_command
    try:
        metadata = json.loads(subprocess.check_output(
            metadata_command, cwd=source, env=env, text=True, stderr=subprocess.DEVNULL, timeout=300
        ))
        copied = 0
        for package in metadata.get('packages', []):
            license_file = package.get('license_file')
            if not license_file:
                continue
            source_license = (Path(package['manifest_path']).parent / license_file).resolve()
            if not source_license.is_file() or source_license.stat().st_size > 2 * 1024 * 1024:
                continue
            destination = deps / f"{package['name']}-{package['version']}-{source_license.name}"
            if not destination.exists():
                shutil.copy2(source_license, destination)
                copied += 1
        (deps / 'README.txt').write_text(
            'License texts copied from the Cargo metadata package set.\n'
            f'Copied {copied} license file(s).\n', encoding='utf-8'
        )
    except Exception as error:
        record_remediation(f'CrySirror dependency license text copy unavailable: {error}')
        (deps / 'README.txt').write_text(
            f'License text copy unavailable: {error}\n', encoding='utf-8'
        )


def write_crysirror_source_notice(source, licenses):
    def git(*args):
        try:
            return subprocess.check_output(
                ['git', '-C', str(source), *args], text=True, stderr=subprocess.DEVNULL, timeout=30
            ).strip()
        except (OSError, subprocess.SubprocessError):
            return ''
    origin = git('remote', 'get-url', 'fork') or git('remote', 'get-url', 'origin')
    if origin.startswith('git@github.com:'):
        origin = 'https://github.com/' + origin.split(':', 1)[1]
    origin = origin.removesuffix('.git')
    commit = git('rev-parse', 'HEAD')
    branch = git('branch', '--show-current')
    subject = git('log', '-1', '--format=%s')
    changed = git('status', '--porcelain')
    modifications = []
    if subject and ('QLIE' in subject or 'sound replacement' in subject):
        modifications.append('crates/crysirror-qlie/src/adapter/objects.rs — QLIE ls fallback when no animation bundle exists')
    render = Path(source) / 'crates/crysirror-qlie/src/adapter/render.rs'
    if render.is_file() and QLIE_CONFIG_MARKER in render.read_text(encoding='utf-8'):
        modifications.append('crates/crysirror-qlie/src/adapter/render.rs — QLIE scrollbar thumb is optional and hidden bars skip resource requirements')
    bar = Path(source) / 'crates/crysirror-qlie/src/adapter/objects/bar.rs'
    if bar.is_file() and QLIE_CONFIG_POSITION_MARKER in bar.read_text(encoding='utf-8'):
        modifications.append('crates/crysirror-qlie/src/adapter/objects/bar.rs — QLIE scrollbar position queries read the current animated layer position')
    objects = Path(source) / 'crates/crysirror-qlie/src/adapter/objects.rs'
    if objects.is_file() and CRYSIRROR_QLIE_POSITION_TARGET_MARKER in objects.read_text(encoding='utf-8'):
        modifications.append('crates/crysirror-qlie/src/adapter/objects.rs — ordinary object position queries keep the last commanded target')
    if objects.is_file() and CRYSIRROR_QLIE_INPUT_THREAD_MARKER in objects.read_text(encoding='utf-8'):
        modifications.append('crates/crysirror-qlie/src/adapter/objects.rs — button and scrollbar polls follow the active input thread')
    thread = Path(source) / 'crates/crysirror-qlie/src/adapter/thread.rs'
    if thread.is_file() and CRYSIRROR_QLIE_SYSTEM_CLEANUP_MARKER in thread.read_text(encoding='utf-8'):
        modifications.append('crates/crysirror-qlie/src/adapter/thread.rs — System cleanup tolerates recursively freed scrollbar parts')
    adapter = Path(source) / 'crates/crysirror-qlie/src/adapter.rs'
    if adapter.is_file() and CRYSIRROR_QLIE_BUTTON_MARKER in adapter.read_text(encoding='utf-8'):
        modifications.append('crates/crysirror-qlie/src/adapter.rs — queued system-button callbacks are prioritized during frame events')
    if render.is_file() and CRYSIRROR_QLIE_COLLISION_PLACEHOLDER_MARKER in render.read_text(encoding='utf-8'):
        modifications.append('crates/crysirror-qlie/src/adapter/render.rs — register provisional button hit coverage while source alpha masks prepare')
    animation = Path(source) / 'crates/crysirror-qlie/src/adapter/animation.rs'
    if animation.is_file() and CRYSIRROR_QLIE_EXTERNAL_MARKER in animation.read_text(encoding='utf-8'):
        modifications.append('crates/crysirror-qlie/src/adapter/animation.rs and render.rs — QLIE animation external values honor *value defaults and display scale')
    scene = Path(source) / 'crates/crysirror-scene/src/layer.rs'
    if scene.is_file() and CRYSIRROR_SNAPSHOT_MARKER in scene.read_text(encoding='utf-8'):
        modifications.append('crates/crysirror-scene/src/layer.rs — allow QLIE config/save capture chains within the snapshot nesting bound')
    output = Path(source) / 'crates/crysirror-audio/src/pcm_output.rs'
    embedded = Path(source) / 'crates/crysirror-desktop/src/app/embedded.rs'
    if output.is_file() and CRYSIRROR_AUDIO_QUEUE_MARKER in output.read_text(encoding='utf-8'):
        modifications.append('crates/crysirror-audio/src/pcm_output.rs — larger mobile output queue and 120 ms startup silence buffer')
    if embedded.is_file() and CRYSIRROR_AUDIO_CATCHUP_MARKER in embedded.read_text(encoding='utf-8'):
        modifications.append('crates/crysirror-desktop/src/app/embedded.rs — carry sub-millisecond frame time and preserve up to two seconds of real-time audio catch-up after stalls')
    if changed:
        modifications.extend(line[2:].strip() for line in changed.splitlines() if line[2:].strip())
    if not modifications:
        modifications = ['None (upstream source)']
    source_url = f'{origin}/tree/{commit}' if origin and commit else origin or 'unknown'
    text = f'''CrySirror source and modification notice

Upstream: https://github.com/xmoezzz/CrySirror
Source: {origin or 'unknown'}
Branch: {branch or 'unknown'}
Commit: {commit or 'unknown'}
Commit subject: {subject or 'unknown'}
License: MPL-2.0 (see CrySirror-MPL-2.0.txt)

Local modifications:
''' + '\n'.join(f'  - {item}' for item in modifications) + f'''

Modification source:
  {source_url}

Upstream PR:
  https://github.com/xmoezzz/CrySirror/pull/22
'''
    (licenses / 'CRYIRROR-SOURCE.txt').write_text(text, encoding='utf-8')
    (licenses / 'CRYIRROR-THIRD-PARTY.txt').write_text(
        'CrySirror includes third-party components under their own licenses.\n'
        f'The corresponding license texts are in the CrySirror source tree:\n  {source_url}\n'
        'This APK includes the CrySirror MPL-2.0 license in CrySirror-MPL-2.0.txt.\n',
        encoding='utf-8'
    )


CRYSIRROR_SAVE_DIRS = ('SaveData', 'save', 'saves')
CRYSIRROR_BUILD_MARKER = 'pc2android-build.txt'
TRANSLATION_WORKBOOK_MARKERS = ('文本对照', '对照', 'translation', 'translate', '汉化', '中文', 'chs', 'cht')
MAX_TRANSLATION_ENTRIES = 100_000


def select_crysirror_executable(source):
    source = Path(source).resolve()
    candidates = []
    for path in source.glob('*.exe'):
        stem = path.stem.lower()
        if any(token in stem for token in (
            'uninstall', 'uninst', 'setup', 'config', 'engine', 'launcher',
            'update', 'crash', 'support', 'エンジン設定',
        )):
            continue
        text = path.stem.lower()
        score = 0
        markers = []
        groups = (
            (50, ('chs', 'sc', 'cn', 'zhcn')),
            (40, ('cht', 'tc', 'zhtw')),
            (30, ('translated', 'translation', 'localized', 'localisation')),
            (25, ('mod', 'modified', 'patch', 'hacked')),
        )
        for points, names in groups:
            matched = [
                name for name in names
                if re.search(rf'(?<![a-z0-9]){re.escape(name)}(?![a-z0-9])', text)
            ]
            if matched:
                score += points
                markers.extend(matched)
        for name in ('汉化', '中文', '简体'):
            if name in text:
                score += 50
                markers.append(name)
        for name in ('繁体', '繁體'):
            if name in text:
                score += 40
                markers.append(name)
        if re.search(r'(?<![a-z0-9])gpt\d*(?![a-z0-9])', text):
            score += 10
            markers.append('gpt')
        signed = any(path.with_suffix(path.suffix + suffix).is_file() for suffix in ('.sig', '.emb'))
        candidates.append((path, score, signed, markers))
    if not candidates:
        return None, None, ''
    candidates.sort(key=lambda item: (
        item[1] > 0, item[1], item[2], item[0].stat().st_size, item[0].name,
    ), reverse=True)
    selected, score, _, markers = candidates[0]
    base_candidates = [item for item in candidates if item[1] == 0]
    if base_candidates:
        base = max(base_candidates, key=lambda item: (
            item[2], item[0].stat().st_size, item[0].name,
        ))[0]
    else:
        base = selected
    reason = ', '.join(sorted(set(markers))) if score else 'largest signed/main executable'
    return selected, base, reason


def load_translation_workbook(path, include_unchanged=False):
    import xml.etree.ElementTree as ET

    namespace = {'m': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
    headers = {'原文', '译文', '日文', '中文', 'japanese', 'chinese', 'source', 'target'}
    translations = {}
    with zipfile.ZipFile(path) as archive:
        names = set(archive.namelist())
        shared = []
        if 'xl/sharedStrings.xml' in names:
            root = ET.fromstring(archive.read('xl/sharedStrings.xml'))
            shared = [
                ''.join(node.text or '' for node in item.findall('.//m:t', namespace))
                for item in root.findall('m:si', namespace)
            ]
        sheets = sorted(
            name for name in names
            if re.fullmatch(r'xl/worksheets/sheet\d+\.xml', name)
        )
        for sheet in sheets:
            root = ET.fromstring(archive.read(sheet))
            for row in root.findall('.//m:row', namespace):
                values = []
                for cell in row.findall('m:c', namespace):
                    value = cell.find('m:v', namespace)
                    text = '' if value is None or value.text is None else value.text
                    if cell.get('t') == 's' and text:
                        text = shared[int(text)]
                    elif cell.get('t') == 'inlineStr':
                        text = ''.join(
                            node.text or '' for node in cell.findall('.//m:t', namespace)
                        )
                    if text or len(values) < 2:
                        values.append(text.replace('\r\n', '\n').replace('\r', '\n'))
                    if len(values) == 2:
                        break
                if len(values) < 2:
                    continue
                source, target = values
                if not source:
                    continue
                if source.lower() in headers and target.lower() in headers:
                    continue
                if not include_unchanged and (
                    source == target or not any('\u3400' <= char <= '\u9fff' for char in target)
                ):
                    continue
                if len(source) > 4096 or len(target) > 4096:
                    raise RuntimeError(f'translation entry too long in {path.name}')
                if source in translations:
                    if not include_unchanged and translations[source] != target:
                        raise RuntimeError(f'translation conflict in {path.name}: {source[:40]}')
                    continue
                translations[source] = target
                if len(translations) > MAX_TRANSLATION_ENTRIES:
                    raise RuntimeError(f'translation entry budget exceeded in {path.name}')
    return translations


def load_workbook_catalog(source, adapter='qlie'):
    source = Path(source)
    candidates = [
        path for path in source.glob('*.xlsx')
        if any(marker in path.stem.lower() for marker in TRANSLATION_WORKBOOK_MARKERS)
    ]
    best = None
    for path in candidates:
        translations = load_translation_workbook(path, include_unchanged=True)
        if translations and (best is None or len(translations) > len(best[1])):
            best = (path, translations)
    if best is None:
        return None
    path, translations = best
    record_remediation(f'loaded {len(translations)} localized text entries from {path.name}')
    return LocalizationCatalog.from_exact_map(
        translations, adapter, source_name=path.name,
    )


HYMT3_MODEL_NAME = 'Hy-MT3-1.8B-Q4_K_M.gguf'
HYMT3_MODEL_URL = f'https://huggingface.co/tencent/Hy-MT3-1.8B-GGUF/resolve/main/{HYMT3_MODEL_NAME}'
HYMT3_PROMPT = (
    '将以下日文游戏文本翻译成简体中文。保留所有方括号标签、占位符、换行和特殊符号，'
    '只输出译文，不要解释：\n\n{}'
)
HYMT3_STRICT_PROMPT = (
    '请重新将以下日文游戏文本翻译成简体中文。必须原样保留所有方括号标签、占位符、'
    '换行和特殊符号，只输出译文，不要解释：\n\n{}'
)
HYMT3_STYLE_GUIDE = (
    '翻译要求：\n'
    '1. 以日文原文为唯一语义依据，保留人物身份、人物关系、时代感与场景氛围。\n'
    '2. 对话要自然口语化，保留省略、犹豫、打断、感叹、反问、拟声词与句尾语气。\n'
    '3. 叙述和文学性描述保留意象、修辞与画面感，不添加原文没有的信息。\n'
    '4. 专有名词、称谓和术语保持统一；不要生硬直译，也不要过度润色。\n'
    '5. 数组内相邻文本可能属于同一场景，可利用前后文理解语气、人物关系和指代，但输出仍逐条对应。\n'
    '6. 拟声词按语境自然处理，不机械音译；比喻、夸张、反问必须保留，不得改成平铺直叙。\n'
)
HYMT3_PIPELINE_VERSION = 'hy-mt3-single-v1'
HYMT3_NEGATIVE_SOURCE = re.compile(r'ない|なし|なく(?!ちゃ|ては|なり|ほしい|て|ても)|まい|ありません|ないで|なくて|ずに|否定|拒否')
HYMT3_NEGATIVE_TARGET = re.compile(r'不|没|無|无|未|别|非|勿|绝|毫|难以|不愿|不肯|只能|只有|仅仅|仅|唯独|不去|不做|不说|不看|不听|不感|不觉得|不相信|不想要|不需要|不必要|无法|不能|不可|不要|不再|从不|毫无|毫不|并非|并没有|并不意味着')
HYMT3_OBLIGATION_SOURCE = re.compile(r'なければ|なくちゃ|なきゃ|ないと')
HYMT3_OBLIGATION_TARGET = re.compile(r'必须|务必|应当|应该|不可|绝不能|一定要|得')
HYMT3_OBLIGATION_BAD_TARGET = re.compile(r'违背|违反|破坏|打破|忘记|忘掉|欠下|落下|失败')


def find_translation_workbook(source):
    source = Path(source)
    candidates = [
        path for path in source.glob('*.xlsx')
        if any(marker in path.stem.lower() for marker in TRANSLATION_WORKBOOK_MARKERS)
    ]
    best = None
    for path in candidates:
        rows = load_translation_workbook(path, include_unchanged=True)
        if rows and (best is None or len(rows) > len(best[1])):
            best = (path, rows)
    if best is None:
        raise RuntimeError('HYMT3 localization requires an XLSX workbook in the game folder')
    return best


def hymt3_markup_tokens(text):
    return [match.group(0) for match in hymt3_markup_pattern().finditer(text)]


def hymt3_markup_pattern():
    return re.compile(r'\[[^\]]+\]|\\[A-Za-z]+|%[sd]|\{\{[^}]+\}\}|\$[A-Za-z_][A-Za-z0-9_]*')


def restore_hymt3_markup(source, target):
    source_tokens = hymt3_markup_tokens(source)
    matches = list(hymt3_markup_pattern().finditer(target))
    if len(source_tokens) != len(matches):
        return target
    output = []
    end = 0
    for match, token in zip(matches, source_tokens):
        output.append(target[end:match.start()])
        output.append(token)
        end = match.end()
    output.append(target[end:])
    return ''.join(output)


def clean_hymt3_output(text):
    text = text.strip()
    if text.startswith('```') and text.endswith('```'):
        text = text[3:-3].strip()
    for prefix in ('译文：', '翻译：'):
        if text.startswith(prefix):
            text = text[len(prefix):].strip()
    return text


def hymt3_output_sane(text):
    lowered = text.lower()
    if any(marker in lowered for marker in (
        '{"source"', '"corrected"', 'source":', 'draft":', '修正后译文',
        '%e3%', '%e6%', '\\u4e', '\\u6', '["', '"]',
        '特别注意日语否定形式', '准确表达“不、没、无法、不能”', '隐藏/看不见',
        '参考下面的翻译', '【日文原文】', '【当前译文】', '请输出修正后的简体中文译文',
    )):
        return False
    if ('http://' in lowered or 'https://' in lowered) and '原文' not in text:
        return False
    return True


def validate_hymt3_translation(source, target):
    if not target:
        return False, 'empty'
    if hymt3_markup_tokens(source) != hymt3_markup_tokens(target):
        return False, 'markup'
    if source.count('\n') != target.count('\n'):
        return False, 'newline'
    return True, ''


def prepare_hymt3_source(text):
    return re.sub(r'\[rb,([^,\]]+),[^\]]+\]', r'\1', text)


def hymt3_source_negative(text):
    probe = re.sub(r'(?:ん)?じゃない(?:かな|か|だろう|だろうか)?', '', prepare_hymt3_source(text))
    return bool(HYMT3_NEGATIVE_SOURCE.search(probe))


def hymt3_tone_sensitive(text):
    prepared = prepare_hymt3_source(text)
    if len(prepared) < 12:
        return False
    if re.search(r'とほほ|トホホ|あはは|ふふふ|くすくす|わっはっは|えへへ|てへへ', prepared):
        return True
    if re.search(
        r'星|月|空|海|風|光|影|闇|夢|記憶|運命|約束|祈|輝|揺|溶|流|染|照|涙|瞳|香り|花|雪',
        prepared,
    ) and len(prepared) >= 20:
        return True
    if re.search(r'[…！？!?]|――|——', prepared) and len(prepared) >= 20:
        return True
    return bool(re.search(
        r'何の|わけ|ほど|ばかり|さえ|こそ|まさか|もし|なら|たら|ならば',
        prepared,
    ) and len(prepared) >= 20)


def hymt3_plain_kana(text):
    return bool(re.search(r'[\u3040-\u30ff]', re.sub(r'\[[^\]]+\]', '', text)))


def hymt3_glossary_candidates(rows):
    labels = []
    names = []
    for source in rows:
        for label in re.findall(r'【([^】]{1,20})】', source):
            if label not in labels:
                labels.append(label)
        for match in re.finditer(r'(?:^|[「『、。！？\s])([\u3040-\u30ff\u3400-\u9fff]{2,6})さん', source):
            name = match.group(1)
            if len(name) > 4 or re.search(r'[をにはがとでものへからまでよりってというなやかねよさしてたりくうすつぬふむゆる]', name):
                continue
            if name not in names:
                names.append(name)
    return ['【' + label + '】' for label in labels[:24]], names[:24]


def normalize_hymt3_labels(text):
    text = text.translate(str.maketrans('０１２３４５６７８９', '0123456789'))
    for source, target in (
        ('男子', '男生'), ('女子', '女生'), ('男性教師', '男教师'),
        ('女性教師', '女教师'), ('図書委員', '图书委员'), ('数学教師', '数学老师'),
    ):
        text = text.replace(source, target)
    return text


def enforce_hymt3_glossary(text, glossary):
    for source, target in glossary:
        if source.endswith('さん'):
            name = source[:-2]
            text = re.sub(rf'{re.escape(name)}(?:先生|女士|小姐|同学|老师|姑娘)', target, text)
        elif source.startswith('【'):
            continue
        else:
            text = text.replace(source, target)
    return normalize_hymt3_labels(text)


def hymt3_chat(server, source, strict=False):
    import urllib.request

    prompt = (HYMT3_STRICT_PROMPT if strict else HYMT3_PROMPT).format(source)
    payload = json.dumps({
        'model': 'hymt3',
        'messages': [{'role': 'user', 'content': prompt}],
        'max_tokens': min(2048, max(128, len(source) * 2)),
        'temperature': 0.7,
        'top_p': 0.6,
        'top_k': 20,
        'repetition_penalty': 1.05,
        'chat_template_kwargs': {'reasoning_effort': 'no_think'},
    }).encode('utf-8')
    request = urllib.request.Request(
        server.rstrip('/') + '/v1/chat/completions',
        data=payload,
        headers={'Content-Type': 'application/json'},
    )
    with urllib.request.urlopen(request, timeout=180) as response:
        result = json.load(response)
    target = clean_hymt3_output(result['choices'][0]['message']['content'])
    return restore_hymt3_markup(source, target)


def hymt3_request(server, prompt, max_tokens=1024, schema=None):
    import urllib.request

    payload = {
        'model': 'hymt3',
        'messages': [{'role': 'user', 'content': prompt}],
        'max_tokens': max_tokens,
        'temperature': 0.7,
        'top_p': 0.6,
        'top_k': 20,
        'repetition_penalty': 1.05,
        'chat_template_kwargs': {'reasoning_effort': 'no_think'},
    }
    if schema is not None:
        payload['json_schema'] = schema
    request = urllib.request.Request(
        server.rstrip('/') + '/v1/chat/completions',
        data=json.dumps(payload).encode('utf-8'),
        headers={'Content-Type': 'application/json'},
    )
    with urllib.request.urlopen(request, timeout=300) as response:
        result = json.load(response)
    return result['choices'][0]['message']['content'].strip()


def hymt3_structured_prompt(batch):
    return (
        '# 任务目标\n将下方 source_text 中的 JSON 格式数据翻译为 简体中文。\n'
        '# 严格约束\n'
        '1. 结构锁定：绝对保持原有的 JSON 数据结构、缩进和层级完全不变。\n'
        '2. 选择性翻译：仅翻译面向用户展示的可见文本内容。\n'
        '3. 禁止修改：严禁翻译或更改任何代码标签、键名、变量占位符或代码属性。\n'
        '4. 输出必须是与原数组等长、同顺序的 JSON 字符串数组。\n'
        '# 数据输入\n' + json.dumps(batch, ensure_ascii=False)
    )


def hymt3_retry_prompt(text, terms, negative=False):
    extra = '\n特别注意日文否定形式，准确表达“不、没、无法、不能”等含义，绝对不可译反；“隐藏/看不见”不可译成“露出/看见”。' if negative else ''
    return (
        f'参考下面的翻译：\n{terms}\n'
        f'将以下文本翻译为 简体中文，注意只需要输出翻译后的结果，不要额外解释：{extra}\n\n{text}'
    )


def hymt3_plain_prompt(text):
    return '将以下文本翻译为 简体中文，注意只需要输出翻译后的结果，不要额外解释：\n\n' + text


def hymt3_repair_prompt(source, target, terms, negative=False, alternate=None, style=False):
    extra = '\n特别注意日文否定形式，准确表达“不、没、无法、不能”等含义，绝对不可译反；“隐藏/看不见”不可译成“露出/看见”。' if negative else ''
    alternate_block = f'【第二参考译文】\n{alternate}\n\n' if alternate else ''
    style_block = HYMT3_STYLE_GUIDE if style else ''
    return (
        f'参考下面的翻译：\n{terms}\n'
        f'{style_block}'
        f'【日文原文】\n{prepare_hymt3_source(source)}\n\n'
        f'【当前译文】\n{target}\n\n'
        f'{alternate_block}'
        f'请对照原文和参考译文，输出语义准确、术语一致的简体中文译文；'
        f'若参考译文有误，必须纠正，不要只做同义改写。只输出译文，不要解释。{extra}'
    )


def hymt3_acceptable(source, target, glossary):
    prepared = prepare_hymt3_source(source)
    target = enforce_hymt3_glossary(
        restore_hymt3_markup(prepared, clean_hymt3_output(target)),
        glossary,
    )
    valid = validate_hymt3_translation(prepared, target)[0] and not hymt3_plain_kana(target) and hymt3_output_sane(target)
    negative = hymt3_source_negative(prepared) and not HYMT3_NEGATIVE_TARGET.search(target)
    obligation = bool(HYMT3_OBLIGATION_SOURCE.search(prepared)) and not HYMT3_OBLIGATION_TARGET.search(target)
    if HYMT3_OBLIGATION_SOURCE.search(prepared) and HYMT3_OBLIGATION_BAD_TARGET.search(target) and not re.search(r'不|绝|勿|别|不可|不能|不得|不要', target):
        obligation = True
    antonym = bool(re.search(r'隠|見えなく|見えない', prepared)) and bool(re.search(r'露出|露出来|看见|看到', target))
    negative = negative or obligation or antonym
    return target, valid and not negative, negative


def hymt3_translation_agreement(first, second):
    from difflib import SequenceMatcher

    def normalize(text):
        return re.sub(r'[\s、。！？!?，,.；;：:“”「」『』（）()—…]+', '', text)

    return SequenceMatcher(None, normalize(first), normalize(second)).ratio()


def hymt3_translation_confidence(source, target, glossary, threshold=0.85, agreement=None):
    prepared = prepare_hymt3_source(source)
    restored = enforce_hymt3_glossary(
        restore_hymt3_markup(prepared, clean_hymt3_output(target)),
        glossary,
    )
    valid, reason = validate_hymt3_translation(prepared, restored)
    kana_residue = hymt3_plain_kana(restored)
    output_sane = hymt3_output_sane(restored)
    negative = hymt3_source_negative(prepared) and not HYMT3_NEGATIVE_TARGET.search(restored)
    obligation = bool(HYMT3_OBLIGATION_SOURCE.search(prepared)) and not HYMT3_OBLIGATION_TARGET.search(restored)
    if HYMT3_OBLIGATION_SOURCE.search(prepared) and HYMT3_OBLIGATION_BAD_TARGET.search(restored) and not re.search(r'不|绝|勿|别|不可|不能|不得|不要', restored):
        obligation = True
    antonym = bool(re.search(r'隠|見えなく|見えない', prepared)) and bool(re.search(r'露出|露出来|看见|看到', restored))
    semantic_risk = negative or obligation or antonym
    source_kana = bool(re.search(r'[\u3040-\u30ff]', prepared))
    tone_sensitive = hymt3_tone_sensitive(prepared)
    unchanged = restored == prepared
    length_ratio = len(restored) / max(len(prepared), 1)
    has_cjk = bool(re.search(r'[\u3400-\u9fff]', restored))
    label_mismatch = len(re.findall(r'【[^】]+】', prepared)) != len(re.findall(r'【[^】]+】', restored))
    glossary_variant = False
    for term, expected in glossary:
        if term.endswith('さん'):
            name = term[:-2]
            if name in prepared and expected not in restored and re.search(rf'{re.escape(name)}(?:先生|女士|小姐|同学|老师|姑娘|君|酱|さま)', restored):
                glossary_variant = True
                break
        elif term == '若旦那':
            if term in prepared and expected not in restored and '旦那' in restored:
                glossary_variant = True
                break
        elif term in prepared and expected not in restored and term in restored:
            glossary_variant = True
            break
    digit_map = str.maketrans('０１２３４５６７８９', '0123456789')
    source_numbers = re.findall(r'\d+', prepared.translate(digit_map))
    target_numbers = re.findall(r'\d+', restored.translate(digit_map))
    numeric_mismatch = bool(source_numbers and target_numbers and source_numbers != target_numbers)
    reasons = []
    score = 1.0
    if not restored:
        score = 0.0
        reasons.append('empty')
    else:
        if not valid:
            score -= 0.45
            reasons.append(reason or 'invalid')
        if kana_residue:
            score -= 0.35
            reasons.append('kana_residue')
        if not output_sane:
            score -= 0.35
            reasons.append('output_sanity')
        if semantic_risk:
            score -= 0.40
            reasons.append('negative_or_obligation')
        if unchanged and source_kana:
            score -= 0.45
            reasons.append('unchanged')
        if not has_cjk and source_kana:
            score -= 0.30
            reasons.append('no_cjk')
        if label_mismatch:
            score -= 0.25
            reasons.append('speaker_label')
        if glossary_variant:
            score -= 0.35
            reasons.append('glossary_variant')
        if numeric_mismatch:
            score -= 0.20
            reasons.append('numeric_mismatch')
        if length_ratio < 0.15 or length_ratio > 2.0:
            score -= 0.25
            reasons.append('length_ratio_extreme')
        elif length_ratio < 0.30 or length_ratio > 1.60:
            score -= 0.12
            reasons.append('length_ratio_outlier')
        if agreement is not None:
            if agreement < 0.75 and len(prepared) >= 15:
                score -= 0.20
                reasons.append('low_self_consistency')
            elif agreement < 0.60 and len(prepared) >= 8:
                score -= 0.25
                reasons.append('low_self_consistency')
            elif agreement < 0.90 and len(prepared) >= 40:
                score -= 0.10
                reasons.append('moderate_self_consistency')
    score = max(0.0, min(1.0, score))
    return {
        'score': round(score, 3),
        'upgrade': score < threshold,
        'reasons': reasons,
        'signals': {
            'valid': valid,
            'kana_residue': kana_residue,
            'output_sane': output_sane,
            'semantic_risk': semantic_risk,
            'unchanged': unchanged,
            'length_ratio': round(length_ratio, 3),
            'has_cjk': has_cjk,
            'speaker_label_mismatch': label_mismatch,
            'glossary_variant': glossary_variant,
            'numeric_mismatch': numeric_mismatch,
            'tone_sensitive': tone_sensitive,
            'agreement': round(agreement, 3) if agreement is not None else None,
        },
    }


def hymt3_should_upgrade(source, target, glossary, threshold=0.85, agreement=None):
    return hymt3_translation_confidence(source, target, glossary, threshold, agreement)['upgrade']


def bootstrap_hymt3_glossary(rows, server):
    labels, names = hymt3_glossary_candidates(rows)
    glossary = []
    for label in labels:
        target = clean_hymt3_output(hymt3_request(
            server,
            '将以下游戏说话人标签翻译成简体中文，只输出译文，不要解释：\n\n' + label,
            128,
        ))
        target = target.translate(str.maketrans('０１２３４５６７８９', '0123456789'))
        for source, replacement in (
            ('男子', '男生'), ('女子', '女生'), ('男性教師', '男教师'),
            ('女性教師', '女教师'), ('図書委員', '图书委员'), ('数学教師', '数学老师'),
        ):
            target = target.replace(source, replacement)
        glossary.append((label, target or label))
    family = {
        '父さん': '爸爸', '母さん': '妈妈', 'お父さん': '爸爸', 'お母さん': '妈妈',
        '姉さん': '姐姐', 'お姉さん': '姐姐', '兄さん': '哥哥', 'お兄さん': '哥哥',
        '弟さん': '弟弟', '妹さん': '妹妹', '親御さん': '家长', 'みんなさん': '各位',
    }
    roles = {'先生', '教師', '作者', '大人', '方々', 'みんな', 'あなた', '私', '僕', '俺', '君'}
    for name in names:
        term = name + 'さん'
        glossary.append((term, family.get(term, name + '同学' if name not in roles else name)))
    glossary.extend({
        '若旦那': '小少爷',
        '多分': '大概',
        'たぶん': '大概',
        'きっと': '一定',
        'やはり': '果然',
        'やっぱり': '果然',
        '本当に': '真的',
        'すごく': '非常',
        'ちょっと': '稍微',
        'ずっと': '一直',
        'もっと': '更加',
        '全然': '完全',
    }.items())
    return glossary[:80]


def find_llama_server():
    import shutil as _shutil

    found = _shutil.which('llama-server')
    if found:
        return Path(found)
    root = TOOLCHAIN_HOME / 'hymt3'
    candidates = sorted(root.glob('llama-*/llama-server'))
    candidates += sorted(root.glob('llama-*/llama-server.exe'))
    return candidates[-1] if candidates else None


def ensure_hymt3_model(path, url=HYMT3_MODEL_URL, minimum_bytes=100 * 1024 * 1024):
    path = Path(path)
    if path.is_file() and path.stat().st_size > minimum_bytes:
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    download_file(url, path)
    return path


def start_hymt3_server(model, workers, port=18080, context=32768, model_url=HYMT3_MODEL_URL):
    import subprocess
    import time
    import urllib.error
    import urllib.request

    url = f'http://127.0.0.1:{port}'
    try:
        with urllib.request.urlopen(url + '/health', timeout=1) as response:
            if response.status == 200:
                return url, None
    except (urllib.error.URLError, TimeoutError):
        pass
    executable = find_llama_server()
    if executable is None:
        raise RuntimeError('llama-server not found; install llama.cpp or pass --hymt3-server')
    model = ensure_hymt3_model(model, model_url)
    log = model.parent / f'llama-server-{port}.log'
    output = log.open('a', encoding='utf-8')
    process = subprocess.Popen(
        [
            str(executable), '-m', str(model), '--host', '127.0.0.1', '--port', str(port),
            '-c', str(context), '-ngl', '99', '--parallel', str(workers),
        ],
        stdout=output,
        stderr=subprocess.STDOUT,
    )
    for _ in range(120):
        if process.poll() is not None:
            output.close()
            raise RuntimeError(f'HYMT3 server exited; see {log}')
        try:
            with urllib.request.urlopen(url + '/health', timeout=1) as response:
                if response.status == 200:
                    output.close()
                    return url, process
        except (urllib.error.URLError, TimeoutError):
            time.sleep(0.25)
    process.terminate()
    output.close()
    raise RuntimeError(f'HYMT3 server did not become ready; see {log}')


def write_json_atomic(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + '.tmp')
    temporary.write_text(json.dumps(value, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    os.replace(temporary, path)


def prepare_hymt3_catalog(source, args):
    from collections import Counter
    from concurrent.futures import ThreadPoolExecutor, as_completed
    import subprocess
    import time

    workbook, rows = find_translation_workbook(source)
    sources = list(rows)
    if args.hymt3_limit:
        sources = sources[:args.hymt3_limit]
    workbook_hash = hashlib.sha256(workbook.read_bytes()).hexdigest()
    cache = args.hymt3_cache or (
        TOOLCHAIN_HOME / 'hymt3' / 'cache' /
        f'{workbook.stem}-{HYMT3_PIPELINE_VERSION}-{workbook_hash[:12]}.json'
    )
    translations = json.loads(cache.read_text(encoding='utf-8')) if cache.is_file() else {}
    pending = [text for text in sources if text not in translations]
    server = getattr(args, 'hymt3_server', None)
    process = None
    glossary = []
    if pending:
        if not server:
            server, process = start_hymt3_server(
                args.hymt3_model,
                args.hymt3_workers,
                port=18080,
                context=32768,
            )
        glossary = bootstrap_hymt3_glossary(rows, server)
    terms = '\n'.join(f'{source} 翻译成 {target}' for source, target in glossary)
    stats = Counter()
    completed = 0
    started = time.time()

    def batch_translate(batch, target_server):
        prepared = [prepare_hymt3_source(text) for text in batch]
        schema = {
            'type': 'array',
            'items': {'type': 'string'},
            'minItems': len(batch),
            'maxItems': len(batch),
        }
        data = json.loads(hymt3_request(
            target_server,
            hymt3_structured_prompt(prepared),
            1536,
            schema,
        ))
        if len(data) != len(batch):
            raise ValueError('HYMT3 batch length mismatch')
        return batch, data

    def request_or_none(target_server, prompt, max_tokens, schema=None):
        try:
            return hymt3_request(target_server, prompt, max_tokens, schema)
        except Exception:
            return ''

    def translate_group(group, target_server, batch_size, workers, label):
        nonlocal completed

        def process_one(text, target):
            counters = Counter()
            negative = False
            if target is None:
                target, ok, negative = hymt3_acceptable(
                    text,
                    request_or_none(
                        target_server,
                        hymt3_retry_prompt(
                            prepare_hymt3_source(text),
                            terms,
                            hymt3_source_negative(text),
                        ),
                        512,
                    ),
                    glossary,
                )
                counters[label + '_single'] += 1
            else:
                target, ok, negative = hymt3_acceptable(text, target, glossary)
            if not ok:
                counters['retry'] += 1
                target, ok, negative = hymt3_acceptable(
                    text,
                    request_or_none(
                        target_server,
                        hymt3_retry_prompt(
                            prepare_hymt3_source(text),
                            terms,
                            hymt3_source_negative(text) or negative,
                        ),
                        512,
                    ),
                    glossary,
                )
            if not ok:
                counters['repair'] += 1
                target, ok, negative = hymt3_acceptable(
                    text,
                    request_or_none(
                        target_server,
                        hymt3_repair_prompt(
                            text,
                            target,
                            terms,
                            hymt3_source_negative(text) or negative,
                        ),
                        512,
                    ),
                    glossary,
                )
            if not ok:
                counters['plain'] += 1
                target, ok, negative = hymt3_acceptable(
                    text,
                    request_or_none(
                        target_server,
                        hymt3_plain_prompt(prepare_hymt3_source(text)),
                        512,
                    ),
                    glossary,
                )
            if not ok:
                counters['unresolved'] += 1
                target = text
            return text, enforce_hymt3_glossary(target, glossary), counters

        batches = [group[i:i + batch_size] for i in range(0, len(group), batch_size)]
        with ThreadPoolExecutor(max_workers=workers) as pool:
            batch_futures = {
                pool.submit(batch_translate, batch, target_server): batch
                for batch in batches
            }
            item_futures = []
            for future in as_completed(batch_futures):
                batch = batch_futures[future]
                try:
                    batch, data = future.result()
                except Exception:
                    stats[label + '_batch_failed'] += len(batch)
                    data = [None] * len(batch)
                for text, target in zip(batch, data):
                    item_futures.append(pool.submit(process_one, text, target))
            for future in as_completed(item_futures):
                text, target, counters = future.result()
                stats.update(counters)
                translations[text] = target
                completed += 1
                if completed % 100 == 0:
                    write_json_atomic(cache, translations)
                    print(
                        f'HYMT3: {completed}/{len(pending)} translated '
                        f'({completed / max(time.time() - started, 0.001):.2f}/s)',
                        flush=True,
                    )
        write_json_atomic(cache, translations)

    try:
        translate_group(pending, server, 8, args.hymt3_workers, 'primary')
    finally:
        if process is not None:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()

    for text in sources:
        translations.setdefault(text, enforce_hymt3_glossary(text, glossary))
    catalog = LocalizationCatalog.from_exact_map(
        {text: translations[text] for text in sources},
        'qlie',
        source_name=workbook.name,
    )
    report = {
        'engine': 'hymt3',
        'pipeline': HYMT3_PIPELINE_VERSION,
        'localization': catalog.manifest(),
        'models': {
            'primary': Path(getattr(args, 'hymt3_model', None) or HYMT3_MODEL_NAME).name,
        },
        'license': 'Apache-2.0',
        'workbook': workbook.name,
        'workbook_sha256': workbook_hash,
        'entries': len(sources),
        'stats': dict(stats),
        'unchanged': sum(translations[text] == text for text in sources),
        'kana_residue': sum(hymt3_plain_kana(translations[text]) for text in sources),
        'workers': args.hymt3_workers,
        'elapsed_seconds': round(time.time() - started, 2),
    }
    write_json_atomic(cache, translations)
    record_remediation(
        f'generated {len(sources)} HYMT3 localized text entries from {workbook.name} '
        f'({stats["unresolved"]} unresolved)'
    )
    return catalog, report


def install_reallive_override(game_root, override_path):
    """Copy the loose RealLive scenes from an override pack into the game root.

    CrySirror's RealLive boot scans ``SEENnnnn.TXT`` inside the game root only
    (``crysirror-reallive/src/adapter.rs``), while the adapter writes its
    override into a sibling directory to keep the original tree hash-stable.
    Installation therefore belongs to the staging layer. Files are only added:
    an existing name is a conflict and fails the run instead of overwriting an
    original game file.
    """
    from reallive_localization import MANIFEST_NAME

    root = Path(game_root)
    source = Path(override_path)
    if not source.is_dir():
        raise RuntimeError(f'RealLive override pack is not a directory: {source}')
    installed = []
    for path in sorted(source.iterdir()):
        if not path.is_file():
            continue
        upper = path.name.upper()
        if not ((upper.startswith('SEEN') and upper.endswith('.TXT'))
                or path.name == MANIFEST_NAME):
            raise RuntimeError(f'RealLive override pack holds an unexpected file: {path.name}')
        target = root / path.name
        if target.exists():
            raise RuntimeError(
                f'RealLive override install conflict: {target} already exists in the game root'
            )
        shutil.copy2(path, target)
        installed.append(path.name)
    if not installed:
        raise RuntimeError(f'RealLive override pack is empty: {source}')
    return installed


def stage_crysirror_game(source, destination, args=None):
    source = Path(source).resolve()
    destination = Path(destination)
    shutil.copytree(
        source, destination, dirs_exist_ok=True,
        copy_function=shutil.copy2,
        ignore=shutil.ignore_patterns(*CRYSIRROR_IGNORE)
    )
    selected, base, reason = select_crysirror_executable(source)
    is_qlie = (
        (destination / 'GameData').is_dir()
        and any((destination / 'GameData').glob('data*.pack'))
    )
    catalog = None
    hymt3_report = None
    requested_engine = getattr(args, 'localization_engine', None) if args is not None else None
    requested_source = getattr(args, 'localization_source', 'workbook') if args is not None else 'workbook'
    if is_qlie:
        if requested_engine:
            raise ValueError(
                '--localization-engine only applies to non-QLIE games; '
                'this game ships GameData/data*.pack and takes the QLIE pack route'
            )
        if requested_source == 'hymt3':
            catalog, hymt3_report = prepare_hymt3_catalog(source, args)
        else:
            catalog = load_workbook_catalog(source)
    elif requested_source == 'hymt3':
        raise ValueError(
            '--localization-source hymt3 requires a QLIE game; '
            'non-QLIE adapters read the workbook'
        )
    elif requested_engine:
        catalog = load_workbook_catalog(source, adapter=requested_engine)
    localized = bool(catalog and catalog.units)
    if selected is not None and selected != base:
        if localized:
            (destination / selected.name).unlink(missing_ok=True)
            record_remediation(
                f'staged original executable {base.name} for pack-based localization '
                f'(ignored {selected.name})'
            )
        else:
            shutil.copy2(destination / selected.name, destination / base.name)
            record_remediation(
                f'selected modified executable {selected.name} over {base.name} ({reason})'
            )
    save_directory = None
    save_files = []
    for name in CRYSIRROR_SAVE_DIRS:
        directory = destination / name
        if directory.is_dir():
            files = sorted(path for path in directory.rglob('*') if path.is_file())
            if files:
                save_directory = name
                save_files = files
                break
    if save_files:
        record_remediation(
            f'bundled {len(save_files)} files from {save_directory} as first-launch save defaults'
        )
    localization = None
    translations = 0
    if localized:
        executable = destination / base.name if base is not None else None
        if catalog.adapter == 'qlie':
            localization = localize_qlie_game(destination, catalog, executable)
            translations = localization['matched_sources']
            record_remediation(
                f'wrote {localization["changed_scripts"]} localized script files into '
                f'{localization["pack"]} ({localization["pack_bytes"]} bytes)'
            )
        else:
            localization = localize_game(catalog.adapter, destination, catalog, executable)
            translations = localization['matched']
            override_name = Path(localization['override_path']).name
            if catalog.adapter == 'reallive':
                installed = install_reallive_override(destination, localization['override_path'])
                record_remediation(
                    f'prepared reallive override pack {override_name} '
                    f'({localization["matched"]} translated catalog sources) and installed '
                    f'{len(installed)} loose scenes into the staged game root '
                    f'(boot scans SEENnnnn.TXT there)'
                )
            else:
                record_remediation(
                    f'prepared {catalog.adapter} override pack {override_name} '
                    f'({localization["matched"]} translated catalog sources); '
                    f'runtime mount pending (see acceptance/device-checklist.md)'
                )
        if hymt3_report is not None and args is not None:
            write_json_atomic(
                Path(args.out) / 'qlie-translations.meta.json',
                {**hymt3_report, 'localization': localization},
            )
    variant = base if localized and base is not None else selected
    digest = hashlib.sha256()
    main_executable = destination / variant.name if variant is not None else None
    if main_executable is not None and main_executable.is_file():
        digest.update(sha256(main_executable).encode('ascii'))
    for path in save_files:
        digest.update(path.relative_to(destination).as_posix().encode('utf-8'))
        digest.update(sha256(path).encode('ascii'))
    for path in sorted(destination.rglob('*')):
        if not path.is_file() or path == destination / CRYSIRROR_BUILD_MARKER:
            continue
        stat = path.stat()
        digest.update(path.relative_to(destination).as_posix().encode('utf-8'))
        digest.update(f'{stat.st_size}:{stat.st_mtime_ns}'.encode('ascii'))
    marker = (
        f'variant={variant.name if variant else "none"}\n'
        f'saves={save_directory or "none"}:{len(save_files)}\n'
        f'tree={digest.hexdigest()}\n'
    )
    (destination / CRYSIRROR_BUILD_MARKER).write_text(marker, encoding='utf-8')
    return {
        'selected': selected.name if selected else None,
        'base': base.name if base else None,
        'reason': reason,
        'save_directory': save_directory,
        'save_files': len(save_files),
        'translations': translations,
        'localization': localization,
    }


def prepare_crysirror_project(args, toolchain, workdir, jni):
    abi = getattr(args, 'crysirror_abi', 'arm64-v8a')
    template = Path(__file__).resolve().parent.parent / 'templates/crysirror-host'
    if not template.is_dir():
        raise RuntimeError(f'CrySirror host template not found: {template}')
    project = workdir / 'crysirror-android'
    shutil.rmtree(project, ignore_errors=True)
    shutil.copytree(template, project)
    app = project / 'app'
    gradle = app / 'build.gradle.kts'
    text = gradle.read_text(encoding='utf-8')
    text = text.replace('__APPLICATION_ID__', args.application_id)
    text = text.replace('__ABI__', abi)
    gradle.write_text(text, encoding='utf-8')
    strings = app / 'src/main/res/values/strings.xml'
    strings.write_text(strings.read_text(encoding='utf-8').replace('__APP_NAME__', escape(args.name)), encoding='utf-8')

    assets = app / 'src/main/assets'
    game_assets = assets / 'game'
    game_assets.mkdir(parents=True, exist_ok=True)
    stage_crysirror_game(args.source, game_assets, args)
    licenses = assets / 'licenses'
    licenses.mkdir(parents=True, exist_ok=True)
    shutil.copy2(toolchain['source'] / 'LICENSE', licenses / 'CrySirror-MPL-2.0.txt')
    for name in ('NOTICE.md', 'NOTICE'):
        notice = toolchain['source'] / name
        if notice.is_file():
            shutil.copy2(notice, licenses / name)
            break
    write_crysirror_source_notice(toolchain['source'], licenses)
    write_crysirror_dependency_licenses(toolchain['source'], licenses, abi)
    project_notices = Path(__file__).resolve().parents[3] / 'THIRD_PARTY_NOTICES.md'
    if project_notices.is_file():
        shutil.copy2(project_notices, licenses / 'THIRD_PARTY_NOTICES.txt')

    jni_dir = app / 'src/main/jniLibs'
    jni_dir.mkdir(parents=True, exist_ok=True)
    shutil.copytree(jni / abi, jni_dir / abi, dirs_exist_ok=True)
    (project / 'local.properties').write_text(f'sdk.dir={args.sdk}\n', encoding='utf-8')

    candidates = [
        args.source / 'icon/icon.png',
        args.source / 'GameData/System/icon.png',
        args.source / 'icon.png',
    ]
    candidates = [candidate for candidate in candidates if candidate.is_file()]
    write_launcher_icons(app, candidates or [template / 'icon.png'])
    return project


def build_crysirror_apk(args, project, gradle):
    env = os.environ.copy()
    env['JAVA_HOME'] = str(args.java_home)
    env['ANDROID_HOME'] = str(args.sdk)
    gradle_home = args.out / '.android-port-cache/gradle9'
    gradle_home.mkdir(parents=True, exist_ok=True)
    env['GRADLE_USER_HOME'] = str(gradle_home)
    run([gradle, '-p', project, '--no-daemon', ':app:assembleDebug'], env=env)
    apk = project / 'app/build/outputs/apk/debug/app-debug.apk'
    if not apk.is_file():
        raise RuntimeError(f'CrySirror APK not produced: {apk}')
    return apk


def verify_crysirror_apk(args, apk, abi):
    verify(args, apk)
    with zipfile.ZipFile(apk) as archive:
        names = set(archive.namelist())
        for library in ('libcrysirror_mobile.so', 'libc++_shared.so'):
            if f'lib/{abi}/{library}' not in names:
                raise RuntimeError(f'CrySirror APK is missing lib/{abi}/{library}')
        if not any(name.startswith('assets/game/') for name in names):
            raise RuntimeError('CrySirror APK is missing bundled game data')
        for notice in ('CRYIRROR-SOURCE.txt', 'CRYIRROR-DEPENDENCIES.txt', 'CrySirror-MPL-2.0.txt'):
            if f'assets/licenses/{notice}' not in names:
                raise RuntimeError(f'CrySirror APK is missing license notice: {notice}')


def run_crysirror_pipeline(args):
    if not args.source.is_dir():
        raise RuntimeError(f'Source directory not found: {args.source}')
    abi = getattr(args, 'crysirror_abi', 'arm64-v8a')
    print(json.dumps({
        'source': str(args.source), 'engine': 'crysirror', 'name': args.name,
        'application_id': args.application_id, 'abi': abi,
    }, ensure_ascii=False, indent=2))
    studio_event('build', engine='crysirror')
    workdir = args.out / '.crysirror-work'
    shutil.rmtree(workdir, ignore_errors=True)
    workdir.mkdir(parents=True, exist_ok=True)
    args.out.mkdir(parents=True, exist_ok=True)
    if args.dry_run:
        stage = workdir / 'game'
        stage_crysirror_game(args.source, stage, args)
        print(f'Dry run complete. Staged CrySirror game: {stage}')
        return
    toolchain = ensure_crysirror_toolchain(args)
    if getattr(args, 'crysirror_skip_native', False):
        jni = workdir / 'jniLibs'
        for library in ('libcrysirror_mobile.so', 'libc++_shared.so'):
            if not (jni / abi / library).is_file():
                raise RuntimeError(f'Prebuilt CrySirror native library missing: {jni / abi / library}')
    else:
        jni = build_crysirror_native(args, toolchain, workdir, abi)
    project = prepare_crysirror_project(args, toolchain, workdir, jni)
    apk = build_crysirror_apk(args, project, toolchain['gradle'])
    verify_crysirror_apk(args, apk, abi)
    final = args.out / f'{args.name}-CrySirror.apk'
    temporary = final.with_name(final.name + '.tmp')
    temporary.unlink(missing_ok=True)
    shutil.move(str(apk), temporary)
    os.replace(temporary, final)
    print(f'APK={final}')
    digest = sha256(final)
    print(f'SHA256={digest}')
    studio_event('export', engine='crysirror', apk=str(final), sha256=digest)
    print('Scope=CrySirror native Android runtime; build/signature verified; headless preflight not applicable')
    if REMEDIATION:
        print(f'Remediation ({len(REMEDIATION)}):')
        for item in REMEDIATION:
            print(f'  - {item}')
    if not args.keep_work:
        shutil.rmtree(workdir)


def build(args, workdir, engine):
    env = os.environ.copy()
    env['JAVA_HOME'] = str(args.java_home)
    env['ANDROID_HOME'] = str(args.sdk)
    gradle_home = args.out / '.android-port-cache/gradle'
    gradle_home.mkdir(parents=True, exist_ok=True)
    env['GRADLE_USER_HOME'] = str(gradle_home)
    proxy = urllib.parse.urlsplit(os.environ.get('HTTPS_PROXY', ''))
    if proxy.hostname:
        user = urllib.parse.unquote(proxy.username or '')
        password = urllib.parse.unquote(proxy.password or '')
        env['GRADLE_OPTS'] = (
            f'-Dhttp.proxyHost={proxy.hostname} -Dhttp.proxyPort={proxy.port or 80} '
            f'-Dhttps.proxyHost={proxy.hostname} -Dhttps.proxyPort={proxy.port or 80} '
            f'-Dhttp.proxyUser={user} -Dhttp.proxyPassword={password}'
        )
    command = [args.gradle, '-p', workdir, '--no-daemon', ':app:assembleDebug']
    for attempt in range(2):
        try:
            run(command, env)
            break
        except subprocess.CalledProcessError:
            if attempt == 1:
                raise
            print('Gradle failed; retrying once with the persistent cache', flush=True)
    output = workdir / 'app/build/outputs/apk/debug/app-debug.apk'
    if not output.is_file():
        raise RuntimeError(f'APK not produced: {output}')
    return output


def verify(args, apk):
    tools = args.sdk / 'build-tools/36.0.0'
    run([tools / 'apksigner', 'verify', '--verbose', apk])
    run([tools / 'zipalign', '-c', '4', apk])
    badging = subprocess.check_output([tools / 'aapt2', 'dump', 'badging', apk], text=True)
    print(badging)
    with zipfile.ZipFile(apk) as archive:
        bad = archive.testzip()
        if bad is not None:
            raise RuntimeError(f'CRC verification failed: {bad}')
        count = sum(1 for name in archive.namelist() if name.startswith('assets/'))
        print(f'assets={count}, entries={len(archive.namelist())}, bytes={apk.stat().st_size}')


class ZipHandler(http.server.BaseHTTPRequestHandler):
    protocol_version = 'HTTP/1.1'

    def do_GET(self):
        self.serve_asset(True)

    def do_HEAD(self):
        self.serve_asset(False)

    def serve_asset(self, include_body):
        path = urllib.parse.unquote(urllib.parse.urlsplit(self.path).path).lstrip('/') or self.server.entry
        name = 'assets/' + path
        if '..' in Path(name).parts:
            self.send_error(403)
            return
        try:
            info = self.server.archive.getinfo(name)
        except KeyError:
            self.send_error(404)
            return
        start, end = 0, info.file_size - 1
        status = 200
        range_header = self.headers.get('Range')
        if range_header:
            match = re.fullmatch(r'bytes=(\d*)-(\d*)', range_header)
            if not match:
                self.send_error(416)
                return
            start_text, end_text = match.groups()
            if start_text:
                start = int(start_text)
            else:
                length = int(end_text)
                start = max(0, info.file_size - length)
            if end_text:
                end = min(int(end_text), end)
            if start >= info.file_size or start > end:
                self.send_error(416)
                return
            status = 206
        length = max(0, end - start + 1)
        self.send_response(status)
        self.send_header('Cache-Control', 'no-store')
        self.send_header('Content-Type', self.server.mime_type(path))
        self.send_header('Content-Length', str(length))
        if status == 206:
            self.send_header('Content-Range', f'bytes {start}-{end}/{info.file_size}')
        self.send_header('Accept-Ranges', 'bytes')
        self.end_headers()
        if not include_body:
            return
        try:
            with self.server.archive_lock:
                with self.server.archive.open(name) as source:
                    source.seek(start)
                    remaining = length
                    while remaining:
                        chunk = source.read(min(65536, remaining))
                        if not chunk:
                            break
                        self.wfile.write(chunk)
                        remaining -= len(chunk)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def log_message(self, format, *args):
        pass


class LocalServer(http.server.ThreadingHTTPServer):
    daemon_threads = True


def mime_type(path):
    for suffix, mime in {
        '.png_': 'image/png', '.ogg_': 'audio/ogg', '.m4a_': 'audio/mp4',
        '.js': 'text/javascript', '.json': 'application/json', '.wasm': 'application/wasm'
    }.items():
        if path.lower().endswith(suffix):
            return mime
    return mimetypes.guess_type(path)[0] or 'application/octet-stream'


class BrowserSession:
    def __init__(self, url):
        try:
            import websocket
        except ImportError as error:
            raise RuntimeError('Local preflight requires websocket-client: python3 -m pip install "websocket-client>=1.8,<2"') from error
        self.socket = websocket.create_connection(url, suppress_origin=True, timeout=15)
        self.next_id = 0
        self.exceptions = []
        self.http_errors = []

    def call(self, method, params=None):
        self.next_id += 1
        request_id = self.next_id
        self.socket.send(json.dumps({'id': request_id, 'method': method, 'params': params or {}}))
        while True:
            message = json.loads(self.socket.recv())
            if message.get('id') == request_id:
                if 'error' in message:
                    raise RuntimeError(f'DevTools {method}: {message["error"]}')
                return message.get('result', {})
            if message.get('method') == 'Runtime.exceptionThrown':
                details = message['params']['exceptionDetails']
                self.exceptions.append(details.get('exception', {}).get('description') or details.get('text'))
            elif message.get('method') == 'Network.responseReceived':
                response = message['params']['response']
                url = response.get('url', '')
                # Browsers probe /favicon.ico on their own; WebView never does
                # and no game references it.
                if response.get('status', 0) >= 400 and not url.endswith('/favicon.ico'):
                    self.http_errors.append({'status': response['status'], 'url': url})

    def evaluate(self, expression, await_promise=False):
        result = self.call('Runtime.evaluate', {
            'expression': expression, 'returnByValue': True, 'awaitPromise': await_promise
        })
        if result.get('exceptionDetails'):
            details = result['exceptionDetails']
            script_id = details.get('scriptId')
            line = details.get('lineNumber')
            if script_id and line is not None:
                try:
                    self.call('Debugger.enable')
                    source = self.call('Debugger.getScriptSource', {'scriptId': script_id}).get('scriptSource', '')
                    lines = source.splitlines()
                    details['sourceSnippet'] = lines[max(0, line - 4):line + 5]
                except Exception:
                    pass
            raise RuntimeError(json.dumps(details, ensure_ascii=False))
        return result.get('result', {}).get('value')

    def wait_for(self, expression, ready, timeout=45):
        deadline = time.monotonic() + timeout
        last = None
        while time.monotonic() < deadline:
            last = self.evaluate(expression)
            if ready(last):
                return last
            time.sleep(0.25)
        raise TimeoutError(f'Browser state did not become ready: {last}')

    def screenshot(self, path):
        data = self.call('Page.captureScreenshot', {'format': 'png', 'fromSurface': True})['data']
        path.write_bytes(base64.b64decode(data))

    def close(self):
        self.socket.close()


STATE_EXPRESSION = r'''(() => {
    const scene = typeof SceneManager !== 'undefined' ? SceneManager._scene : null;
    const renderer = typeof Graphics !== 'undefined' ? (Graphics._app && Graphics._app.renderer) || Graphics._renderer : null;
    let glError = null;
    if (renderer && renderer.gl) {
        while (renderer.gl.getError() !== 0) {}
        if (Graphics._app && Graphics._app.stage) renderer.render(Graphics._app.stage);
        glError = renderer.gl.getError();
    }
    let imagesReady = null;
    let imageError = null;
    if (typeof ImageManager !== 'undefined' && ImageManager.isReady) {
        try {
            imagesReady = ImageManager.isReady();
        } catch (error) {
            imagesReady = false;
            imageError = Array.isArray(error) ? error.slice(0, 2).join(': ') : String(error);
        }
    }
    return {
        scene: scene ? scene.constructor.name : null,
        started: scene ? scene._started : null,
        busy: scene && typeof scene.isBusy === 'function' ? scene.isBusy() : false,
        fadeDuration: scene ? scene._fadeDuration : null,
        imagesReady,
        imageError,
        fontsReady: typeof FontManager !== 'undefined' && FontManager.isReady ? FontManager.isReady() : null,
        commandActive: scene && scene._commandWindow ? scene._commandWindow.active : null,
        commandBusy: scene && scene._commandWindow && scene._commandWindow.isBusy ? scene._commandWindow.isBusy() : null,
        messageBusy: typeof $gameMessage !== 'undefined' && $gameMessage ? $gameMessage.isBusy() : null,
        documentFocus: document.hasFocus(),
        gameActive: typeof SceneManager !== 'undefined' && SceneManager.isGameActive ? SceneManager.isGameActive() : null,
        mapId: typeof $gameMap !== 'undefined' && $gameMap ? $gameMap.mapId() : null,
        player: typeof $gamePlayer !== 'undefined' && $gamePlayer ? [$gamePlayer.x, $gamePlayer.y] : null,
        frame: typeof Graphics !== 'undefined' && Graphics.frameCount,
        glError,
        maxTextureSize: renderer && renderer.gl ? renderer.gl.getParameter(renderer.gl.MAX_TEXTURE_SIZE) : null,
        mainError: typeof main !== 'undefined' && main.error ? String(main.error) : null
    };
})()'''

SAVE_EXPRESSION = r'''(async () => {
    const saveName = DataManager.makeSavename(99);
    await DataManager.saveGame(99);
    if (StorageManager.updateForageKeys) await StorageManager.updateForageKeys();
    let directBytes = null;
    if (typeof localforage !== 'undefined' && StorageManager.forageKey) {
        const data = await localforage.getItem(StorageManager.forageKey(saveName));
        directBytes = data && (data.byteLength || data.length);
    }
    const exists = StorageManager.exists ? StorageManager.exists(saveName) : null;
    await DataManager.loadGame(99);
    const loaded = {
        mapId: $gameMap.mapId(),
        player: [$gamePlayer.x, $gamePlayer.y]
    };
    if (StorageManager.remove) await StorageManager.remove(saveName);
    if (StorageManager.updateForageKeys) await StorageManager.updateForageKeys();
    return {exists, directBytes, loaded};
})()'''


GENERIC_EXPRESSION = r'''(() => ({
    ready: document.readyState,
    title: document.title,
    bodyTextLength: document.body ? document.body.innerText.trim().length : 0,
    bodyPreview: document.body ? document.body.innerText.trim().slice(0, 500) : '',
    controls: [...document.querySelectorAll('button, input, a, [role="button"]')].filter(element => element.getClientRects().length > 0 && getComputedStyle(element).visibility !== 'hidden').length,
    canvasCount: document.querySelectorAll('canvas').length,
    bodyChildren: document.body ? [...document.body.children].map(element => element.tagName).slice(0, 30) : [],
    electronApp: !!window.electronApp,
    baseURI: document.baseURI,
    baseTag: document.querySelector('base') ? document.querySelector('base').href : null,
    appDir: window.__BSE_APP_DIR__ || null,
    releaseMode: window.__releaseMode,
    gameDataType: typeof GameData,
    stateType: typeof state,
    settingsDisplay: document.querySelector('#settings') ? getComputedStyle(document.querySelector('#settings')).display : null,
    previewDisplay: document.querySelector('#preview') ? getComputedStyle(document.querySelector('#preview')).display : null,
    stageClass: document.querySelector('#stage') ? document.querySelector('#stage').className : null,
    stageZoom: document.querySelector('#preview > .wrap') ? getComputedStyle(document.querySelector('#preview > .wrap')).transform : null,
    stageRect: (() => {
        const rect = document.querySelector('#stage')?.getBoundingClientRect();
        return rect ? [rect.width, rect.height] : null;
    })(),
    bodyClass: document.body ? document.body.className : '',
    documentClass: document.documentElement ? document.documentElement.className : '',
    lastDiv: (() => {
        if (!document.body) return null;
        const element = [...document.body.children].reverse().find(item => item.tagName === 'DIV');
        if (!element) return null;
        const style = getComputedStyle(element);
        return {id: element.id, className: element.className, display: style.display, visibility: style.visibility, opacity: style.opacity, children: element.childElementCount, html: element.innerHTML.slice(0, 500)};
    })(),
    visibleImages: [...document.images].filter(image => image.getClientRects().length && getComputedStyle(image).visibility !== 'hidden').length
}))()'''

GENERIC_STORAGE_EXPRESSION = r'''(async () => {
    const key = '__rmmz_preflight__';
    localStorage.setItem(key, 'ok');
    const value = localStorage.getItem(key);
    localStorage.removeItem(key);
    return {ok: value === 'ok', cleared: localStorage.getItem(key) === null};
})()'''


def run_rpgm_preflight(session, report_dir):
    startup = session.wait_for(STATE_EXPRESSION, lambda state: state and state['scene'] in ('Scene_Splash', 'Scene_Title', 'Scene_Map') and state['started'], timeout=60)
    if startup['scene'] == 'Scene_Splash':
        session.evaluate("""(() => {
            const scene = SceneManager._scene;
            if (typeof scene.gotoTitle === 'function') scene.gotoTitle();
            else SceneManager.goto(Scene_Title);
            return true;
        })()""")
    title = session.wait_for(STATE_EXPRESSION, lambda state: state and state['scene'] in ('Scene_Title', 'Scene_Map') and state['started'] and not state['busy'], timeout=60)
    session.screenshot(report_dir / 'title.png')
    if title['scene'] == 'Scene_Title':
        session.evaluate("""(() => {
            const scene = SceneManager._scene;
            if (scene._commandWindow && typeof scene._commandWindow.processOk === 'function') scene._commandWindow.processOk();
            else scene.commandNewGame();
            return true;
        })()""")
    current = session.wait_for(STATE_EXPRESSION, lambda state: state and state['scene'] == 'Scene_Map', timeout=60)
    settle_deadline = time.monotonic() + 20
    while (current['busy'] or (current['fadeDuration'] or 0) > 0) and time.monotonic() < settle_deadline:
        time.sleep(0.25)
        current = session.evaluate(STATE_EXPRESSION)
    message_deadline = time.monotonic() + 5
    while time.monotonic() < message_deadline and not current['messageBusy']:
        time.sleep(0.25)
        current = session.evaluate(STATE_EXPRESSION)
    if current['messageBusy']:
        time.sleep(1.0)
        current = session.evaluate(STATE_EXPRESSION)
    session.screenshot(report_dir / 'map.png')
    save = session.evaluate(SAVE_EXPRESSION, await_promise=True)
    failures = []
    for label, state in (('title', title), ('map', current)):
        if state.get('imageError'):
            failures.append(f'{label} image error: {state["imageError"]}')
        if state.get('imagesReady') is False:
            failures.append(f'{label} images are not ready')
        if state.get('glError') not in (None, 0):
            failures.append(f'{label} WebGL error: {state["glError"]}')
        if state.get('fontsReady') is False:
            failures.append(f'{label} fonts are not ready')
        if state.get('mainError'):
            failures.append(f'{label} error: {state["mainError"]}')
    if current['mapId'] is None:
        failures.append('Map did not load')
    if not save['exists'] or not save['loaded']['mapId']:
        failures.append('Save/load verification failed')
    return title, current, save, failures


def run_generic_preflight(session, report_dir):
    session.screenshot(report_dir / 'startup.png')
    startup = session.wait_for(GENERIC_EXPRESSION, lambda state: state['ready'] == 'complete' and (state['bodyTextLength'] > 0 or state['controls'] > 0 or state['canvasCount'] > 0), timeout=60)
    session.screenshot(report_dir / 'title.png')
    save = session.evaluate(GENERIC_STORAGE_EXPRESSION, await_promise=True)
    failures = []
    if startup['bodyTextLength'] == 0 and startup['controls'] == 0:
        failures.append('No visible text or interactive controls')
    if not save['ok'] or not save['cleared']:
        failures.append('localStorage round-trip failed')
    return startup, None, save, failures


def free_port():
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        return sock.getsockname()[1]


def find_browser(explicit):
    candidates = [Path(explicit)] if explicit else []
    for base in (TOOLCHAIN_HOME / 'chrome', Path('.tools/chrome').resolve()):
        if base.is_dir():
            candidates += list(base.glob('chrome-mac-*/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing'))
            candidates += list(base.glob('chrome-linux64/chrome'))
    if not explicit:
        candidates += [
            Path.home() / 'Library/Caches/rmmz-preflight/chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing',
            Path('/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'),
            Path('/Applications/Chromium.app/Contents/MacOS/Chromium'),
            Path(os.environ.get('PROGRAMFILES', 'C:/Program Files')) / 'Google/Chrome/Application/chrome.exe',
            Path(os.environ.get('PROGRAMFILES(X86)', 'C:/Program Files (x86)')) / 'Google/Chrome/Application/chrome.exe',
            Path(os.environ.get('LOCALAPPDATA', '')) / 'Google/Chrome/Application/chrome.exe'
        ]
        candidates += [shutil.which(name) for name in ('google-chrome', 'chromium', 'chromium-browser')]
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            return Path(candidate).resolve()
    raise RuntimeError('No Chromium browser found. Pass --browser /path/to/chrome')


def find_asset_in_source(source, rel, assets):
    roots = []
    try:
        roots.append(game_root(source))
    except Exception:
        pass
    roots += [source, source / 'data_Win', source / 'www']
    for root in roots:
        for candidate in (root / rel, root / (rel + '_')):
            if candidate.is_file():
                return candidate
    name = Path(rel).name
    for root in roots + [assets / 'base.asar', assets / 'app.asar']:
        for sub in ('img', 'audio', 'data', 'fonts'):
            base = root / sub
            if not base.is_dir():
                continue
            for candidate in base.rglob(name):
                if candidate.is_file():
                    return candidate
            for candidate in base.rglob('*'):
                if candidate.is_file() and candidate.name.lower() == name.lower():
                    return candidate
    return None


def repair_assets(assets, source, http_errors):
    repairs = []
    seen = set()
    for error in http_errors:
        if error.get('status') != 404:
            continue
        rel = urllib.parse.unquote(urllib.parse.urlsplit(error['url']).path).lstrip('/')
        if not rel or rel in seen:
            continue
        seen.add(rel)
        target = assets / rel
        if target.is_file():
            continue
        candidate = find_asset_in_source(source, rel, assets)
        if not candidate:
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(candidate, target)
        repairs.append((rel, str(candidate)))
        record_remediation(f'repaired missing asset: {rel} <- {candidate}')
    if repairs and (assets / 'asset-index.json').is_file():
        write_asset_manifest(assets)
    return repairs


def preflight_apk(args, apk, assets, report_dir, engine):
    browser = find_browser(args.browser)
    version = subprocess.check_output([browser, '--version'], text=True).strip()
    entry = entry_path(assets, engine)
    report_dir.mkdir(parents=True, exist_ok=True)
    process = None
    session = None
    server = None
    with zipfile.ZipFile(apk) as archive, tempfile.TemporaryDirectory(prefix='rmmz-preflight-') as profile:
        server = LocalServer(('127.0.0.1', 0), ZipHandler)
        server.archive = archive
        server.archive_lock = threading.Lock()
        server.entry = entry
        server.mime_type = mime_type
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        port = server.server_address[1]
        debug_port = free_port()
        url = f'http://127.0.0.1:{port}/{urllib.parse.quote(entry)}'
        command = [
            browser, '--headless=new', '--no-first-run', '--no-default-browser-check',
            '--disable-background-networking', '--disable-sync', '--disable-extensions',
            '--mute-audio', '--autoplay-policy=no-user-gesture-required',
            '--window-size=1230,703', f'--remote-debugging-port={debug_port}',
            f'--user-data-dir={profile}', 'about:blank'
        ]
        try:
            process = subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            deadline = time.monotonic() + 30
            target = None
            while time.monotonic() < deadline:
                try:
                    targets = json.load(urllib.request.urlopen(f'http://127.0.0.1:{debug_port}/json/list', timeout=2))
                    target = next((item for item in targets if item.get('type') == 'page'), None)
                    if target:
                        break
                except Exception:
                    pass
                time.sleep(0.25)
            if not target:
                raise RuntimeError('Chromium did not expose a DevTools page target')
            session = BrowserSession(target['webSocketDebuggerUrl'])
            session.call('Runtime.enable')
            session.call('Network.enable')
            session.call('Page.enable')
            session.call('Page.addScriptToEvaluateOnNewDocument', {'source': (assets / 'compat.js').read_text(encoding='utf-8')})
            session.call('Emulation.setFocusEmulationEnabled', {'enabled': True})
            session.call('Page.bringToFront')
            navigation = session.call('Page.navigate', {'url': url})
            if navigation.get('errorText'):
                raise RuntimeError(f'Chromium navigation failed: {navigation["errorText"]}')
            if engine == 'electron':
                session.wait_for(GENERIC_EXPRESSION, lambda state: state['ready'] == 'complete', timeout=60)
                session.evaluate((assets / 'electron-start.js').read_text(encoding='utf-8'))
                mode = 'electron-generic'
                title, current, save, failures = run_generic_preflight(session, report_dir)
                scope = 'Electron packaged startup, DOM and localStorage; gameplay is not scripted; Android WebView and device GPU require device validation'
            else:
                mode = 'rpgm'
                title, current, save, failures = run_rpgm_preflight(session, report_dir)
                scope = 'Packaged web assets and Chromium gameplay; Android WebView and device GPU require device validation'
            failures.extend(session.exceptions)
            suggestions = []
            for failure in failures:
                for token in re.findall(r'[\w./-]+\.(?:png|jpg|jpeg|webp|ogg|m4a|json|js)', str(failure)):
                    if (assets / token).is_file() and token not in suggestions:
                        suggestions.append(token)
            for error in session.http_errors:
                if error['status'] != 404:
                    failures.append(f'HTTP {error["status"]}: {error["url"]}')
                    continue
                path = urllib.parse.unquote(urllib.parse.urlsplit(error['url']).path).lstrip('/')
                if any(candidate.is_file() for candidate in (assets / path, assets / (path + '_'))):
                    failures.append(f'Packaged asset not served: {path}')
                elif find_asset_in_source(args.source, path, assets):
                    failures.append(f'Missing asset available in source: {path}')
            report = {
                'ok': not failures,
                'mode': mode,
                'scope': scope,
                'browser': str(browser),
                'browserVersion': version,
                'apkSha256': sha256(apk),
                'title': title,
                'map': current,
                'save': save,
                'exceptions': session.exceptions,
                'httpErrors': session.http_errors,
                'failures': failures,
                'remediation': list(REMEDIATION),
                'cheat': getattr(args, 'cheat_summary', None),
                'suggestions': suggestions,
                'inputProfile': getattr(args, 'input_profile', None)
            }
            report_path = report_dir / 'report.json'
            report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
            print(f'Preflight report: {report_path}')
            return report
        except Exception as error:
            failure_report = {
                'ok': False,
                'mode': locals().get('mode'),
                'scope': 'Packaged web assets and Chromium startup; Android WebView and device GPU require device validation',
                'browser': str(browser),
                'browserVersion': version,
                'apkSha256': sha256(apk),
                'title': locals().get('title'),
                'map': locals().get('current'),
                'save': locals().get('save'),
                'exceptions': session.exceptions if session else [],
                'httpErrors': session.http_errors if session else [],
                'failures': [str(error)],
                'remediation': list(REMEDIATION),
                'cheat': getattr(args, 'cheat_summary', None),
                'suggestions': [],
                'inputProfile': getattr(args, 'input_profile', None)
            }
            report_path = report_dir / 'report.json'
            report_path.write_text(json.dumps(failure_report, ensure_ascii=False, indent=2), encoding='utf-8')
            print(f'Preflight report: {report_path}')
            return failure_report
        finally:
            if session:
                session.close()
            if process:
                process.terminate()
                try:
                    process.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    process.kill()
            if server:
                server.shutdown()
                server.server_close()
            thread.join(timeout=5)


def sha256(path):
    digest = hashlib.sha256()
    with path.open('rb') as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def java_major(home):
    try:
        output = subprocess.check_output(
            [str(home / 'bin/java'), '-version'], text=True, stderr=subprocess.STDOUT, timeout=60
        )
        match = re.search(r'version "(\d+)', output)
        return int(match.group(1)) if match else 0
    except (OSError, subprocess.SubprocessError):
        return 0


def gradle_version(path):
    try:
        output = subprocess.check_output(
            [str(path), '--version'], text=True, stderr=subprocess.STDOUT, timeout=120
        )
        match = re.search(r'Gradle (\d+\.\d+\.\d+)', output)
        return match.group(1) if match else ''
    except (OSError, subprocess.SubprocessError):
        return ''


def find_sdk():
    candidates = [
        os.environ.get('ANDROID_HOME'),
        os.environ.get('ANDROID_SDK_ROOT'),
        TOOLCHAIN_HOME / 'android-sdk',
        Path('.tools/android-sdk').resolve(),
        Path.home() / 'Library/Android/sdk',
        Path.home() / 'Android/Sdk',
        Path('/opt/android-sdk'),
        Path('/usr/lib/android-sdk'),
    ]
    for candidate in candidates:
        if not candidate:
            continue
        path = Path(candidate).expanduser()
        if (path / 'build-tools/36.0.0').is_dir() and (path / 'platforms/android-36').is_dir():
            return path.resolve()
    raise RuntimeError('Android SDK with build-tools 36.0.0 and platform 36 not found. Set ANDROID_HOME or pass --sdk.')


def find_java_home():
    candidates = []
    for base in (TOOLCHAIN_HOME / 'jdk-17', Path('.tools/jdk-17').resolve()):
        if base.is_dir():
            candidates += [base / 'Contents/Home', *base.glob('*/Contents/Home'), *base.glob('jdk-17*')]
    if os.environ.get('JAVA_HOME'):
        candidates.append(os.environ['JAVA_HOME'])
    if sys.platform == 'darwin':
        try:
            candidates.append(subprocess.check_output(
                ['/usr/libexec/java_home'], text=True, stderr=subprocess.DEVNULL
            ).strip())
        except (OSError, subprocess.CalledProcessError):
            pass
        candidates += [
            '/opt/homebrew/opt/openjdk/libexec/openjdk.jdk/Contents/Home',
            '/opt/homebrew/opt/openjdk@17/libexec/openjdk.jdk/Contents/Home',
        ]
    candidates += ['/usr/lib/jvm/default-java', '/usr/lib/jvm/java-17-openjdk-amd64']
    for candidate in candidates:
        if candidate and (Path(candidate) / 'bin/java').is_file() and java_major(Path(candidate)) >= 17:
            return Path(candidate).expanduser().resolve()
    raise RuntimeError('JDK 17+ not found. Set JAVA_HOME or pass --java-home.')


def find_gradle():
    candidates = [
        TOOLCHAIN_HOME / 'gradle-8.14.5/bin/gradle',
        Path('.tools/gradle-8.14.5/bin/gradle').resolve(),
    ]
    if os.environ.get('GRADLE_HOME'):
        candidates.append(Path(os.environ['GRADLE_HOME']) / 'bin/gradle')
    candidates.append(shutil.which('gradle'))
    candidates += [
        path
        for path in (Path.home() / '.gradle/wrapper/dists/gradle-8.14.5-bin').glob('*/gradle-8.14.5/bin/gradle')
    ]
    for candidate in candidates:
        if candidate and Path(candidate).is_file() and gradle_version(Path(candidate)) == '8.14.5':
            return Path(candidate).expanduser().resolve()
    raise RuntimeError('Gradle 8.14.5 not found. Install Gradle or pass --gradle.')


def parse_args():
    parser = argparse.ArgumentParser(
        description='Package HTML5 / RPG Maker MV/MZ / Electron / supported VN / Godot games into a single Android APK.',
        epilog='One command: python3 pc2android.py /path/to/game'
    )
    parser.add_argument('--source', required=True, type=Path, help='Game folder or data_Win/www folder')
    parser.add_argument('--name', required=True, help='Display name used for APK filename and Android label')
    parser.add_argument('--application-id', required=True, help='Android package id, e.g. com.example.game')
    parser.add_argument('--out', type=Path, default=Path('.'), help='Output directory (default: current directory)')
    parser.add_argument('--engine', choices=['auto', 'rmmz', 'rmmv', 'nwjs', 'electron', 'crysirror', 'godot'], default='auto')
    parser.add_argument('--dry-run', action='store_true', help='Only detect and stage files, do not build APK')
    parser.add_argument('--preflight', action='store_true', help='Validate packaged scenes and saves in headless Chromium')
    parser.add_argument('--browser', type=Path, help='Chrome or Chromium executable used by --preflight')
    parser.add_argument('--keep-work', action='store_true', help='Keep the generated Android project')
    parser.add_argument('--cheat', action='store_true', help='Apply RPG Maker cheats: negate item prices and prepend 1 to nonzero enemy exp')
    parser.add_argument('--sdk', type=Path, help='Android SDK root (default: ANDROID_HOME or ~/Library/Android/sdk)')
    parser.add_argument('--java-home', type=Path, help='JDK 17+ home (default: JAVA_HOME or /usr/libexec/java_home)')
    parser.add_argument('--gradle', type=Path, help='Gradle 8.14.5 executable (default: gradle on PATH)')
    parser.add_argument('--localization-source', choices=['workbook', 'hymt3'], default='workbook', help='Localization source for supported engines (default: workbook)')
    parser.add_argument('--localization-engine', choices=['krkr', 'reallive', 'malie', 'siglus'], default=None, help='Localization adapter for non-QLIE games: writes a translation override artifact (runtime mounting is a separate step; see acceptance/device-checklist.md)')
    parser.add_argument('--hymt3-model', type=Path, default=TOOLCHAIN_HOME / 'hymt3' / HYMT3_MODEL_NAME, help='Local Hy-MT3 GGUF model path')
    parser.add_argument('--hymt3-server', help='Existing OpenAI-compatible Hy-MT3 server URL')
    parser.add_argument('--hymt3-workers', type=int, default=max(1, min(16, math.ceil((os.cpu_count() or 1) * 0.6))), help='Concurrent Hy-MT3 requests (default: 60%% CPU cores, rounded up)')
    parser.add_argument('--hymt3-limit', type=int, help='Translate only the first N workbook rows for testing')
    parser.add_argument('--hymt3-cache', type=Path, help='Resumable Hy-MT3 translation cache JSON')
    args = parser.parse_args()
    args.source = args.source.expanduser().resolve()
    args.out = args.out.expanduser().resolve()
    args.crysirror_source = Path(
        os.environ.get('CRYSIRROR_SOURCE') or (TOOLCHAIN_HOME / 'crysirror')
    ).expanduser()
    args.crysirror_abi = os.environ.get('CRYSIRROR_ABI', 'arm64-v8a')
    args.crysirror_gradle = (
        Path(os.environ['CRYSIRROR_GRADLE']).expanduser()
        if os.environ.get('CRYSIRROR_GRADLE') else None
    )
    args.crysirror_skip_native = False
    args.sdk = Path(args.sdk).expanduser().resolve() if args.sdk else None
    args.java_home = Path(args.java_home).expanduser().resolve() if args.java_home else None
    args.gradle = Path(args.gradle).expanduser().resolve() if args.gradle else None
    args.hymt3_model = Path(args.hymt3_model).expanduser().resolve()
    args.hymt3_cache = Path(args.hymt3_cache).expanduser().resolve() if args.hymt3_cache else None
    if not 1 <= args.hymt3_workers <= 64:
        parser.error('--hymt3-workers must be between 1 and 64')
    if args.hymt3_limit is not None and args.hymt3_limit <= 0:
        parser.error('--hymt3-limit must be positive')
    if args.localization_engine and args.localization_source == 'hymt3':
        parser.error('--localization-engine cannot be combined with --localization-source hymt3')
    args.crysirror_source = Path(args.crysirror_source).expanduser().resolve() if args.crysirror_source else None
    args.crysirror_gradle = Path(args.crysirror_gradle).expanduser().resolve() if args.crysirror_gradle else None
    if args.dry_run and args.preflight:
        parser.error('--preflight cannot be combined with --dry-run')
    if args.preflight:
        args.browser = find_browser(args.browser)
    if not args.application_id or not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z][A-Za-z0-9_]*)+', args.application_id):
        parser.error('--application-id must be a valid Java package name')
    if not args.dry_run:
        requested = detect_engine(args.source) if args.engine == 'auto' else args.engine
        native_backend = requested in ('crysirror', 'godot')
        toolchain = ensure_toolchain(
            need_browser=args.preflight and not native_backend,
            need_gradle=not native_backend
        )
        args.sdk = args.sdk or toolchain['sdk']
        args.java_home = args.java_home or toolchain['java_home']
        args.gradle = args.gradle or toolchain.get('gradle')
        if args.preflight and not args.browser and not native_backend:
            args.browser = toolchain.get('browser')
        if not args.sdk.is_dir() or not args.java_home.is_dir():
            parser.error('Set --sdk and --java-home to an Android SDK root and JDK 17 home')
    return args


def patch_rpgm_json(path, patcher):
    try:
        data = json.loads(path.read_text(encoding='utf-8-sig'))
    except (OSError, ValueError):
        return 0
    count = patcher(data)
    if count:
        temporary = path.with_name(path.name + '.cheat-tmp')
        text = json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace(f'"{NEG_ZERO}"', '-0')
        temporary.write_text(text, encoding='utf-8')
        os.replace(temporary, path)
    return count


def patch_item_prices(data):
    count = 0
    entries = data.values() if isinstance(data, dict) else data
    for item in entries:
        if not isinstance(item, dict):
            continue
        price = item.get('price')
        if isinstance(price, bool) or not isinstance(price, (int, float)):
            continue
        if price > 0:
            item['price'] = -price
            count += 1
        elif price == 0:
            item['price'] = NEG_ZERO
            count += 1
    return count


def patch_enemy_exp(data):
    count = 0
    entries = data.values() if isinstance(data, dict) else data
    for enemy in entries:
        if not isinstance(enemy, dict):
            continue
        exp = enemy.get('exp')
        if isinstance(exp, bool) or not isinstance(exp, (int, float)) or exp == 0:
            continue
        sign = -1 if exp < 0 else 1
        enemy['exp'] = sign * int('1' + str(abs(int(exp))))
        count += 1
    return count


CHEAT_KEYWORDS = (
    'price', 'exp', 'gold', 'money', 'item', 'shop', 'enemy', 'experience',
    '所持金', '価格', 'ゴールド', '経験値', 'アイテム'
)
TEXT_SUFFIXES = {'.js', '.json', '.html', '.txt', '.xml', '.csv', '.ini', '.cfg'}


def scan_keyword_files(assets, keywords, limit=8):
    hits = []
    for path in assets.rglob('*'):
        if not path.is_file() or path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        try:
            if path.stat().st_size > 20 * 1024 * 1024:
                continue
            text = path.read_text(encoding='utf-8', errors='ignore').lower()
        except OSError:
            continue
        counts = {keyword: text.count(keyword.lower()) for keyword in keywords}
        score = sum(counts.values())
        if score:
            hits.append((score, path.relative_to(assets).as_posix(), counts))
    hits.sort(reverse=True)
    return hits[:limit]


def format_keyword_counts(counts):
    return ', '.join(f'{keyword}={count}' for keyword, count in counts.items() if count)


def patch_price_tree(value):
    count = 0
    if isinstance(value, dict):
        for key, item in value.items():
            if key == 'price' and isinstance(item, (int, float)) and not isinstance(item, bool):
                if item > 0:
                    value[key] = -item
                    count += 1
                elif item == 0:
                    value[key] = NEG_ZERO
                    count += 1
            else:
                count += patch_price_tree(item)
    elif isinstance(value, list):
        for item in value:
            count += patch_price_tree(item)
    return count


def patch_gamedata_prices(assets):
    count = 0
    for path in assets.rglob('GameData.js'):
        try:
            text = path.read_text(encoding='utf-8')
        except OSError:
            continue
        marker = 'window.__GAME_DATA__'
        if marker not in text:
            continue
        start = text.index('{', text.index(marker))
        end = text.rindex('}') + 1
        try:
            data = json.loads(text[start:end])
        except ValueError:
            continue
        changed = patch_price_tree(data)
        if not changed:
            continue
        body = json.dumps(data, ensure_ascii=False, separators=(',', ':')).replace(f'"{NEG_ZERO}"', '-0')
        temporary = path.with_name(path.name + '.cheat-tmp')
        temporary.write_text(text[:start] + body + text[end:], encoding='utf-8')
        os.replace(temporary, path)
        count += changed
    return count


def apply_cheats(assets):
    seen = set()
    items = enemies = 0
    for root in (assets / 'data', assets / 'base.asar/data', assets / 'app.asar/data', assets / 'www/data'):
        root = root.resolve()
        if not root.is_dir() or root in seen:
            continue
        seen.add(root)
        items += patch_rpgm_json(root / 'Items.json', patch_item_prices)
        enemies += patch_rpgm_json(root / 'Enemies.json', patch_enemy_exp)
    items += patch_gamedata_prices(assets)
    summary = {'items': items, 'enemies': enemies, 'candidates': []}
    if items or enemies:
        print(f'Cheat: negated {items} item price(s), boosted {enemies} enemy exp value(s)', flush=True)
        if items and not enemies:
            print('Cheat: no enemy exp fields found; only prices were patched', flush=True)
    else:
        print('Cheat: no supported RPG Maker/GameData price or exp fields found; skipped', flush=True)
        hits = scan_keyword_files(assets, CHEAT_KEYWORDS)
        if hits:
            print('Cheat candidates (inspect these files to add an adapter):', flush=True)
            for _, relative, counts in hits:
                print(f'  - {relative} ({format_keyword_counts(counts)})', flush=True)
        summary['candidates'] = [relative for _, relative, _ in hits]
    return summary


def run_pipeline(args):
    engine = detect_engine(args.source) if args.engine == 'auto' else args.engine
    studio_event('inspect', engine=engine, source=str(args.source))
    if engine == 'godot':
        if args.dry_run:
            from godot_backend import detect_godot_source
            source = detect_godot_source(args.source)
            if source is None:
                raise RuntimeError(f'Unrecognized Godot source: {args.source}')
            print(json.dumps({'source': str(args.source), 'engine': engine, 'inputs': source.as_dict()['inputs']}, ensure_ascii=False, indent=2))
            return
        from godot_backend import run_godot_pipeline
        studio_event('build', engine='godot')
        return run_godot_pipeline(args)
    if not args.source.is_dir():
        raise RuntimeError(f'Source directory not found: {args.source}')
    if engine == 'crysirror':
        return run_crysirror_pipeline(args)
    if engine in ('windows', 'unknown'):
        raise RuntimeError('This tool handles RPG Maker MV/MZ, NW.js, Electron, CrySirror-supported VN and Godot games. Use Winlator for unsupported Windows-native engines.')
    print(json.dumps({'source': str(args.source), 'engine': engine, 'name': args.name, 'application_id': args.application_id}, ensure_ascii=False, indent=2))
    workdir = args.out / '.android-port-work'
    if workdir.exists():
        shutil.rmtree(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    args.out.mkdir(parents=True, exist_ok=True)
    if engine == 'electron':
        stage_electron(args.source, workdir / 'app/src/main/assets')
    else:
        copy_common(game_root(args.source), workdir / 'app/src/main/assets')
    if engine in ('rmmz', 'rmmv'):
        split_large_plugin_images(workdir / 'app/src/main/assets')
    write_project(workdir, args, engine)
    assets = workdir / 'app/src/main/assets'
    if engine in ('rmmz', 'rmmv') and uses_access_sync(assets):
        write_asset_manifest(assets)
    if args.cheat:
        args.cheat_summary = apply_cheats(assets)
    if args.dry_run:
        print(f'Dry run complete. Staged project: {workdir}')
        studio_event('dry-run', engine=engine, staged=str(workdir))
        return
    studio_event('build', engine=engine)
    apk = build(args, workdir, engine)
    verify(args, apk)
    studio_event('verify', engine=engine, apk=str(apk))
    if args.preflight:
        report_dir = args.out / f'{args.name}-preflight'
        for attempt in range(3):
            report = preflight_apk(args, apk, assets, report_dir, engine)
            if report['ok']:
                break
            repairs = repair_assets(assets, args.source, report.get('httpErrors') or [])
            if not repairs or attempt == 2:
                raise RuntimeError(f'Local preflight failed: {report.get("failures")}')
            print(f'Repaired {len(repairs)} missing asset(s) from source; rebuilding')
            record_remediation(f'rebuilt after asset repair (pass {attempt + 1})')
            apk = build(args, workdir, engine)
            verify(args, apk)
    final = args.out / f'{args.name}-WebView.apk'
    temporary = final.with_name(final.name + '.tmp')
    if temporary.exists():
        temporary.unlink()
    shutil.move(str(apk), temporary)
    os.replace(temporary, final)
    print(f'APK={final}')
    digest = sha256(final)
    print(f'SHA256={digest}')
    studio_event('export', engine=engine, apk=str(final), sha256=digest)
    if REMEDIATION:
        print(f'Remediation ({len(REMEDIATION)}):')
        for item in REMEDIATION:
            print(f'  - {item}')
    if not args.keep_work:
        shutil.rmtree(workdir)


def derive_identity(project):
    try:
        root = game_root(project)
    except Exception:
        root = project
    name = None
    index = root / 'index.html'
    if index.is_file():
        match = re.search(r'<title[^>]*>(.*?)</title>', index.read_text(encoding='utf-8', errors='ignore'), re.I | re.S)
        if match:
            name = re.sub(r'\s+', ' ', match.group(1)).strip()
    if not name:
        package = root / 'package.json'
        if package.is_file():
            try:
                data = json.loads(package.read_text(encoding='utf-8'))
                name = data.get('productName') or (data.get('window') or {}).get('title')
            except (OSError, ValueError):
                pass
    if not name:
        name = project.name
    if name.isdigit() or len(name) <= 2:
        executables = sorted(
            path for path in root.glob('*.exe')
            if path.stem.lower() not in {'uninstall', 'エンジン設定'}
            and '_chs_' not in path.stem.lower()
        )
        if executables:
            name = executables[0].stem
    name = re.sub(r'[\\/:*?"<>|\x00-\x1f]', '', name).strip() or 'Game'
    slug = re.sub(r'[^a-z0-9]', '', name.lower())
    if not re.fullmatch(r'[a-z][a-z0-9]{2,}', slug):
        slug = 'g' + hashlib.sha1(name.encode('utf-8')).hexdigest()[:10]
    return name, f'com.pc2android.{slug}'


def download_file(url, destination):
    destination = Path(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    curl = shutil.which('curl')
    if not curl:
        raise RuntimeError('curl is required for downloads. Install curl and retry.')
    print(f'Downloading {url}', flush=True)
    for attempt in range(3):
        result = subprocess.run(
            [curl, '-fL', '--retry', '3', '--connect-timeout', '30', '--progress-bar', '-o', str(destination), url],
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True
        )
        if result.returncode == 0 and destination.is_file() and destination.stat().st_size >= 1024 * 1024:
            print(f'  saved {destination.stat().st_size / 1e6:.0f} MB', flush=True)
            return
        destination.unlink(missing_ok=True)
        if attempt == 2:
            raise RuntimeError(f'Download failed: {url}: {result.stdout[-1000:]}')
        print(f'  retry {attempt + 1}/2', flush=True)
        record_remediation(f'retrying download ({attempt + 1}/2): {url}')
        time.sleep(2)


def extract_archive(archive, destination, strip=0):
    archive = Path(archive)
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    if archive.name.endswith(('.zip', '.tpz')):
        unzip = shutil.which('unzip')
        if unzip:
            subprocess.run([unzip, '-q', str(archive), '-d', str(destination)], check=True)
        else:
            with zipfile.ZipFile(archive) as source:
                source.extractall(destination)
        return
    with tarfile.open(archive) as source:
        members = source.getmembers()
        if strip:
            for member in members:
                member.path = member.path.split('/', strip)[strip] if '/' in member.path else member.path
        source.extractall(destination, members=members)


def install_jdk(home):
    system = platform.system().lower()
    machine = platform.machine().lower()
    if system == 'darwin':
        os_name, arch = 'mac', ('aarch64' if machine == 'arm64' else 'x64')
    elif system == 'linux':
        os_name, arch = 'linux', ('aarch64' if machine in ('aarch64', 'arm64') else 'x64')
    else:
        raise RuntimeError(f'Automatic JDK install is not supported on {system}. Install JDK 17+ and set JAVA_HOME.')
    url = f'https://api.adoptium.net/v3/binary/latest/17/ga/{os_name}/{arch}/jdk/hotspot/normal/eclipse'
    archive = home / 'downloads/jdk.tar.gz'
    download_file(url, archive)
    target = home / 'jdk-17'
    shutil.rmtree(target, ignore_errors=True)
    target.mkdir(parents=True)
    extract_archive(archive, target, strip=1)
    archive.unlink(missing_ok=True)
    for candidate in [target / 'Contents/Home', *target.glob('*/Contents/Home'), *target.glob('jdk-17*')]:
        if (candidate / 'bin/java').is_file() and java_major(candidate) >= 17:
            print(f'Installed JDK 17 at {candidate}', flush=True)
            record_remediation(f'installed JDK 17 at {candidate}')
            return candidate
    raise RuntimeError('JDK install did not produce a working java binary')


def install_android_sdk(home):
    import xml.etree.ElementTree as ElementTree
    sdk = home / 'android-sdk'
    sdk.mkdir(parents=True, exist_ok=True)
    base = 'https://dl.google.com/android/repository/'
    curl = shutil.which('curl')
    if not curl:
        raise RuntimeError('curl is required for downloads. Install curl and retry.')
    result = subprocess.run([curl, '-fsSL', '--max-time', '120', base + 'repository2-3.xml'],
                            stdout=subprocess.PIPE, check=True)
    root = ElementTree.fromstring(result.stdout)
    host_os = 'macosx' if platform.system() == 'Darwin' else 'linux'

    def archive_for(path):
        for package in root.iter():
            if not package.tag.endswith('remotePackage') or package.get('path') != path:
                continue
            for archive in package.iter():
                if not archive.tag.endswith('archive'):
                    continue
                host = next((child.text.strip() for child in archive if child.tag.endswith('host-os')), '')
                if host and host != host_os:
                    continue
                complete = next(child for child in archive if child.tag.endswith('complete'))
                return {child.tag.split('}')[-1]: (child.text or '').strip() for child in complete}
        raise RuntimeError(f'Package not found in Android repository: {path}')

    for path, relative in (('platforms;android-36', 'platforms/android-36'), ('build-tools;36.0.0', 'build-tools/36.0.0')):
        target = sdk / relative
        if (target / ('android.jar' if path.startswith('platforms') else 'aapt2')).is_file():
            continue
        meta = archive_for(path)
        archive = home / 'downloads' / Path(meta['url']).name
        download_file(base + meta['url'], archive)
        if str(archive.stat().st_size) != meta['size']:
            raise RuntimeError(f'Size mismatch for {meta["url"]}')
        if hashlib.sha1(archive.read_bytes()).hexdigest() != meta['checksum']:
            raise RuntimeError(f'Checksum mismatch for {meta["url"]}')
        temp = home / 'downloads' / ('extract-' + Path(meta['url']).stem)
        shutil.rmtree(temp, ignore_errors=True)
        extract_archive(archive, temp)
        archive.unlink(missing_ok=True)
        shutil.rmtree(target, ignore_errors=True)
        target.parent.mkdir(parents=True, exist_ok=True)
        entries = list(temp.iterdir())
        if len(entries) == 1 and entries[0].is_dir():
            shutil.move(str(entries[0]), target)
        else:
            target.mkdir(parents=True, exist_ok=True)
            for item in entries:
                shutil.move(str(item), target / item.name)
        shutil.rmtree(temp, ignore_errors=True)
        print(f'Installed {path}', flush=True)
    (sdk / 'licenses').mkdir(parents=True, exist_ok=True)
    (sdk / 'licenses/android-sdk-license').write_text(
        '\n8933bad161af4178b1185d1a37fbf41ea5269c55\n24333f8a63b6825ea9c5514f83c2829b004d1fee\n',
        encoding='utf-8')
    (sdk / 'licenses/android-sdk-preview-license').write_text(
        '\n84831b9409646a918e30573bab4c9c91346d8abd\n', encoding='utf-8')
    if not (sdk / 'build-tools/36.0.0/aapt2').is_file() or not (sdk / 'platforms/android-36/android.jar').is_file():
        raise RuntimeError('Android SDK install did not produce the required components')
    print(f'Installed Android SDK at {sdk}', flush=True)
    record_remediation(f'installed Android platform 36 and build-tools 36.0.0 at {sdk}')
    return sdk


def install_gradle(home):
    archive = home / 'downloads/gradle-8.14.5-bin.zip'
    download_file('https://services.gradle.org/distributions/gradle-8.14.5-bin.zip', archive)
    target = home / 'gradle-8.14.5'
    shutil.rmtree(target, ignore_errors=True)
    extract_archive(archive, home)
    archive.unlink(missing_ok=True)
    binary = target / 'bin/gradle'
    if not binary.is_file() or gradle_version(binary) != '8.14.5':
        raise RuntimeError('Gradle install did not produce Gradle 8.14.5')
    binary.chmod(0o755)
    print(f'Installed Gradle 8.14.5 at {target}', flush=True)
    record_remediation(f'installed Gradle 8.14.5 at {target}')
    return binary


def install_chrome(home):
    system = platform.system().lower()
    machine = platform.machine().lower()
    if system == 'darwin':
        arch = 'mac-arm64' if machine == 'arm64' else 'mac-x64'
        folder = 'chrome-mac-arm64' if machine == 'arm64' else 'chrome-mac-x64'
        binary_rel = Path(folder) / 'Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing'
    elif system == 'linux':
        arch, folder = 'linux64', 'chrome-linux64'
        binary_rel = Path(folder) / 'chrome'
    else:
        raise RuntimeError(f'Automatic Chrome install is not supported on {system}. Install Chrome and pass --browser.')
    url = f'https://storage.googleapis.com/chrome-for-testing-public/133.0.6943.141/{arch}/{folder}.zip'
    target = home / 'chrome'
    archive = home / 'downloads/chrome.zip'
    download_file(url, archive)
    shutil.rmtree(target, ignore_errors=True)
    extract_archive(archive, target)
    archive.unlink(missing_ok=True)
    binary = target / binary_rel
    if not binary.is_file():
        raise RuntimeError('Chrome for Testing install did not produce the browser binary')
    binary.chmod(0o755)
    print(f'Installed Chrome for Testing at {binary}', flush=True)
    record_remediation(f'installed Chrome for Testing at {binary}')
    return binary


def ensure_toolchain(need_browser=True, need_gradle=True):
    TOOLCHAIN_HOME.mkdir(parents=True, exist_ok=True)
    try:
        java_home = find_java_home()
    except RuntimeError:
        java_home = install_jdk(TOOLCHAIN_HOME)
    try:
        sdk = find_sdk()
    except RuntimeError:
        sdk = install_android_sdk(TOOLCHAIN_HOME)
    gradle = None
    if need_gradle:
        try:
            gradle = find_gradle()
        except RuntimeError:
            gradle = install_gradle(TOOLCHAIN_HOME)
    browser = None
    if need_browser:
        try:
            browser = find_browser(None)
        except RuntimeError:
            browser = install_chrome(TOOLCHAIN_HOME)
    return {'sdk': sdk, 'java_home': java_home, 'gradle': gradle, 'browser': browser}


def ensure_python_deps():
    try:
        import PIL  # noqa: F401
        import websocket  # noqa: F401
        return
    except ImportError:
        pass
    venv_dir = TOOLCHAIN_HOME / 'venv'
    python = venv_dir / ('Scripts/python.exe' if os.name == 'nt' else 'bin/python')
    if not python.is_file():
        import venv
        venv.EnvBuilder(with_pip=True).create(str(venv_dir))
    subprocess.run([str(python), '-m', 'pip', 'install', '--upgrade', 'pip'], check=True, stdout=subprocess.DEVNULL)
    subprocess.run([str(python), '-m', 'pip', 'install', 'Pillow>=10,<13', 'websocket-client>=1.8,<2'], check=True)
    record_remediation(f'installed Python dependencies into {venv_dir}')
    os.execv(str(python), [str(python), str(Path(__file__).resolve())] + sys.argv[1:])


def one_command(project, cheat=False):
    project = Path(project).expanduser().resolve()
    if not project.exists():
        raise RuntimeError(f'Project path not found: {project}')
    name, application_id = derive_identity(project)
    engine = detect_engine(project)
    native_backend = engine in ('crysirror', 'godot')
    toolchain = ensure_toolchain(
        need_browser=not native_backend,
        need_gradle=not native_backend
    )
    args = types.SimpleNamespace(
        source=project, name=name, application_id=application_id, out=Path.cwd(),
        engine=engine, dry_run=False, preflight=not native_backend, browser=toolchain.get('browser'), keep_work=False,
        cheat=cheat, sdk=toolchain['sdk'], java_home=toolchain['java_home'], gradle=toolchain.get('gradle'),
    )
    run_pipeline(args)


# --- PC2Android Studio public contract -------------------------------------
# Additive API for desktop frontends. These helpers only describe the existing
# pipeline; they do not change engine detection or build behaviour.
STUDIO_CONTRACT_VERSION = 1
STUDIO_RUST_TOOLCHAIN = '1.95.0'
STUDIO_RUST_TARGETS = ('aarch64-linux-android', 'x86_64-linux-android')
STUDIO_PYTHON_REQUIREMENTS = ('Pillow>=10,<13', 'websocket-client>=1.8,<2')
STUDIO_RUSTUP_INIT_URL = 'https://static.rust-lang.org/rustup/dist/x86_64-unknown-linux-gnu/rustup-init'
STUDIO_RUSTUP_INIT_SHA256 = 'b1c8cb14e30889e7e2999e6b69e62d9e9b9ffc0f4df8180564d306d9680e6c55'
STUDIO_IGNORED_EXECUTABLES = frozenset({
    'uninstall.exe',
    'unins000.exe',
    'エンジン設定.exe',
})


def studio_event(phase, **fields):
    payload = {'contract': STUDIO_CONTRACT_VERSION, 'phase': phase}
    payload.update(fields)
    print('STUDIO_EVENT ' + json.dumps(payload, ensure_ascii=False), flush=True)


def studio_layout(out):
    out = Path(out).expanduser().resolve()
    return {
        'contract': STUDIO_CONTRACT_VERSION,
        'work_dirs': [str(out / '.android-port-work'), str(out / '.crysirror-work')],
        'cache': str(out / '.android-port-cache'),
    }


def studio_inspect(source):
    path = Path(source).expanduser()
    if not path.exists():
        raise RuntimeError(f'Source not found: {path}')
    if path.is_file():
        from godot_backend import detect_godot_source
        try:
            godot_source = detect_godot_source(path)
        except Exception:
            godot_source = None
        if godot_source is None:
            path = path.parent
    path = path.resolve()
    engine = detect_engine(path)
    identity_path = path.parent if path.is_file() else path
    name, application_id = derive_identity(identity_path)
    problems = []
    if engine in ('windows', 'unknown'):
        problems.append(
            '不支持的游戏类型：仅支持 RPG Maker MV/MZ、NW.js、Electron、'
            'CrySirror 支持的视觉小说和 Godot。Windows 原生引擎请使用 Winlator。'
        )
    elif engine == 'crysirror':
        root = game_root(path)
        files = []
        if root.is_dir():
            for current, directories, names in os.walk(root):
                directories[:] = [name for name in directories if not name.startswith('.')]
                for name in names:
                    entry = Path(current) / name
                    if entry.is_file() and not entry.is_symlink():
                        files.append(entry)
        if any(entry.suffix.lower() == '.xp3' for entry in files):
            if not any(
                entry.suffix.lower() == '.exe' and entry.name.lower() not in STUDIO_IGNORED_EXECUTABLES
                for entry in files
            ):
                problems.append(
                    'KRKR/XP3 源目录缺少游戏可执行文件（.exe）。请使用完整的游戏目录；'
                    '卸载程序、设置程序不算游戏本体。'
                )
    return {
        'contract': STUDIO_CONTRACT_VERSION,
        'source': str(path),
        'engine': engine,
        'name': name,
        'application_id': application_id,
        'requires_toolchain': engine not in ('crysirror', 'godot'),
        'problems': problems,
    }


def studio_result(out):
    out = Path(out).expanduser().resolve()
    apks = sorted(
        entry for entry in out.glob('*.apk')
        if entry.is_file() and not entry.is_symlink()
    )
    reports = []
    if out.is_dir():
        for entry in out.iterdir():
            if entry.is_symlink():
                continue
            if entry.is_dir() and entry.name.endswith(('-preflight', '-Godot-recovery')):
                reports.append(str(entry))
            elif entry.is_file() and entry.name == 'qlie-translations.meta.json':
                reports.append(str(entry))
    layout = studio_layout(out)
    return {
        'contract': STUDIO_CONTRACT_VERSION,
        'out': str(out),
        'apk': str(apks[0]) if len(apks) == 1 else None,
        'apk_count': len(apks),
        'sha256': sha256(apks[0]) if len(apks) == 1 else None,
        'reports': sorted(reports),
        'work_dirs': layout['work_dirs'],
        'cache': layout['cache'],
    }


def _studio_run(command, **kwargs):
    subprocess.run(command, check=True, **kwargs)


def _studio_rustup():
    rustup = shutil.which('rustup')
    if rustup:
        return rustup
    candidate = Path.home() / '.cargo/bin/rustup'
    if candidate.is_file():
        return str(candidate)
    if sys.platform != 'linux' or platform.machine().lower() not in ('x86_64', 'amd64'):
        raise RuntimeError(
            '自动安装 Rust 仅支持 Linux x86_64（WSL2）。请先手动安装 rustup 和 '
            f'{STUDIO_RUST_TOOLCHAIN}，再重试。'
        )
    temporary = Path(tempfile.mkdtemp(prefix='pc2android-rustup-'))
    target = temporary / 'rustup-init'
    try:
        studio_event('env', step='rustup-download')
        download_file(STUDIO_RUSTUP_INIT_URL, target)
        digest = sha256(target)
        if digest.lower() != STUDIO_RUSTUP_INIT_SHA256:
            raise RuntimeError(
                f'rustup-init SHA-256 mismatch: expected {STUDIO_RUSTUP_INIT_SHA256}, got {digest}'
            )
        target.chmod(0o755)
        studio_event('env', step='rustup-install')
        _studio_run([
            str(target), '-y', '--no-modify-path', '--profile', 'minimal',
            '--default-toolchain', 'none',
        ])
    finally:
        shutil.rmtree(temporary, ignore_errors=True)
    candidate = Path.home() / '.cargo/bin/rustup'
    if not candidate.is_file():
        raise RuntimeError('rustup installation finished but the rustup binary was not found.')
    return str(candidate)


def studio_ensure_env(wheel=None):
    if sys.platform != 'linux':
        raise RuntimeError('PC2Android Studio 的环境契约只在 Linux（WSL2 Ubuntu）中执行。')
    rustup = _studio_rustup()
    probe = subprocess.run(
        [rustup, 'run', STUDIO_RUST_TOOLCHAIN, 'rustc', '--version'],
        capture_output=True, text=True
    )
    if probe.returncode != 0:
        studio_event('env', step='toolchain', toolchain=STUDIO_RUST_TOOLCHAIN)
        _studio_run([
            rustup, 'toolchain', 'install', STUDIO_RUST_TOOLCHAIN, '--profile', 'minimal',
        ])
        _studio_run([rustup, 'default', STUDIO_RUST_TOOLCHAIN])
    installed = subprocess.run(
        [rustup, 'target', 'list', '--installed', '--toolchain', STUDIO_RUST_TOOLCHAIN],
        capture_output=True, text=True, check=True
    ).stdout
    for target_name in STUDIO_RUST_TARGETS:
        if target_name not in installed:
            studio_event('env', step='target', target=target_name)
            _studio_run([rustup, 'target', 'add', '--toolchain', STUDIO_RUST_TOOLCHAIN, target_name])
    with tempfile.TemporaryDirectory(prefix='pc2android-rust-probe-') as temporary:
        source = Path(temporary) / 'probe.rs'
        source.write_text('#![no_std]\n#[panic_handler]\nfn panic(_: &core::panic::PanicInfo) -> ! { loop {} }\n', encoding='utf-8')
        for target_name in STUDIO_RUST_TARGETS:
            studio_event('env', step='probe', target=target_name)
            _studio_run([
                rustup, 'run', STUDIO_RUST_TOOLCHAIN, 'rustc', '--target', target_name,
                '--crate-type', 'lib', '--emit', 'metadata', str(source),
                '-o', str(Path(temporary) / f'{target_name}.rmeta'),
            ], stdout=subprocess.DEVNULL)

    venv_dir = TOOLCHAIN_HOME / 'venv'
    python = venv_dir / 'bin/python'
    if not python.is_file():
        studio_event('env', step='venv', path=str(venv_dir))
        import venv
        venv.EnvBuilder(with_pip=True, system_site_packages=True).create(str(venv_dir))
    wheel_path = Path(wheel).expanduser().resolve() if wheel else None
    if wheel_path and not wheel_path.is_file():
        raise RuntimeError(f'Wheel not found: {wheel_path}')
    studio_event('env', step='python-deps')
    if wheel_path:
        _studio_run([
            str(python), '-m', 'pip', '--isolated', 'install', '--no-index',
            '--disable-pip-version-check', '--no-input', str(wheel_path),
        ], stdout=subprocess.DEVNULL)
    check = (
        'import json, PIL, websocket; from importlib.metadata import version;'
        'p=version("Pillow"); w=version("websocket-client");'
        'assert 10 <= int(p.split(".")[0]) < 13;'
        'assert int(w.split(".")[0]) == 1 and int(w.split(".")[1]) >= 8;'
        'print(json.dumps({"pillow": p, "websocket": w}))'
    )
    probe = subprocess.run([str(python), '-c', check], capture_output=True, text=True)
    if probe.returncode != 0:
        studio_event('env', step='python-packages')
        _studio_run([
            str(python), '-m', 'pip', '--isolated', 'install',
            '--disable-pip-version-check', '--no-input', *STUDIO_PYTHON_REQUIREMENTS,
        ], stdout=subprocess.DEVNULL)
        probe = subprocess.run([str(python), '-c', check], capture_output=True, text=True, check=True)
    versions = probe.stdout.strip()
    rustc = subprocess.run(
        [rustup, 'run', STUDIO_RUST_TOOLCHAIN, 'rustc', '--version'],
        capture_output=True, text=True, check=True
    ).stdout.strip()
    return {
        'contract': STUDIO_CONTRACT_VERSION,
        'rustup': rustup,
        'rustc': rustc,
        'toolchain': STUDIO_RUST_TOOLCHAIN,
        'targets': list(STUDIO_RUST_TARGETS),
        'venv': str(venv_dir),
        'python': str(python),
        'packages': json.loads(versions),
    }


def studio_cli(argv):
    if not argv or argv[0] not in ('--studio-inspect', '--studio-result', '--ensure-env'):
        return False
    flag = argv[0]

    def option(name):
        return Path(argv[argv.index(name) + 1]).expanduser() if name in argv else None

    if flag == '--studio-inspect':
        path = option('--studio-inspect')
        if path is None:
            raise SystemExit('--studio-inspect requires a source path')
        print(json.dumps(studio_inspect(path), ensure_ascii=False))
    elif flag == '--studio-result':
        path = option('--studio-result')
        if path is None:
            raise SystemExit('--studio-result requires an output directory')
        print(json.dumps(studio_result(path), ensure_ascii=False))
    else:
        print(json.dumps(studio_ensure_env(option('--wheel')), ensure_ascii=False))
    return True


def main():
    run_pipeline(parse_args())


if __name__ == '__main__':
    try:
        if not any(flag in sys.argv for flag in ('--help', '-h', '--studio-inspect', '--studio-result', '--ensure-env')):
            ensure_python_deps()
        if studio_cli(sys.argv[1:]):
            pass
        elif len(sys.argv) >= 2 and not sys.argv[1].startswith('-'):
            one_command(Path(sys.argv[1]), cheat='--cheat' in sys.argv[2:])
        else:
            main()
    except subprocess.CalledProcessError as error:
        print(f'Command failed: {error}', file=sys.stderr)
        sys.exit(1)
    except Exception as error:
        print(f'Error: {error}', file=sys.stderr)
        sys.exit(1)

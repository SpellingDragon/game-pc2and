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
import fnmatch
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
import unicodedata
import urllib.parse
import urllib.request
import zipfile
from xml.sax.saxutils import escape
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))
from localization import LocalizationCatalog
import crysirror_pad
import engine_tiers
import font_fallback
import glossary as glossary_lib
import hymt3_settings
import localization_adapters
import resource_preprocess
import localization_table
import open_census
import pipeline_state
import rgss3_localization
import rpgm_localization
import studio_options
import think_leak
import webview_preflight
import workbook_template

WEB_DIRS = ['audio', 'data', 'effects', 'fonts', 'icon', 'img', 'locales', 'models', 'css', 'credits.html']
BACKUP_PATTERNS = ('*.bak*', '*.before-*', '.mz-timeline-backups', '_backup_*')
CRYSIRROR_IGNORE = ('.git', '.DS_Store', '__MACOSX', '*.zip', '*.xlsx', 'UnInstall.exe', 'エンジン設定.exe')
CRYSIRROR_REPOSITORY = 'https://github.com/SpellingDragon/CrySirror.git'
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
CRYSIRROR_QLIE_PRESENTATION_MARKER = '/// Immutable hit coverage admitted by every object of this process.'
CRYSIRROR_QLIE_SAVE_RESTORE_MARKER = '// Optional semantic groups (keys absent in saves written before the'
CRYSIRROR_QLIE_PACING_MARKER = '/// Frame-thread handover for one save: the plain saved fields plus the owned'
CRYSIRROR_QLIE_DETERMINISM_MARKER = '/// One cursor per consumer ring: 0 = frame-driven jitter, 1 = time-driven'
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


def crysirror_signature(root, families='crysirror'):
    """The engine signature table, evaluated against one directory.

    ``game_root`` descends with ``families='all'`` so a wrapped download tree is
    resolved by the evidence that makes an engine recognisable at all; the
    detector asks for ``'crysirror'`` alone. An installer or uninstaller exe is
    not evidence: those sit in wrapper folders beside the real game.
    """
    root = Path(root)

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
        ('WillPlus/AdvHD', (has_any('*.ws2') and has_any('*.arc'))
            or (has('AdvHD.exe') and has_any('*.arc'))),
        ('CMVS', has('cmvs.cfg') or has('cvns.cfg') or has('cmvs.exe') or has('cvns.exe')),
        # S8 engine-onboarding probes (2026-12-05): layout criteria only; the
        # probes confirmed these files without relying on an executable name.
        ('Bishop/BSX', has('bsxx.ini') and has_any('data/*.bsa')),
        ('Aoi/AGS', has('AGS.dll') and has_any('*.vfs')),
        ('SRPG Studio', has('data.dts') and has('runtime.rts')),
        ('Artemis', has('root.pfs')),
        ('Prison', has('system/system.dat') and has_any('pic/*.tad')),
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
    for engine, matched in signatures:
        if matched:
            return engine
    if families != 'all':
        return None
    # Roots of the non-CrySirror families, the same files ``detect_engine``
    # tests after the CrySirror table.
    for engine, matched in (
        ('RPG Maker MZ', has('js/rmmz_core.js')),
        ('RPG Maker MV', has('js/rpg_core.js')),
        ('Electron', has('app.asar') or has('resources/app.asar')
            or has('Data/resources/app.asar') or has('Data/resources/base.asar')
            or has('resources/app/package.json') or has('Data/resources/app/package.json')),
        ('NW.js', has('package.json') and has('index.html')),
    ):
        if matched:
            return engine
    return None


# Folders that only hold an installer's payload; the game sits beside them.
DESCENT_SKIP = {'MonoBleedingEdge', 'Install', 'GameData', 'data_Win', 'www', 'savedata', 'DLL', 'spt', 'init2'}


def game_root(source):
    """Resolve a user-supplied folder to the directory an engine recognises.

    A download tree is often several wrappers deep (``编号/解压/游戏/``), so the
    two fixed RPG Maker layouts are checked first, then the tree is descended
    for the first directory carrying an engine signature. A tree with no
    signature, or more than one candidate, is not guessed at: the input is
    returned, or every candidate is named in the error.
    """
    source = source.resolve()
    if (source / 'data_Win').is_dir():
        return source / 'data_Win'
    if (source / 'www').is_dir():
        return source / 'www'
    if crysirror_signature(source, 'all'):
        return source
    found = []
    pending = [source]
    while pending:
        directory = pending.pop()
        try:
            entries = sorted(directory.iterdir(), key=lambda item: item.name)
        except OSError:
            continue
        for entry in entries:
            if not entry.is_dir() or entry.name.startswith('.') or entry.name in DESCENT_SKIP:
                continue
            if (entry / 'data_Win').is_dir():
                found.append(entry / 'data_Win')
            elif (entry / 'www').is_dir():
                found.append(entry / 'www')
            elif crysirror_signature(entry, 'all'):
                found.append(entry)
            else:
                pending.append(entry)
    if not found:
        return source
    unique = sorted(set(found))
    if len(unique) > 1:
        listed = ', '.join(str(path) for path in unique)
        raise RuntimeError(f'multiple game roots under {source}: {listed}; pass the game folder itself')
    return unique[0]


def detect_crysirror_engine(source):
    return 'crysirror' if crysirror_signature(game_root(source)) else None


OPEN_CENSUS_ROW = 'open-census'
CRYSIRROR_CENSUS_ENGINES = (
    'aoi', 'pasture', 'srpgstudio', 'artemis', 'bishop', 'willplus', 'qlie', 'krkr',
    'reallive', 'malie', 'siglus',
)
UNADJUDICATED_CLAIM = re.compile(r'unadjudicated\s*=\s*([^\s;,]*)', re.IGNORECASE)
TIER_EXEMPT_CLAIM = re.compile(r'tier[\s_-]?exempt', re.IGNORECASE)


def _open_census_step_blockers(sid, note):
    """Single-layer M2 rule over one delivery step row.

    Any tier_exempt/豁免 claim or a nonzero/unparseable unadjudicated count
    blocks delivery even when the status column says passed; an open-census
    row that claims a pass without stating unadjudicated=0 blocks as well.
    """
    blockers = []
    if TIER_EXEMPT_CLAIM.search(note) or '豁免' in note:
        blockers.append(f'{sid}:tier_exempt:{note[:80]}')
    claims = UNADJUDICATED_CLAIM.findall(note)
    for raw in claims:
        try:
            count = int(raw)
        except ValueError:
            blockers.append(f'{sid}:unadjudicated={raw}:{note[:80]}')
            break
        if count != 0:
            blockers.append(f'{sid}:unadjudicated={raw}:{note[:80]}')
            break
    if (not claims
            and sid.strip().lower().replace('_', '-').startswith(OPEN_CENSUS_ROW)):
        blockers.append(f'{sid}:missing-unadjudicated:{note[:80]}')
    return blockers


def evaluate_delivery_steps_zero_open(tsv_text):
    """Gate rule (M2 single-layer): verified absent is allowed; gaps block delivery.

    Engine-gap rows (status not in passed/absent/state) block, and the
    open-census result on any row must show unadjudicated=0 with no
    tier_exempt/豁免 claim even when the row's status column says passed.
    """
    blockers = []
    lines = [line for line in tsv_text.splitlines() if line.strip()]
    for line in lines[1:]:
        cols = line.split('\t')
        if len(cols) < 5:
            continue
        sid, status = cols[0], cols[4].strip()
        note = '\t'.join(cols[5:]) if len(cols) > 5 else ''
        if status not in ('passed', 'absent', 'state'):
            blockers.append(f'{sid}:{status}:{note[:80]}')
        blockers.extend(_open_census_step_blockers(sid, note))
    return blockers


def evaluate_audio_plane_evidence(audio_records):
    """Fifth plane gate: requires non-silent playback evidence and zero audio Open errors."""
    errors = []
    if not audio_records:
        return ['audio-plane:missing-playback-evidence']
    played = [rec for rec in audio_records if rec.get('non_silent') and not rec.get('open_error')]
    if not played:
        errors.append('audio-plane:all-silent-or-open-error')
    for rec in audio_records:
        if rec.get('open_error'):
            errors.append(f"audio-plane:open-error:{rec.get('open_error')}")
    return errors


def _load_render_evidence_module():
    """Load sibling render_evidence.py whether or not scripts/ is on sys.path."""
    try:
        import render_evidence  # noqa: F401
        return render_evidence
    except ImportError:
        import importlib.util
        path = Path(__file__).resolve().parent / 'render_evidence.py'
        spec = importlib.util.spec_from_file_location('pc2android_render_evidence', path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module


def evaluate_render_evidence_bound(manifest_path, engine, evidence_dir=None):
    """素材级渲染证据门禁：runtime-evidence 行 artifact_sha 必须与
    delivery-frames-<engine>.tsv 及 delivery-resources-<engine>.tsv 绑定；
    帧经素材/可见性判定通过，资源清单分类完整、数量集合精确一致、替换已登记
    且无异常。"""
    return _load_render_evidence_module().evaluate_frame_evidence_bound(
        manifest_path, engine, evidence_dir)


def evaluate_resource_evidence_bound(manifest_path, engine, evidence_dir=None,
                                     game_dir=None, expected_resources=None):
    """资源清单证据门禁：runtime-evidence 行 artifact_sha 必须与
    delivery-resources-<engine>.tsv 绑定；image/audio/video/font 类别行全
    passed，资源集合不能多不能少，format/asset 替换必须登记且无异常。"""
    return _load_render_evidence_module().evaluate_resource_evidence_bound(
        manifest_path, engine, evidence_dir, game_dir=game_dir,
        expected_resources=expected_resources)


TEXT_ENGINE_SIGNATURES = {
    'Aoi/AGS': 'aoi',
    'Prison': 'pasture',
    'SRPG Studio': 'srpgstudio',
    'Artemis': 'artemis',
    'Bishop/BSX': 'bishop',
    'RealLive': 'reallive',
    'Malie': 'malie',
    'Siglus': 'siglus',
}


def willplus_layout(root):
    """AdvHD scripts sit inside Pulltop ARC files, so a root-level ``*.ws2`` is
    usually absent; the executable plus ARC catalogue is the same signature the
    CrySirror detector probes."""
    root = Path(root)
    return (root / 'AdvHD.exe').is_file() and any(root.glob('*.arc'))


def krkr_layout(root):
    root = Path(root)
    return any(path.is_file() for path in root.glob('*.xp3'))


RGSS_ENGINE_SPECS = {
    'rgss1': {
        'version': 1,
        'archive': 'Game.rgssad',
        'scripts': 'Data/Scripts.rxdata',
        'public_data': None,
        'library': re.compile(r'Library\s*=\s*[^;\r\n]*RGSS10\d+[A-Za-z]?\.dll', re.I),
    },
    'rgss2': {
        'version': 2,
        'archive': 'Game.rgss2a',
        'scripts': 'Data/Scripts.rvdata',
        'public_data': 'PublicData.rvdata',
        'library': re.compile(r'Library\s*=\s*[^;\r\n]*RGSS20\d+[A-Za-z]?\.dll', re.I),
    },
    'rgss3': {
        'version': 3,
        'archive': 'Game.rgss3a',
        'scripts': 'Data/Scripts.rvdata2',
        'public_data': 'PublicData.rvdata2',
        'library': re.compile(r'Library\s*=\s*[^;\r\n]*RGSS30[01]\.dll', re.I),
    },
}
RGSS_ENGINE_ORDER = tuple(RGSS_ENGINE_SPECS)
RGSS3_LIBRARY_RE = RGSS_ENGINE_SPECS['rgss3']['library']


def rgss3_ini_text(root):
    """Game.ini 解码（UTF-8/BOM 优先、回退 cp932——F6 容错），返回 (text, encoding)。"""
    ini = root / 'Game.ini'
    if not ini.is_file():
        return '', ''
    raw = ini.read_bytes()
    for encoding in ('utf-8-sig', 'cp932'):
        try:
            return raw.decode(encoding), encoding
        except UnicodeDecodeError:
            continue
    return raw.decode('cp936', errors='replace'), 'unknown'


def rgss_ini_library(root, engine):
    text, _ = rgss3_ini_text(root)
    return bool(text) and RGSS_ENGINE_SPECS[engine]['library'].search(text) is not None


def rgss_detected(root, engine):
    """One RGSS generation: matching archive or loose Data/Scripts with assets."""
    spec = RGSS_ENGINE_SPECS[engine]
    if (root / spec['archive']).is_file():
        return True
    scripts = root / spec['scripts']
    if not scripts.is_file():
        return False
    if rgss_ini_library(root, engine) or (root / 'Graphics').is_dir():
        return True
    return any(entry.is_file() and entry.name != scripts.name
               for entry in scripts.parent.iterdir())


def rgss_has_content(root, engine):
    spec = RGSS_ENGINE_SPECS[engine]
    return (root / spec['archive']).is_file() or (root / spec['scripts']).is_file()


def rgss3_detected(root):
    """Backward-compatible RGSS3 predicate."""
    return rgss_detected(root, 'rgss3')


def rgss_candidate_roots(source):
    path = Path(source).expanduser()
    if not path.is_dir():
        path = path.parent
    candidates = [path]
    if path.is_dir():
        candidates.extend(sorted(p for p in path.iterdir() if p.is_dir()))
    return candidates


def rgss_engine_at(root):
    for engine in RGSS_ENGINE_ORDER:
        if rgss_ini_library(root, engine) and rgss_detected(root, engine):
            return engine
    for engine in RGSS_ENGINE_ORDER:
        if rgss_detected(root, engine):
            return engine
    return None


def rgss_engine_root(source):
    """Return (engine, root) for the first detected RGSS project, or (None, None)."""
    for candidate in rgss_candidate_roots(source):
        engine = rgss_engine_at(candidate)
        if engine is not None:
            return engine, candidate
    return None, None


def rgss_root(source, engine=None):
    """RGSS game root (source or a direct child) for one or any generation."""
    engines = (engine,) if engine else RGSS_ENGINE_ORDER
    for candidate in rgss_candidate_roots(source):
        for name in engines:
            if rgss_detected(candidate, name):
                return candidate
    return None


def rgss_root_for(source, engine):
    """Explicit-generation root: archive or Data/Scripts file must be present."""
    for candidate in rgss_candidate_roots(source):
        if rgss_has_content(candidate, engine):
            return candidate
    return None


def rgss3_root(source):
    """RGSS3 project root (source itself or a direct child)."""
    return rgss_root(source, 'rgss3')


def rgss_layout(root, engine='rgss3'):
    """inspect payload (top-level rgss3 field, D1 key set) for one generation."""
    spec = RGSS_ENGINE_SPECS[engine]
    _, encoding = rgss3_ini_text(root)
    public_data = spec['public_data']
    return {
        'archive': (root / spec['archive']).is_file(),
        'audioDir': (root / 'Audio').is_dir(),
        'fontsDir': (root / 'Fonts').is_dir(),
        'hasPublicData': bool(public_data) and (root / public_data).is_file(),
        'iniEncoding': encoding,
    }


def rgss3_layout(root):
    """inspect 载荷（顶层 rgss3 字段，D1 键集）。"""
    return rgss_layout(root, 'rgss3')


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
    rgss_engine, _ = rgss_engine_root(source)
    if rgss_engine is not None:
        return rgss_engine
    if any((
        (root / 'app.asar').is_file(),
        (root / 'resources/app.asar').is_file(),
        (root / 'Data/resources/app.asar').is_file(),
        (root / 'Data/resources/base.asar').is_file(),
        (source / 'Data/resources/base.asar').is_file(),
        (source / 'resources/app.asar').is_file(),
        (root / 'resources/app/package.json').is_file(),
        (root / 'Data/resources/app/package.json').is_file(),
    )):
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
        f'CrySirror source not found. Clone {CRYSIRROR_REPOSITORY} '
        'into ~/.pc2android/crysirror, set CRYSIRROR_SOURCE, or pass --crysirror-source.'
    )


def rust_version(env=None):
    try:
        output = subprocess.check_output(['rustc', '--version'], text=True, stderr=subprocess.STDOUT, timeout=30, env=env)
    except (OSError, subprocess.SubprocessError):
        return (0, 0)
    match = re.search(r'rustc (\d+)\.(\d+)', output)
    return (int(match.group(1)), int(match.group(2))) if match else (0, 0)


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


def refresh_crysirror_source(source):
    """Reset the auto-managed toolchain copy to its remote head.

    Only ``TOOLCHAIN_HOME/crysirror`` is refreshed; an explicit
    ``CRYSIRROR_SOURCE`` checkout belongs to the caller. A cache cloned from
    the upstream repository is re-pointed at the fork first, so builds never
    fall back to upstream. A failed refresh keeps the existing checkout.
    """
    source = Path(source).resolve()
    if source != (TOOLCHAIN_HOME / 'crysirror').resolve() or not (source / '.git').exists():
        return False
    git = shutil.which('git')
    if not git:
        return False

    def output(*arguments):
        return subprocess.check_output(
            [git, '-C', str(source), *arguments],
            text=True, stderr=subprocess.STDOUT, timeout=60).strip()

    try:
        origin = output('remote', 'get-url', 'origin')
        if origin != CRYSIRROR_REPOSITORY:
            # The managed copy must track the fork: a cache cloned from the
            # upstream repo or from a local dev tree would otherwise refresh
            # to work the fork has not integrated (or to nothing at all).
            run([git, '-C', str(source), 'remote', 'set-url', 'origin', CRYSIRROR_REPOSITORY])
            origin = CRYSIRROR_REPOSITORY
        before = output('rev-parse', '--short=9', 'HEAD')
        run([git, '-C', str(source), 'fetch', '--depth', '1', 'origin'])
        after = output('rev-parse', '--short=9', 'FETCH_HEAD')
        run([git, '-C', str(source), 'reset', '--hard', 'FETCH_HEAD'])
        state = 'up to date' if before == after else f'updated {before} -> {after}'
        print(f'[crysirror] source {after} from {origin} ({state})', flush=True)
        return True
    except (OSError, subprocess.SubprocessError) as error:
        record_remediation(
            f'crysirror source refresh failed ({error}); using the existing checkout')
        return False


CRYSIRROR_FORK_BASELINE = {
    'crates/crysirror-qlie/src/adapter/render.rs': (
        'QLIE l2 permits an empty thumb',
        '/// Immutable hit coverage admitted by every object of this process.',
        'static HIT_COVERAGE_BYTES: AtomicU64 = AtomicU64::new(0);',
        'fn collision_placeholder(&mut self, quad:',
        'let fingerprint = sample_frame_inputs(vm, host_now, &channels);',
        '// A restored object resumes its saved decoder clock: the',
    ),
    'crates/crysirror-qlie/src/adapter/objects/bar.rs': (
        'for (i, value) in pose.position_query().into_iter().enumerate() {',
    ),
    'crates/crysirror-qlie/src/adapter/objects.rs': (
        'for (i, value) in pose.position_query().into_iter().enumerate() {',
        'let poll_thread = self.input_thread();',
        'super::render::release_hit_coverage(plane.coverage.len());',
        '// Some QLIE scripts replace a window sound before the',
    ),
    'crates/crysirror-qlie/src/adapter.rs': (
        'fn pending_system_button(&self) -> bool {',
        'part_spec: Option<serde_json::Value>,',
        'media_resume: BTreeMap<usize, (u64, u64)>,',
        'frame_inputs: Option<u64>,',
        'pub(super) fn restore_clock(saved_ms: u64, host_ms: u64) -> u64 {',
        "/// Last camera parent issued for this object's anchor proxy; a repeat",
    ),
    'crates/crysirror-qlie/src/adapter/save_state.rs': (
        '// Optional semantic groups (keys absent in saves written before the',
        'pub(super) struct SavedRandom {',
        'pub(super) struct CaptureInputs {',
        'let game_now = inputs.game_now;',
    ),
    'crates/crysirror-qlie/src/adapter/save_metadata.rs': (
        'Parse(Task<SaveParse>),',
        'SavePhase::Parse(self.spawn_save_parse(bytes)?);',
    ),
    'crates/crysirror-qlie/src/adapter/system_data.rs': (
        'fn digest(bytes: &[u8]) -> u64 {',
        'self.system_data.written = Some(hash);',
    ),
    'crates/crysirror-qlie/src/adapter/thread.rs': (
        'if let Some(object) = self.objects.remove(&id) {',
    ),
    'crates/crysirror-qlie/src/adapter/animation.rs': (
        'pub external_scale: [f32; 32],',
    ),
    'crates/crysirror-qlie/src/adapter/animation_clock.rs': (
        '/// One cursor per consumer ring: 0 = frame-driven jitter, 1 = time-driven',
    ),
    'crates/crysirror-qlie/src/machine/checkpoint.rs': (
        'pub(crate) fn game_checkpoint(&self, advance: bool) -> Result<Vec<u8>> {',
        'pub(crate) fn restore_game_checkpoint(&mut self, bytes: &[u8]) -> Result<()> {',
    ),
    'crates/crysirror-scene/src/layer.rs': (
        'pub const MAX_SNAPSHOT_NESTING: usize = 8;',
    ),
    'crates/crysirror-audio/src/pcm_output.rs': (
        'Mobile session ticks are bursty',
    ),
    'crates/crysirror-desktop/src/app/embedded.rs': (
        'audio_remainder_us = elapsed_us % 1000;',
    ),
}


def verify_crysirror_fork_baseline(source):
    """Read-only baseline check for the merged SpellingDragon/CrySirror fork.

    The QLIE presentation, save pipeline, pacing, determinism, snapshot and
    audio hardening patches live in the fork HEAD now. This check reads the
    listed adapter files and rejects a stale or upstream tree by naming the
    first missing marker per file; it writes nothing into the source tree.
    """
    root = Path(source)
    verified = []
    anchor_total = 0
    drifted = []
    for relative, markers in CRYSIRROR_FORK_BASELINE.items():
        path = root / relative
        if not path.is_file():
            drifted.append(f'{relative}: missing file')
            continue
        try:
            text = path.read_text(encoding='utf-8')
        except OSError as error:
            drifted.append(f'{relative}: unreadable ({error})')
            continue
        missing = [marker for marker in markers if marker not in text]
        if missing:
            drifted.append(f'{relative}: missing baseline marker {missing[0]!r}')
            continue
        verified.append(relative)
        anchor_total += len(markers)
    if drifted:
        detail = '; '.join(drifted[:6])
        raise RuntimeError(
            'CrySirror source predates the merged fork baseline '
            f'({len(drifted)} file(s) rejected): {detail}. '
            'Refresh SpellingDragon/CrySirror (ensure_crysirror_source) or pass a fork HEAD checkout.'
        )
    return {
        'source': str(root),
        'files': sorted(verified),
        'anchor_count': anchor_total,
    }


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
        run([git, 'clone', '--depth', '1', CRYSIRROR_REPOSITORY, str(target)])
        source = find_crysirror_source()
    else:
        refresh_crysirror_source(source)
    remove_legacy_translation_patch(source)
    verify_crysirror_fork_baseline(source)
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


NWJS_SKIP_DIRS = frozenset({
    '.git', '.hg', '.svn', '__pycache__', 'swiftshader', 'Dictionaries',
    '.mz-timeline-backups',
})
NWJS_DESKTOP_SUFFIXES = frozenset({'.exe', '.dll', '.dylib', '.so'})
NWJS_RUNTIME_PAK_NAMES = frozenset({
    'resources.pak', 'chrome_100_percent.pak', 'chrome_200_percent.pak',
    'nw_100_percent.pak', 'nw_200_percent.pak',
})
NWJS_DESKTOP_FILES = frozenset({
    '.ds_store', 'chrome_debug.log', 'debug.log', 'vk_swiftshader_icd.json',
})
ELECTRON_TOP_STATIC_FILES = frozenset({'THIRD_PARTY_NOTICES.txt', 'compat.js'})


def _is_backup_name(name):
    return any(fnmatch.fnmatch(name, pattern) for pattern in BACKUP_PATTERNS)


def stage_nwjs(source, destination):
    source = Path(source)
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    for current, directories, files in os.walk(source):
        directories[:] = sorted(
            name for name in directories
            if not name.startswith('.')
            and name not in NWJS_SKIP_DIRS
            and not _is_backup_name(name)
        )
        base = Path(current)
        for name in sorted(files):
            item = base / name
            if item.is_symlink() or not item.is_file():
                continue
            lower = name.lower()
            rel = item.relative_to(source)
            is_locale_pak = (
                len(rel.parts) == 2
                and rel.parts[0].lower() == 'locales'
                and item.suffix.lower() == '.pak'
            )
            if (lower in NWJS_DESKTOP_FILES
                    or lower in webview_preflight.FRAMEWORK_BINARY_NAMES
                    or lower in NWJS_RUNTIME_PAK_NAMES
                    or is_locale_pak
                    or item.suffix.lower() in NWJS_DESKTOP_SUFFIXES
                    or webview_preflight.NATIVE_LIBRARY_SO_RE.search(lower)
                    or _is_backup_name(name)):
                continue
            target = destination / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(item, target)


def _iter_asar_header_nodes(tree, prefix=''):
    files = tree.get('files') if isinstance(tree, dict) else None
    if not isinstance(files, dict):
        return
    for name in sorted(files):
        node = files[name]
        if not isinstance(node, dict):
            continue
        rel = f'{prefix}/{name}' if prefix else name
        if isinstance(node.get('files'), dict):
            yield from _iter_asar_header_nodes(node, rel)
        elif 'link' in node:
            continue
        else:
            yield rel, node


def _parse_asar_int(raw, field_name, archive, member):
    if raw is None:
        return 0
    if isinstance(raw, (bool, float)):
        raise webview_preflight.WebViewPreflightError(
            f'corrupt ASAR {field_name} in {archive}:{member}: {raw!r}')
    try:
        value = int(raw)
    except (TypeError, ValueError) as exc:
        raise webview_preflight.WebViewPreflightError(
            f'corrupt ASAR {field_name} in {archive}:{member}: {raw!r}') from exc
    if value < 0:
        raise webview_preflight.WebViewPreflightError(
            f'negative ASAR {field_name} in {archive}:{member}: {value}')
    return value


def extract_asar(archive, destination):
    archive = Path(archive)
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    root = destination.resolve()
    header = webview_preflight.read_asar_header(archive)
    entries = sorted(_iter_asar_header_nodes(header), key=lambda item: item[0])
    unpacked_root = Path(str(archive) + '.unpacked').resolve()
    with archive.open('rb') as handle:
        prefix = handle.read(8)
        if len(prefix) != 8:
            raise webview_preflight.WebViewPreflightError(
                f'truncated ASAR header prefix: {archive}')
        _size_payload, header_size = struct.unpack('<II', prefix)
        data_start = 8 + header_size
        for member, meta in entries:
            rel = Path(member)
            if rel.is_absolute() or '..' in rel.parts:
                raise RuntimeError(f'Unsafe ASAR entry path: {member}')
            target = (root / rel).resolve()
            if target == root or root not in target.parents:
                raise RuntimeError(f'Unsafe ASAR entry path: {member}')
            target.parent.mkdir(parents=True, exist_ok=True)
            size = _parse_asar_int(meta.get('size', 0), 'size', archive, member)
            if meta.get('unpacked'):
                unpacked = (unpacked_root / rel).resolve()
                if unpacked == unpacked_root or unpacked_root not in unpacked.parents:
                    raise RuntimeError(f'Unsafe ASAR entry path: {member}')
                if not unpacked.is_file():
                    raise webview_preflight.WebViewPreflightError(
                        f'unpacked ASAR entry missing: {unpacked}')
                with unpacked.open('rb') as src, target.open('wb') as dst:
                    if meta.get('size') is None:
                        shutil.copyfileobj(src, dst, length=1 << 20)
                    else:
                        remaining = size
                        while remaining > 0:
                            chunk = src.read(min(remaining, 1 << 20))
                            if not chunk:
                                break
                            dst.write(chunk)
                            remaining -= len(chunk)
                continue
            offset = _parse_asar_int(meta.get('offset', 0), 'offset', archive, member)
            handle.seek(data_start + offset)
            remaining = size
            with target.open('wb') as dst:
                while remaining > 0:
                    chunk = handle.read(min(remaining, 1 << 20))
                    if not chunk:
                        raise webview_preflight.WebViewPreflightError(
                            f'truncated ASAR data: {archive}:{member}')
                    dst.write(chunk)
                    remaining -= len(chunk)


def _electron_stage_sources(source):
    asars = {}
    preferred = (
        ('base.asar', (source / 'Data/resources/base.asar', source / 'resources/base.asar', source / 'base.asar')),
        ('app.asar', (source / 'Data/resources/app.asar', source / 'resources/app.asar', source / 'app.asar')),
    )
    seen = set()
    for target_name, candidates in preferred:
        for candidate in candidates:
            if candidate.is_file():
                asars[target_name] = candidate
                seen.add(candidate.resolve())
                break
    for extra in sorted(source.rglob('*.asar')):
        if not extra.is_file():
            continue
        resolved = extra.resolve()
        if resolved in seen:
            continue
        if extra.name in asars:
            continue
        asars[extra.name] = extra
        seen.add(resolved)
    app_dirs = []
    for candidate in (source / 'resources/app', source / 'Data/resources/app'):
        if candidate.is_dir():
            app_dirs.append(candidate)
    return asars, app_dirs


def stage_electron(source, destination):
    source = game_root(Path(source))
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    asars, app_dirs = _electron_stage_sources(source)
    staged_any = False
    for target_name, archive in sorted(asars.items()):
        extract_asar(archive, destination / target_name)
        staged_any = True
    if not staged_any:
        for app_dir in app_dirs:
            shutil.copytree(app_dir, destination / 'app', dirs_exist_ok=True, copy_function=shutil.copy2)
            staged_any = True
            break
    if not staged_any:
        raise RuntimeError('No Electron ASAR archive or app directory found')
    entry_rel = entry_path(destination, 'electron')
    entry_file = destination / entry_rel
    if entry_file.is_file():
        html = entry_file.read_text(encoding='utf-8', errors='ignore')
        if '__BSE_APP_DIR__' in html:
            marker = ELECTRON_HEAD_MARKUP
            if marker not in html:
                html, count = re.subn(r'(<head(?:\s[^>]*)?>)', r'\1' + marker, html, count=1)
                if count != 1:
                    raise RuntimeError('Unable to insert static Electron base URL')
                entry_file.write_text(html, encoding='utf-8')
    for entry in sorted(source.iterdir(), key=lambda item: item.name):
        if entry.is_symlink() or not entry.is_file():
            continue
        if entry.name not in ELECTRON_TOP_STATIC_FILES:
            continue
        target = destination / entry.name
        if not target.exists():
            shutil.copy2(entry, target)
    remove_backup_files(destination)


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
    assets = Path(assets)
    if engine == 'electron':
        try:
            discovered = webview_preflight.discover_electron_entry(assets)
            candidate = discovered['entry_path']
            if (assets / candidate).is_file():
                return candidate
        except webview_preflight.WebViewPreflightError:
            pass
        unpacked_dirs = [assets / 'base.asar'] + sorted(
            item for item in assets.iterdir()
            if item.is_dir() and item.name.endswith('.asar') and item.name not in ('app.asar', 'base.asar')
        )
        for subdir in unpacked_dirs:
            if not subdir.is_dir():
                continue
            try:
                discovered = webview_preflight.discover_electron_entry(subdir)
            except webview_preflight.WebViewPreflightError:
                continue
            candidate = f"{subdir.name}/{discovered['entry_path']}"
            if (assets / candidate).is_file():
                return candidate
        raise RuntimeError(f'No Electron HTML entry found under {assets}')
    if (assets / 'index.html').is_file():
        return 'index.html'
    pkg = assets / 'package.json'
    if pkg.is_file():
        try:
            main = json.loads(pkg.read_text(encoding='utf-8')).get('main')
        except (OSError, ValueError, AttributeError):
            main = None
        if isinstance(main, str):
            rel = main.strip().replace('\\', '/')
            while rel.startswith('./'):
                rel = rel[2:]
            rel = rel.lstrip('/')
            if rel.lower().endswith(('.html', '.htm')) and (assets / rel).is_file():
                return rel
    try:
        discovered = webview_preflight.discover_electron_entry(assets)
        candidate = discovered['entry_path']
        if (assets / candidate).is_file():
            return candidate
    except webview_preflight.WebViewPreflightError:
        pass
    raise RuntimeError('No index.html or Electron HTML entry found')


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


def analyze_crysirror_input_profile(source, signature=None, mode='auto'):
    root = game_root(Path(source))
    detected = signature or crysirror_signature(root)
    return crysirror_pad.analyze_input_profile(root, signature=detected, mode=mode)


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


NO_COMPRESS_ASSET_EXTENSIONS = (
    'json', 'ogg', 'ogg_', 'mp3', 'm4a', 'm4a_', 'png', 'png_', 'jpg', 'jpg_',
    'webp', 'webm', 'wasm', 'woff', 'woff2', 'ttf', 'otf', 'asar', 'pak',
)


def write_project(workdir, args, engine):
    app = workdir / 'app'
    (app / 'src/main/java/app/rpgmport').mkdir(parents=True, exist_ok=True)
    (app / 'src/main/assets').mkdir(parents=True, exist_ok=True)
    (app / 'src/main/res/drawable').mkdir(parents=True, exist_ok=True)
    entry = entry_path(app / 'src/main/assets', engine)
    fix_message_skip_conflicts(app / 'src/main/assets')
    profile = getattr(args, 'input_profile', None) or analyze_input_profile(app / 'src/main/assets', engine)
    input_mode = getattr(args, 'input_mode', 'auto')
    if input_mode in ('touch', 'none') and profile['class'] != 'touch':
        profile = {**profile, 'class': 'touch', 'evidence': [*profile.get('evidence', []), f'override={input_mode}']}
    elif input_mode in ('rich', 'full') and profile['class'] != 'rich':
        profile = {**profile, 'class': 'rich', 'evidence': [*profile.get('evidence', []), f'override={input_mode}']}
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
        noCompress {", ".join(repr(item) for item in NO_COMPRESS_ASSET_EXTENSIONS)}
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
    save_state = Path(source) / 'crates/crysirror-qlie/src/adapter/save_state.rs'
    animation_clock = Path(source) / 'crates/crysirror-qlie/src/adapter/animation_clock.rs'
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
    if render.is_file() and CRYSIRROR_QLIE_PRESENTATION_MARKER in render.read_text(encoding='utf-8'):
        modifications.append('crates/crysirror-qlie/src/adapter/{render.rs, objects.rs, objects/bar.rs, pointer_pick.rs, adapter.rs} — QLIE presentation hardening: bar fill geometry from one source, canvas-space pose and hit bounds, process-wide hit coverage budget, fail-closed collision publication')
    if save_state.is_file() and CRYSIRROR_QLIE_SAVE_RESTORE_MARKER in save_state.read_text(encoding='utf-8'):
        modifications.append('crates/crysirror-qlie/src/adapter/{save_state.rs, save_metadata.rs, capture.rs, visual.rs, animated_transition.rs, render.rs, adapter.rs} — QLIE save/restore hardening: transactional load with rollback and log, restore matrix with named unknown kinds, cover order, creation order, motion/media/hit-mask rebuild, camera anchor rebind')
    if save_state.is_file() and CRYSIRROR_QLIE_PACING_MARKER in save_state.read_text(encoding='utf-8'):
        modifications.append('crates/crysirror-qlie/src/adapter/{save_state.rs, render.rs, save_metadata.rs, sdat.rs, system_data.rs, adapter.rs}, machine.rs and machine/checkpoint.rs — QLIE save/load pacing: envelope and checkpoint encoding on pool workers, dirty-frame gate, teardown parent prefetch, System halt input reset')
    if animation_clock.is_file() and CRYSIRROR_QLIE_DETERMINISM_MARKER in animation_clock.read_text(encoding='utf-8'):
        modifications.append('crates/crysirror-qlie/src/adapter/{animation_clock.rs, adapter.rs, save_state.rs} — QLIE determinism: one RNG cursor per consumer ring with round-tripping save state, restored visual clock')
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
    tunnel = Path(source) / 'crates/crysirror-willplus/src/tunnel.rs'
    if tunnel.is_file():
        modifications.append('crates/crysirror-willplus/src/{tunnel.rs, vm.rs, program.rs} — SJIS tunnel decoding with the sjis_ext.bin mapping for VNTextPatch-rewritten AdvHD scripts; layout and encoding follow VNTextPatch (MIT)')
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


TERM_SOURCE_HEADERS = {'术语', '术语原文', '术语源', '术语表', 'term', 'terms', 'term source'}
TERM_TARGET_HEADERS = {'术语译文', '术语译名', '术语目标', 'term target', 'term translation'}
MAX_TERM_ENTRIES = 500


def load_workbook_terms(path):
    """Read the optional ``术语原文``/``术语译文`` columns of a workbook.

    Columns are located by their header cells; only the two-column
    (source term, target term) form is supported, and files without a term
    header simply yield no terms.
    """
    import xml.etree.ElementTree as ET

    namespace = {'m': 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
    terms = []
    seen = set()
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
            if terms:
                break
            root = ET.fromstring(archive.read(sheet))
            columns = None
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
                    values.append(text.strip())
                if columns is None:
                    lowered = [value.lower() for value in values]
                    source_at = next(
                        (index for index, value in enumerate(lowered) if value in TERM_SOURCE_HEADERS),
                        None)
                    target_at = next(
                        (index for index, value in enumerate(lowered) if value in TERM_TARGET_HEADERS),
                        None)
                    if source_at is not None and target_at is not None and source_at != target_at:
                        columns = (source_at, target_at)
                    continue
                source_at, target_at = columns
                if max(source_at, target_at) >= len(values):
                    continue
                source, target = values[source_at], values[target_at]
                if not source or not target or source in seen:
                    continue
                seen.add(source)
                terms.append((source, target))
                if len(terms) > MAX_TERM_ENTRIES:
                    raise RuntimeError(f'terminology entry budget exceeded in {path.name}')
    return terms


HYMT3_MODEL_NAME = 'Hy-MT3-1.8B-Q4_K_M.gguf'
HYMT3_MODEL_URL = f'https://huggingface.co/tencent/Hy-MT3-1.8B-GGUF/resolve/main/{HYMT3_MODEL_NAME}'
HYMT3_STYLE_GUIDE = (
    '翻译要求：\n'
    '1. 以原文为唯一语义依据，保留人物身份、人物关系、时代感与场景氛围。\n'
    '2. 对话要自然口语化，保留省略、犹豫、打断、感叹、反问、拟声词与句尾语气。\n'
    '3. 叙述和文学性描述保留意象、修辞与画面感，不添加原文没有的信息。\n'
    '4. 专有名词、称谓和术语保持统一；不要生硬直译，也不要过度润色。\n'
    '5. 数组内相邻文本可能属于同一场景，可利用前后文理解语气、人物关系和指代，但输出仍逐条对应。\n'
    '6. 拟声词按语境自然处理，不机械音译；比喻、夸张、反问必须保留，不得改成平铺直叙。\n'
)
HYMT3_PIPELINE_VERSION = 'hy-mt3-single-v4'
# The prompt layer knows two target languages; the CLI only offers the first
# one for now. Anything outside this set is rejected before a prompt is built
# and by argparse, so an unknown language never reaches the model.
HYMT3_LANGUAGE_NAMES = {
    'zh-Hans': '简体中文',
    'en': 'English',
}
# Target languages marked experimental in reports (not yet exposed on CLI).
HYMT3_EXPERIMENTAL_LANGUAGES = frozenset({'en'})
# Instruction fragments kept verbatim from the official Hy-MT3 templates
# (Tencent-Hunyuan/Hy-MT3 README, "Translation Task Instruction Examples").
HYMT3_DELIMITERS_RULE = '你必须在译文中保留等量的分隔符，绝对不可遗漏、转义或翻译该符号，并注意分隔符的位置。'
# Inference bounds from the same README: max_tokens 4096 with max_context 8192.
# Batch bounds keep one request plus its answer inside that context.
HYMT3_MAX_TOKENS = 4096
HYMT3_BATCH_ITEMS = 8
HYMT3_BATCH_CHARS = 3000
HYMT3_CACHE_FLUSH_ITEMS = 100
# Official sampling for 1.8B/7B. The 30B-A3B entry instead recommends
# temperature 0.7, top_p 1.0, top_k -1, repetition_penalty 1.0; a 30B model
# passed through this pipeline keeps the values below, so adjust this table
# when switching to it.
HYMT3_SAMPLING = {
    'temperature': 0.7,
    'top_p': 0.6,
    'top_k': 20,
    'repetition_penalty': 1.05,
}
HYMT3_RETRY_SAMPLING = {
    'temperature': 0.85,
    'top_p': 0.9,
    'top_k': 40,
    'repetition_penalty': 1.05,
}
HYMT3_FINAL_RETRY_SAMPLING = {
    'temperature': 0.95,
    'top_p': 0.95,
    'top_k': 50,
    'repetition_penalty': 1.05,
}
HYMT3_NEWLINE_RULE = '请保留与原文相同数量的换行符。'
HYMT3_MAX_NEWLINE_RULE = '不要新增超出原文数量的换行符。'
HYMT3_MAX_RECOVERY_PASSES = 2


class LocalizationEngineError(RuntimeError):
    """A localization route was requested for an engine that cannot carry it."""


def hymt3_language_name(language):
    """Display name of a target language; unknown languages are rejected."""
    try:
        return HYMT3_LANGUAGE_NAMES[language]
    except (KeyError, TypeError):
        raise ValueError(
            f'unsupported HYMT3 target language: {language!r}; '
            f'supported: {sorted(HYMT3_LANGUAGE_NAMES)}'
        ) from None


def hymt3_instruction(text, name, *, retranslate=False, exact_newlines=True):
    """Official instruction block: Default normally, Delimiters when the source
    carries markup that must survive translation."""
    if hymt3_markup_tokens(text):
        lead = '请重新将以下文本准确翻译为' if retranslate else '请将以下文本准确翻译为'
        prompt = f'{lead} {name}。\n{HYMT3_DELIMITERS_RULE}'
        if exact_newlines and '\n' in text:
            prompt += f'\n{HYMT3_NEWLINE_RULE}'
        return prompt
    lead = '请重新将以下文本翻译为' if retranslate else '将以下文本翻译为'
    if exact_newlines and '\n' in text:
        return f'{lead} {name}，{HYMT3_NEWLINE_RULE}注意只需要输出翻译后的结果，不要额外解释：'
    return f'{lead} {name}，注意只需要输出翻译后的结果，不要额外解释：'


def hymt3_prompt_for_language(text, language, *, strict=False, exact_newlines=True):
    """The single translation prompt template every HYMT3 site builds on."""
    name = hymt3_language_name(language)
    return f'{hymt3_instruction(text, name, retranslate=strict, exact_newlines=exact_newlines)}\n\n{text}'


def find_translation_workbook(source):
    found = workbook_template.find_workbook(source)
    if found is None:
        raise RuntimeError('HYMT3 localization requires an XLSX workbook in the game folder')
    return found


def hymt3_markup_tokens(text):
    return [match.group(0) for match in hymt3_markup_pattern().finditer(text)]


def hymt3_markup_pattern():
    return re.compile(r'\[[^\]]+\]|\\[A-Za-z]+|%[sd]|\{\{[^}]+\}\}|\$[A-Za-z_][A-Za-z0-9_]*')


def _split_edge_newlines(text):
    start = 0
    while start < len(text) and text[start] in '\r\n':
        start += 1
    end = len(text)
    while end > start and text[end - 1] in '\r\n':
        end -= 1
    return text[:start], text[start:end], text[end:]


def _restore_edge_newlines(source, target):
    leading, core, trailing = _split_edge_newlines(source)
    if not target or not core or (not leading and not trailing):
        return target
    return leading + target.strip('\r\n') + trailing


def _choose_newline_marker(text):
    for candidate in ('[n]', '[nl]', '[br]', '[newline]'):
        if candidate not in text:
            return candidate
    index = 0
    while f'[nl{index}]' in text:
        index += 1
    return f'[nl{index}]'


def _restore_newline_marker(core, raw_output, marker):
    tagged = core.replace('\n', marker)
    cleaned = restore_hymt3_markup(tagged, clean_hymt3_output(raw_output))
    # Strip again after expanding the marker so a marker dropped at the start/end cannot fake newline count.
    return clean_hymt3_output(cleaned.replace(marker, '\n'))


def _relevant_terms_text(text, glossary):
    relevant = [
        (source, target)
        for source, target in glossary
        if source and target and source in text
    ][:40]
    return '\n'.join(f'{source} 翻译成 {target}' for source, target in relevant)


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


_HYMT3_JSON_JOIN_RE = re.compile(r'[”"][,，]\s*[“"]')


def _is_forbidden_control_char(ch):
    return localization_table.is_forbidden_control_char(ch)


def _has_forbidden_control_chars(text):
    return localization_table.has_forbidden_control_chars(text)


def _strip_safe_whitespace(text):
    if not _has_forbidden_control_chars(text):
        return text.strip()
    start = 0
    end = len(text)
    while start < end and text[start].isspace() and not _is_forbidden_control_char(text[start]):
        start += 1
    while end > start and text[end - 1].isspace() and not _is_forbidden_control_char(text[end - 1]):
        end -= 1
    return text[start:end]


def clean_hymt3_output(text):
    text = _strip_safe_whitespace(text)
    if text.startswith('```') and text.endswith('```'):
        text = _strip_safe_whitespace(text[3:-3])
    for prefix in ('译文：', '翻译：'):
        if text.startswith(prefix):
            text = _strip_safe_whitespace(text[len(prefix):])
    return text


def hymt3_output_sane(text, source=''):
    lowered = text.lower()
    if any(marker in lowered for marker in (
        '{"source"', '"corrected"', 'source":', 'draft":', '修正后译文',
        '%e3%', '%e6%', '\\u4e', '\\u6', '["', '"]',
        '参考下面的翻译', '【原文】', '【日文原文】', '【当前译文】', '请输出修正后的简体中文译文',
        '注意只需要输出翻译后的结果', '保留等量的分隔符',
        '【错误译文', '【失败原因】', '未通过校验', '禁止沿用',
        '不可采用', '修正所有失败原因', '保留与原文相同数量的换行',
        '仍残留非', '不得残留任何非', '连同引号内原词一并意译', '含引号内引述词也须意译',
        '不要新增超出原文数量的换行符', '请合并多余换行',
        '在以下原文句子语境中', '请将其中残留未译的词段', '不要保留原文文字',
    )):
        return False
    if ('http://' in lowered or 'https://' in lowered) and '原文' not in text:
        return False
    src = source or ''
    src_lowered = src.lower()
    if 'oxed{' in lowered and 'oxed{' not in src_lowered:
        return False
    stripped = _strip_safe_whitespace(text)
    src_stripped = src.strip()
    if stripped in (']', '}', '[', '{') and src_stripped != stripped:
        return False
    lstripped = text.lstrip()
    src_lstripped = src.lstrip()
    if lstripped.startswith((']', '}')) and not src_lstripped.startswith(lstripped[0]):
        return False
    if any(marker in lowered and marker not in src_lowered for marker in (
        '```json', '输出：[', '输出：{', '输出:[', '输出:{', '输出格式：',
        '原json结构', '原数组等长', 'json 字符串数组', '# 目标文本列表',
        '提示：仅展示', '注意：输出仅包含', '✨ 翻译完成 ✨',
    )):
        return False
    if any(marker in text and marker not in src for marker in ('”]', '’]')):
        return False
    if any(ord(ch) > 0xFFFF for ch in text) and not any(ord(ch) > 0xFFFF for ch in src):
        return False
    if (
        len(_HYMT3_JSON_JOIN_RE.findall(text)) >= 2
        and len(_HYMT3_JSON_JOIN_RE.findall(text)) > len(_HYMT3_JSON_JOIN_RE.findall(src))
    ):
        return False
    return True


def validate_hymt3_translation(source, target, *, exact_newlines=True):
    if not target:
        return False, 'empty'
    if _has_forbidden_control_chars(target):
        return False, 'control_char'
    if hymt3_markup_tokens(source) != hymt3_markup_tokens(target):
        return False, 'markup'
    if exact_newlines:
        if source.count('\n') != target.count('\n'):
            return False, 'newline'
    elif target.count('\n') > source.count('\n'):
        return False, 'newline'
    return True, ''


def prepare_hymt3_source(text):
    return re.sub(r'\[rb,([^,\]]+),[^\]]+\]', r'\1', text)


def hymt3_foreign_script(text, language=studio_options.DEFAULT_TARGET_LANGUAGE):
    return localization_table.has_foreign_script(text, language)


def _hymt3_foreign_script_segments(text, language=studio_options.DEFAULT_TARGET_LANGUAGE):
    return localization_table.foreign_script_segments(text, language)


def hymt3_max_tokens(text):
    return min(HYMT3_MAX_TOKENS, max(256, len(text) * 4))


def hymt3_chat(server, source, strict=False, language=studio_options.DEFAULT_TARGET_LANGUAGE):
    import urllib.request

    prompt = hymt3_prompt_for_language(source, language, strict=strict)
    payload = json.dumps({
        'model': 'hymt3',
        'messages': [{'role': 'user', 'content': prompt}],
        'max_tokens': hymt3_max_tokens(source),
        **HYMT3_SAMPLING,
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


def hymt3_request(server, prompt, max_tokens=1024, schema=None, *, sampling=None):
    import urllib.request

    decoding = dict(HYMT3_SAMPLING)
    if sampling:
        decoding.update(sampling)
    payload = {
        'model': 'hymt3',
        'messages': [{'role': 'user', 'content': prompt}],
        'max_tokens': max_tokens,
        **decoding,
        'chat_template_kwargs': {'reasoning_effort': 'no_think'},
    }
    if schema is not None:
        payload['response_format'] = {'type': 'json_schema', 'schema': schema}
    request = urllib.request.Request(
        server.rstrip('/') + '/v1/chat/completions',
        data=json.dumps(payload).encode('utf-8'),
        headers={'Content-Type': 'application/json'},
    )
    with urllib.request.urlopen(request, timeout=300) as response:
        result = json.load(response)
    return result['choices'][0]['message']['content'].strip()


def hymt3_structured_prompt(batch, language=studio_options.DEFAULT_TARGET_LANGUAGE, terms=(), history=(),
                            *, exact_newlines=True):
    name = hymt3_language_name(language)
    joined = '\n'.join(batch)
    relevant = [(source, target) for source, target in glossary_lib.hint_terms(terms)
                if source and target and source in joined][:40]
    term_block = ''
    if relevant:
        term_block = (
            '# 术语参考（以下译名必须保持一致）\n'
            + '\n'.join(f'{source} → {target}' for source, target in relevant) + '\n')
    history_block = ''
    if history:
        payload = {
            'history': [
                {'source': text, 'role': 'context', 'do_not_translate': True}
                for text in history
            ],
        }
        history_block = (
            '# 历史前文（仅用于理解指代与语气）\n'
            '下列 JSON 中 do_not_translate=true 的内容只读，不要翻译或输出：\n'
            + json.dumps(payload, ensure_ascii=False) + '\n')
    newline_constraint = ''
    if any('\n' in item for item in batch):
        newline_constraint = (
            '5. 换行锁定：保留每条文本中原有的换行符数量，不要合并或增删换行。\n'
            if exact_newlines
            else '5. 换行控制：不要新增超出原文数量的换行符；自然断行可少于或等于原文换行数。\n'
        )
    return (
        f'# 任务目标\n'
        f'你是一名资深游戏本地化译者，负责把游戏剧本翻译成{name}。\n'
        '下方 source_text 是按顺序排列的游戏对话/文本 JSON 数组。请逐条翻译为自然、口语化的目标语言，'
        '保持人物语气、身份与场景氛围；相邻条目可能属于同一场景，可利用上下文理解指代与语气，'
        '但输出仍逐条对应。\n'
        '# 风格\n'
        '1. 以原文为唯一语义依据，不增删信息。\n'
        '2. 对话自然口语化，保留省略、犹豫、打断、感叹、反问与句尾语气。\n'
        '3. 叙述与文学性描述保留意象与修辞。\n'
        '4. 专有名词、称谓、术语保持一致。\n'
        '5. 拟声词按语境自然处理，不机械音译。\n'
        '# 严格约束\n'
        '1. 结构锁定：绝对保持原有的 JSON 数据结构、缩进和层级完全不变。\n'
        '2. 选择性翻译：仅翻译面向用户展示的可见文本内容。\n'
        '3. 禁止修改：严禁翻译或更改任何代码标签、键名、变量占位符或代码属性。\n'
        '4. 输出必须是与原数组等长、同顺序的 JSON 字符串数组。\n'
        + newline_constraint + history_block + term_block +
        '# 数据输入\n' + json.dumps(batch, ensure_ascii=False)
    )


def hymt3_retry_prompt(text, terms, language=studio_options.DEFAULT_TARGET_LANGUAGE, *, exact_newlines=True):
    name = hymt3_language_name(language)
    return (
        f'参考下面的翻译：\n{terms}\n'
        f'{hymt3_instruction(text, name, exact_newlines=exact_newlines)}\n\n{text}'
    )


def hymt3_plain_prompt(text, language=studio_options.DEFAULT_TARGET_LANGUAGE):
    return hymt3_prompt_for_language(text, language)


def hymt3_repair_prompt(source, target, terms, alternate=None, style=False,
                        language=studio_options.DEFAULT_TARGET_LANGUAGE, *, failures=(), exact_newlines=True):
    name = hymt3_language_name(language)
    prepared = prepare_hymt3_source(source)
    if failures:
        blocks = []
        recent = failures[-3:]
        for bad_target, issues in recent:
            reason_text = '；'.join(
                detail if isinstance(item, tuple) else str(item)
                for item in issues
                for detail in ([item[1]] if isinstance(item, tuple) else [item])
            )
            shown = bad_target if bad_target else '（空）'
            blocks.append(f'【错误译文（不可采用）】\n{shown}\n【失败原因】\n{reason_text}')
        term_block = f'参考下面的翻译：\n{terms}\n\n' if terms else ''
        rules = []
        if hymt3_markup_tokens(prepared):
            rules.append(HYMT3_DELIMITERS_RULE)
        if exact_newlines and '\n' in prepared:
            rules.append(HYMT3_NEWLINE_RULE)
        elif not exact_newlines and any(
            (item[0] if isinstance(item, tuple) else item) == 'newline'
            for _, issues in recent for item in issues
        ):
            rules.append(HYMT3_MAX_NEWLINE_RULE)
        untranslated_note = (
            f'，不得残留任何非{name}文字的未译词段（含引号内引述词也须意译为{name}）'
            if localization_table.allowed_scripts_for(language) is not None and any(
                (item[0] if isinstance(item, tuple) else item) in ('foreign_script', 'empty')
                for _, issues in recent for item in issues
            )
            else ''
        )
        rules.append(
            f'上述错误译文为未通过校验的负例，禁止沿用，必须修正所有失败原因{untranslated_note}。'
            f'只输出修正后的译文，不要解释。'
        )
        return (
            f'{term_block}'
            + '\n\n'.join(blocks)
            + f'\n\n请重新将以下文本准确翻译为 {name}。\n'
            + '\n'.join(rules)
            + f'\n\n{prepared}'
        )
    alternate_block = f'【第二参考译文】\n{alternate}\n\n' if alternate else ''
    style_block = HYMT3_STYLE_GUIDE if style else ''
    prompt = (
        f'参考下面的翻译：\n{terms}\n'
        f'{style_block}'
        f'【原文】\n{prepared}\n\n'
        f'【当前译文】\n{target}\n\n'
        f'{alternate_block}'
        f'请对照原文和参考译文，输出语义准确、术语一致的{name}译文；'
        f'若参考译文有误，必须纠正，不要只做同义改写。只输出译文，不要解释。'
    )
    if hymt3_markup_tokens(prepared):
        prompt += f'\n{HYMT3_DELIMITERS_RULE}'
    if exact_newlines and '\n' in prepared:
        prompt += f'\n{HYMT3_NEWLINE_RULE}'
    return prompt


def hymt3_validation_issues(source, target, language=studio_options.DEFAULT_TARGET_LANGUAGE,
                            *, exact_newlines=True):
    raw_target = target or ''
    raw_has_control = _has_forbidden_control_chars(raw_target)
    prepared = prepare_hymt3_source(source)
    cleaned = restore_hymt3_markup(
        prepared,
        _restore_edge_newlines(prepared, clean_hymt3_output(raw_target)),
    )
    issues = []
    valid, reason = validate_hymt3_translation(prepared, cleaned, exact_newlines=exact_newlines)
    if not valid:
        if reason == 'empty':
            issues.append(('empty', '译文为空'))
        elif reason == 'control_char':
            issues.append(('control_char', '包含非法控制字符（请直接输出纯文本译文）'))
        elif reason == 'markup':
            expected = ' '.join(hymt3_markup_tokens(prepared))
            issues.append(('markup', f'控制标记不匹配（应保留：{expected}）'))
        elif reason == 'newline':
            if exact_newlines:
                issues.append((
                    'newline',
                    f'换行符数量不一致（原文 {prepared.count(chr(10))} 个，译文 {cleaned.count(chr(10))} 个）',
                ))
            else:
                issues.append((
                    'newline',
                    f'换行符过多（原文最多 {prepared.count(chr(10))} 个，译文 {cleaned.count(chr(10))} 个，请合并多余换行）',
                ))
        else:
            issues.append((reason or 'invalid', reason or '格式无效'))
    if raw_has_control and not any(code == 'control_char' for code, _ in issues):
        issues.append(('control_char', '包含非法控制字符（请直接输出纯文本译文）'))
    # Self-commentary about the translation itself is never part of the game
    # text; source reverse-checks inside the detector keep legitimate 注/
    # "note" dialogue from being flagged.
    leak = think_leak.detect(cleaned, prepared)
    if leak.leaked:
        issues.append(('think_leak', f'包含翻译注释或自评（{"、".join(leak.markers)}）'))
    if localization_table.allowed_scripts_for(language) is not None and hymt3_foreign_script(cleaned, language):
        chunks = _hymt3_foreign_script_segments(cleaned, language)
        lang_name = hymt3_language_name(language)
        issues.append((
            'foreign_script',
            f'仍残留非{lang_name}文字的未译词段（{"、".join(chunks[:6])}），请连同引号内原词一并意译为{lang_name}',
        ))
    if not hymt3_output_sane(cleaned, prepared):
        issues.append(('output_sanity', '混入了提示语或格式符'))
    return cleaned, issues


def hymt3_acceptable(source, target, glossary=(), language=studio_options.DEFAULT_TARGET_LANGUAGE,
                     *, exact_newlines=True):
    cleaned, issues = hymt3_validation_issues(source, target, language, exact_newlines=exact_newlines)
    return cleaned, not issues


def hymt3_translation_agreement(first, second):
    from difflib import SequenceMatcher

    def normalize(text):
        return re.sub(r'[\s、。！？!?，,.；;：:“”「」『』（）()—…]+', '', text)

    return SequenceMatcher(None, normalize(first), normalize(second)).ratio()


def hymt3_translation_confidence(source, target, glossary, threshold=0.85, agreement=None,
                                 language=studio_options.DEFAULT_TARGET_LANGUAGE, *, exact_newlines=True):
    prepared = prepare_hymt3_source(source)
    restored = restore_hymt3_markup(
        prepared,
        _restore_edge_newlines(prepared, clean_hymt3_output(target)),
    )
    valid, reason = validate_hymt3_translation(prepared, restored, exact_newlines=exact_newlines)
    if valid and _has_forbidden_control_chars(target):
        valid, reason = False, 'control_char'
    leak = think_leak.detect(restored, prepared).leaked
    script_checked = localization_table.allowed_scripts_for(language) is not None
    foreign_script = script_checked and hymt3_foreign_script(restored, language)
    output_sane = hymt3_output_sane(restored, prepared)
    source_has_foreign = script_checked and hymt3_foreign_script(prepared, language)
    unchanged = restored == prepared
    length_ratio = len(restored) / max(len(prepared), 1)
    has_target_script = localization_table.has_target_script(restored, language)
    label_mismatch = len(re.findall(r'【[^】]+】', prepared)) != len(re.findall(r'【[^】]+】', restored))
    glossary_variant = False
    for term, expected in glossary:
        if term in prepared and expected not in restored and term in restored:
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
        if foreign_script:
            score -= 0.35
            reasons.append('foreign_script')
        if not output_sane:
            score -= 0.35
            reasons.append('output_sanity')
        if leak:
            score -= 0.45
            reasons.append('think_leak')
        if unchanged and source_has_foreign:
            score -= 0.45
            reasons.append('unchanged')
        if not has_target_script and source_has_foreign:
            score -= 0.30
            reasons.append('no_target_script')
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
            'foreign_script': foreign_script,
            'output_sane': output_sane,
            'unchanged': unchanged,
            'length_ratio': round(length_ratio, 3),
            'has_target_script': has_target_script,
            'speaker_label_mismatch': label_mismatch,
            'glossary_variant': glossary_variant,
            'numeric_mismatch': numeric_mismatch,
            'agreement': round(agreement, 3) if agreement is not None else None,
        },
    }


def hymt3_should_upgrade(source, target, glossary, threshold=0.85, agreement=None,
                         language=studio_options.DEFAULT_TARGET_LANGUAGE):
    return hymt3_translation_confidence(source, target, glossary, threshold, agreement, language)['upgrade']


def hymt3_label_prompt(label, language, contexts=()):
    prompt = (
        f'将以下游戏说话人标签翻译成{hymt3_language_name(language)}，只输出译文，不要解释：\n\n'
        + label)
    if contexts:
        prompt += (
            '\n\n# 标签上下文（按剧情先后顺序排列，仅用于理解身份与语气，不要翻译或输出）\n'
            + glossary_lib.context_lines(contexts))
    return prompt


def bootstrap_hymt3_glossary(rows, server, language=studio_options.DEFAULT_TARGET_LANGUAGE):
    """Rules-only glossary bootstrap (labels translated one by one)."""
    def translate_label(label, contexts):
        return clean_hymt3_output(hymt3_request(
            server, hymt3_label_prompt(label, language, contexts), 128))

    def clean_request(prompt, max_tokens, schema):
        return hymt3_request(server, prompt, max_tokens, schema)

    bootstrapped, _ = glossary_lib.build(
        rows, 'rules', translate_label, clean_request, hymt3_language_name(language))
    return bootstrapped


def find_llama_server():
    import shutil as _shutil

    found = _shutil.which('llama-server')
    if found:
        return Path(found)
    root = TOOLCHAIN_HOME / 'hymt3'
    candidates = sorted(root.glob('llama-*/llama-server'))
    candidates += sorted(root.glob('llama-*/llama-server.exe'))
    return candidates[-1] if candidates else None


def hymt3_model_sources(model_url=None):
    """Download chain for the model: a configured URL wins over the defaults."""
    if model_url:
        return [model_url]
    return list(hymt3_settings.MODEL_SOURCES)


def ensure_hymt3_model(path, url=None):
    """Return a usable Hy-MT3 model file, downloading through the source chain."""
    destination = Path(path)
    return hymt3_settings.ensure_model_chain(destination, hymt3_model_sources(url))


def start_hymt3_server(model, workers, port=18080, context=32768, model_url=None):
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


def hymt3_cache_path(rows):
    """Default HYMT3 cache file: keyed by the rows' content, never by a file name."""
    key = workbook_template.content_cache_key(list(rows))[:12]
    return hymt3_settings.pc2android_home() / 'hymt3' / 'cache' / f'{HYMT3_PIPELINE_VERSION}-{key}.json'


def hymt3_batch_split(texts):
    """Batches bounded by item count and prompt size: one request plus its
    answer must stay inside the model's 8192-token context."""
    batches = []
    current = []
    chars = 0
    for text in texts:
        length = len(prepare_hymt3_source(text))
        if current and (len(current) >= HYMT3_BATCH_ITEMS or chars + length > HYMT3_BATCH_CHARS):
            batches.append(current)
            current = []
            chars = 0
        current.append(text)
        chars += length
    if current:
        batches.append(current)
    return batches


def prepare_hymt3_catalog(source, args, rows=None, *, translator=None, model=None, workers=None,
                          cache=None, target_language=None, server=None, model_url=None,
                          adapter='qlie', extra_terms=None):
    from collections import Counter
    from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
    import inspect
    import subprocess
    import time

    language = target_language or getattr(args, 'target_language', None) or studio_options.DEFAULT_TARGET_LANGUAGE
    hymt3_language_name(language)
    workbook = None
    if rows is None:
        workbook, rows = find_translation_workbook(source)
    sources = list(rows)
    limit = getattr(args, 'hymt3_limit', None)
    if limit:
        sources = sources[:limit]
    explicit_terms = list(extra_terms or [])
    resolved = getattr(args, 'hymt3_settings', None) or {}
    pivot = resolved.get('pivot_language') or getattr(args, 'hymt3_pivot', None)
    if pivot:
        hymt3_language_name(pivot)
        pivot = None if pivot == language else pivot
    # Translation identity: explicit terms plus model, language, pivot and the
    # glossary strategy. The bootstrapped glossary itself stays out of the key
    # because it is model-made and varies from run to run.
    cache_inputs = sources + [
        f'{term_source}={term_target}' for term_source, term_target in explicit_terms] + [
        f'language={language}', f'pivot={pivot or ""}',
        f'model={Path(model).name if model is not None else ""}',
        glossary_lib.CACHE_IDENTITY,
    ]
    content_key = workbook_template.content_cache_key(cache_inputs)
    if cache is None:
        cache = resolved.get('cache') or getattr(args, 'hymt3_cache', None)
    cache = Path(cache) if cache is not None else hymt3_cache_path(cache_inputs)
    exact_newlines = localization_adapters.requires_exact_newlines(adapter)
    cached = json.loads(cache.read_text(encoding='utf-8')) if cache.is_file() else {}
    translations = dict(cached)
    stats = Counter()
    initial_negatives = {}
    if translator is not None:
        pending = [text for text in sources if text not in cached]
    else:
        pending = []
        for text in sources:
            if text not in cached:
                pending.append(text)
                continue
            cleaned_cached, cached_issues = hymt3_validation_issues(
                text, cached[text], language, exact_newlines=exact_newlines,
            )
            if cached_issues:
                cached.pop(text, None)
                pending.append(text)
                if cleaned_cached and cleaned_cached != prepare_hymt3_source(text):
                    initial_negatives[text] = [(cleaned_cached, cached_issues)]
                stats['cache_rejected'] += 1
        if stats['cache_rejected']:
            record_remediation(
                f'hymt3 cache rejected {stats["cache_rejected"]} untranslated/invalid '
                'cached entries for negative-example retry'
            )
    server = server or resolved.get('server') or getattr(args, 'hymt3_server', None)
    model_url = model_url or resolved.get('model_url') or getattr(args, 'hymt3_model_url', None)
    process = None
    glossary = explicit_terms
    glossary_meta = {'strategy': 'hybrid'}
    worker_count = workers if workers is not None else getattr(args, 'hymt3_workers', None)
    if worker_count is None and resolved.get('workers_explicit'):
        worker_count = resolved['workers']
    if worker_count is None:
        worker_count = hymt3_settings.baseline_workers()
    # Nothing explicit anywhere: measure the live server before the main pass.
    measure_automatically = (
        workers is None and getattr(args, 'hymt3_workers', None) is None
        and not resolved.get('workers_explicit', False)
    )
    if pending and translator is not None:
        for text in pending:
            prepared_source = prepare_hymt3_source(text)
            translated = restore_hymt3_markup(
                prepared_source,
                _restore_edge_newlines(prepared_source, clean_hymt3_output(translator(text))),
            )
            translations[text] = translated
            cached[text] = translated
        pending = []
    elif pending:
        model_path = model if model is not None else getattr(args, 'hymt3_model', None)
        if model_path is None:
            model_path = hymt3_settings.default_model_path()
        if not server:
            server, process = start_hymt3_server(
                model_path,
                worker_count,
                port=18080,
                context=32768,
                model_url=model_url,
            )
        def translate_label(label, contexts):
            return clean_hymt3_output(hymt3_request(
                server, hymt3_label_prompt(label, language, contexts), 128))

        def clean_request(prompt, max_tokens, schema):
            return hymt3_request(server, prompt, max_tokens, schema)

        try:
            # One strategy: the rules layer always runs, the frequency+cleaning
            # layer extends it. A cleaning failure keeps the rules layer.
            bootstrapped, glossary_meta = glossary_lib.build(
                rows, 'hybrid', translate_label, clean_request,
                hymt3_language_name(language))
            if glossary_meta.get('cleaning_failed'):
                record_remediation(
                    'hymt3 glossary cleaning failed; kept rules glossary without model-cleaned terms')
            known = {term_source for term_source, _ in glossary}
            glossary.extend(pair for pair in bootstrapped if pair[0] not in known)
        except Exception as error:  # noqa: BLE001 — a bootstrap failure must not abort the run
            record_remediation(
                f'hymt3 glossary bootstrap failed ({error}); continuing without model-built terms')
            glossary_meta = {'strategy': 'hybrid', 'failed': True}
        if measure_automatically:
            probe_cursor = [0]
            probe_span = 16
            if len(pending) >= 16:
                warmup_count = min(max(worker_count, 2), 8, len(pending) // 3)
                if warmup_count > 0:
                    with ThreadPoolExecutor(max_workers=worker_count) as pool:
                        list(pool.map(
                            lambda text: hymt3_chat(server, text, language=language),
                            pending[:warmup_count],
                        ))
                    probe_cursor[0] = warmup_count
                probe_span = max(1, min(16, (len(pending) - probe_cursor[0]) // 2))

            def measure(candidate):
                if len(pending) >= 16:
                    start_idx = probe_cursor[0]
                    sample = pending[start_idx:start_idx + probe_span] or pending[:probe_span]
                    probe_cursor[0] = start_idx + len(sample)
                else:
                    sample = pending[:16]
                began = time.time()
                with ThreadPoolExecutor(max_workers=candidate) as pool:
                    list(pool.map(lambda text: hymt3_chat(server, text, language=language), sample))
                return len(sample) / max(time.time() - began, 1e-6)

            worker_count = hymt3_settings.autotune_workers(measure, worker_count)
    started = time.time()

    target_fn = getattr(hymt3_request, 'side_effect', None)
    check_fn = target_fn if callable(target_fn) else hymt3_request
    try:
        sig = inspect.signature(check_fn)
        accepts_sampling = 'sampling' in sig.parameters or any(
            param.kind == inspect.Parameter.VAR_KEYWORD for param in sig.parameters.values()
        )
    except (TypeError, ValueError):
        accepts_sampling = False

    def structured_pass(texts, target, target_server, pass_terms=()):
        schema = {
            'type': 'array',
            'items': {'type': 'string'},
            'minItems': len(texts),
            'maxItems': len(texts),
        }
        data = json.loads(hymt3_request(
            target_server,
            hymt3_structured_prompt(texts, target, pass_terms, exact_newlines=exact_newlines),
            min(HYMT3_MAX_TOKENS, 256 + sum(len(item) for item in texts) * 2),
            schema,
        ))
        if len(data) != len(texts):
            raise ValueError('HYMT3 batch length mismatch')
        return [str(item) for item in data]

    def batch_translate(batch, target_server):
        cores = [_split_edge_newlines(prepare_hymt3_source(text))[1] for text in batch]
        non_empty_indices = [idx for idx, core in enumerate(cores) if core]
        if not non_empty_indices:
            return batch, list(batch)
        prepared = [cores[idx] for idx in non_empty_indices]
        if pivot:
            # Small languages often translate better through a pivot language;
            # the retry/repair policy below still runs on the final target text.
            prepared = structured_pass(prepared, pivot, target_server)
        translated = structured_pass(prepared, language, target_server, glossary)
        data = list(batch)
        for idx, value in zip(non_empty_indices, translated):
            data[idx] = value
        return batch, data

    def request_or_none(target_server, prompt, max_tokens, schema=None, sampling=None):
        try:
            if sampling is not None and accepts_sampling:
                return hymt3_request(target_server, prompt, max_tokens, schema, sampling=sampling)
            return hymt3_request(target_server, prompt, max_tokens, schema)
        except Exception:
            return ''

    def translate_group(group, target_server, workers, label, *, skip_initial_if_negative=False):
        completed = 0
        group_unresolved = []
        group_resolved = 0

        def process_one(text, target, *, skip_initial=False):
            counters = Counter()
            prepared_source = prepare_hymt3_source(text)
            leading, core, trailing = _split_edge_newlines(prepared_source)
            if not core:
                return text, text, True, counters
            row_terms = _relevant_terms_text(core, glossary)
            has_nl = '\n' in core
            negatives = list(initial_negatives.get(text, ()))

            def record_negative(bad_target, issues):
                if not issues:
                    return
                if not bad_target and negatives:
                    return
                if any(existing == bad_target for existing, _ in negatives):
                    return
                negatives.append((bad_target, issues))
                if len(negatives) > 3:
                    del negatives[:-3]

            def evaluate(raw_output, marker=None):
                if marker:
                    raw_output = _restore_newline_marker(core, raw_output, marker)
                return hymt3_validation_issues(text, raw_output, language, exact_newlines=exact_newlines)

            def format_failures(marker=None):
                if not marker:
                    return tuple(negatives)
                return tuple(
                    (bad.replace('\n', marker) if bad else bad, issues)
                    for bad, issues in negatives
                )

            if skip_initial and negatives:
                target, issues = negatives[-1]
            elif target is None:
                raw_single = request_or_none(
                    target_server,
                    hymt3_retry_prompt(core, row_terms, language=language, exact_newlines=exact_newlines),
                    hymt3_max_tokens(text),
                )
                target, issues = evaluate(raw_single)
                counters[label + '_single'] += 1
                if issues:
                    record_negative(target, issues)
            else:
                target, issues = evaluate(target)
                if issues:
                    record_negative(target, issues)

            if issues:
                counters['retry'] += 1
                marker = (
                    _choose_newline_marker(core)
                    if (exact_newlines and has_nl and any(code == 'newline' for code, _ in issues))
                    else None
                )
                prompt_src = core.replace('\n', marker) if marker else core
                last_bad = negatives[-1][0] if negatives else target
                if marker and last_bad:
                    last_bad = last_bad.replace('\n', marker)
                raw_retry = request_or_none(
                    target_server,
                    hymt3_repair_prompt(
                        prompt_src,
                        last_bad,
                        row_terms,
                        language=language,
                        failures=format_failures(marker),
                        exact_newlines=exact_newlines,
                    ),
                    hymt3_max_tokens(text),
                    sampling=HYMT3_RETRY_SAMPLING,
                )
                target, issues = evaluate(raw_retry, marker)
                if issues:
                    record_negative(target, issues)

            guided_terms = []
            if issues:
                counters['repair'] += 1
                leaked_prompt = any(code in ('output_sanity', 'think_leak') for code, _ in issues)
                exact_nl_fail = exact_newlines and has_nl and any(code == 'newline' for code, _ in issues)
                foreign_fail = any(code == 'foreign_script' for code, _ in issues)
                if leaked_prompt or exact_nl_fail:
                    marker = _choose_newline_marker(core) if (exact_newlines and has_nl) else None
                    prompt_src = core.replace('\n', marker) if marker else core
                    raw_repair = request_or_none(
                        target_server,
                        hymt3_prompt_for_language(
                            prompt_src, language, strict=True, exact_newlines=exact_newlines,
                        ),
                        hymt3_max_tokens(text),
                        sampling=HYMT3_RETRY_SAMPLING,
                    )
                else:
                    if foreign_fail and target:
                        lang_name = hymt3_language_name(language)
                        stuck_segs = [
                            seg for seg in _hymt3_foreign_script_segments(target, language)
                            if seg in core and len(seg) <= 20
                        ][:4]
                        for seg in stuck_segs:
                            seg_prompts = (
                                (
                                    f'在以下原文句子语境中：\n{core}\n\n'
                                    f'请将其中残留未译的词段「{seg}」翻译为{lang_name}'
                                    f'（只输出该词的{lang_name}译名，不要保留原文文字，不要解释）：',
                                    None,
                                ),
                                (
                                    hymt3_prompt_for_language(seg, language, exact_newlines=False),
                                    HYMT3_RETRY_SAMPLING,
                                ),
                            )
                            for seg_prompt, seg_sampling in seg_prompts:
                                seg_raw = request_or_none(target_server, seg_prompt, 64, sampling=seg_sampling)
                                seg_clean = clean_hymt3_output(seg_raw).strip('「」『』“”‘’"\' ')
                                if (
                                    seg_clean
                                    and seg_clean != seg
                                    and '\n' not in seg_clean
                                    and len(seg_clean) <= max(len(seg) * 3, 12)
                                    and not hymt3_foreign_script(seg_clean, language)
                                    and not _has_forbidden_control_chars(seg_clean)
                                    and hymt3_output_sane(seg_clean, seg)
                                    and not think_leak.detect(seg_clean, seg).leaked
                                ):
                                    guided_terms.append((seg, seg_clean))
                                    break
                    marker = None
                    if guided_terms:
                        guided_lines = '\n'.join(f'{src_seg} 翻译成 {dst_seg}' for src_seg, dst_seg in guided_terms)
                        combined_terms = f'{row_terms}\n{guided_lines}' if row_terms else guided_lines
                        raw_repair = request_or_none(
                            target_server,
                            hymt3_retry_prompt(
                                core, combined_terms, language=language, exact_newlines=exact_newlines,
                            ),
                            hymt3_max_tokens(text),
                            sampling=HYMT3_RETRY_SAMPLING,
                        )
                    else:
                        last_bad = negatives[-1][0] if negatives else target
                        raw_repair = request_or_none(
                            target_server,
                            hymt3_repair_prompt(
                                core,
                                last_bad,
                                row_terms,
                                language=language,
                                failures=format_failures(),
                                exact_newlines=exact_newlines,
                            ),
                            hymt3_max_tokens(text),
                            sampling=HYMT3_FINAL_RETRY_SAMPLING,
                        )
                target, issues = evaluate(raw_repair, marker)
                if issues:
                    record_negative(target, issues)

            if issues:
                counters['plain'] += 1
                marker = _choose_newline_marker(core) if (exact_newlines and has_nl) else None
                prompt_src = core.replace('\n', marker) if marker else core
                single_schema = {
                    'type': 'array',
                    'items': {'type': 'string'},
                    'minItems': 1,
                    'maxItems': 1,
                }
                plain_glossary = list(glossary) + guided_terms if guided_terms else glossary
                final_prompt = hymt3_structured_prompt(
                    [prompt_src], language, plain_glossary, exact_newlines=exact_newlines,
                )
                raw_final = request_or_none(
                    target_server,
                    final_prompt,
                    hymt3_max_tokens(text),
                    schema=single_schema,
                    sampling=HYMT3_FINAL_RETRY_SAMPLING,
                )
                try:
                    parsed_final = json.loads(raw_final)
                    if isinstance(parsed_final, list) and len(parsed_final) == 1:
                        raw_final = str(parsed_final[0])
                except (TypeError, ValueError):
                    pass
                target, issues = evaluate(raw_final, marker)

            if issues:
                if target:
                    record_negative(target, issues)
                if negatives:
                    initial_negatives[text] = list(negatives[-3:])
                counters['unresolved'] += 1
                return text, text, False, counters
            initial_negatives.pop(text, None)
            return text, target, True, counters

        def translate_batch(batch):
            if skip_initial_if_negative and len(batch) == 1 and batch[0] in initial_negatives:
                return 0, [process_one(batch[0], None, skip_initial=True)]
            try:
                _, data = batch_translate(batch, target_server)
            except Exception:
                if len(batch) > 1:
                    mid = len(batch) // 2
                    left_failed, left_results = translate_batch(batch[:mid])
                    right_failed, right_results = translate_batch(batch[mid:])
                    return left_failed + right_failed, left_results + right_results
                return 1, [process_one(batch[0], None)]
            results = [process_one(text, target) for text, target in zip(batch, data)]
            return 0, results

        batches = iter([[text] for text in group] if skip_initial_if_negative else hymt3_batch_split(group))
        max_in_flight = max(workers * 2, 2)
        flushed = 0
        in_flight = set()

        def flush_progress():
            nonlocal flushed
            write_json_atomic(cache, cached)
            flushed = completed
            print(
                f'HYMT3: {completed}/{len(group)} translated '
                f'({completed / max(time.time() - started, 0.001):.2f}/s)',
                flush=True,
            )

        def submit_more(pool):
            while len(in_flight) < max_in_flight:
                try:
                    batch = next(batches)
                except StopIteration:
                    break
                in_flight.add(pool.submit(translate_batch, batch))

        with ThreadPoolExecutor(max_workers=workers) as pool:
            try:
                submit_more(pool)
                while in_flight:
                    done, in_flight = wait(in_flight, return_when=FIRST_COMPLETED)
                    pending_error = None
                    batch_merged = False
                    for future in done:
                        try:
                            batch_failed, results = future.result()
                        except BaseException as error:
                            if pending_error is None:
                                pending_error = error
                            continue
                        if batch_failed:
                            stats[label + '_batch_failed'] += batch_failed
                        for text, target, item_resolved, counters in results:
                            counters.pop('unresolved', None)
                            stats.update(counters)
                            translations[text] = target
                            if item_resolved:
                                cached[text] = target
                                group_resolved += 1
                            else:
                                group_unresolved.append(text)
                            completed += 1
                        batch_merged = True
                    if batch_merged and (flushed == 0 or completed - flushed >= HYMT3_CACHE_FLUSH_ITEMS):
                        flush_progress()
                    if pending_error is not None:
                        raise pending_error
                    submit_more(pool)
            finally:
                for future in in_flight:
                    future.cancel()
                if completed > flushed:
                    write_json_atomic(cache, cached)
                    flushed = completed
        return group_unresolved, group_resolved

    try:
        if pending:
            remaining_unresolved, prev_resolved = translate_group(pending, server, worker_count, 'primary')
            for _ in range(HYMT3_MAX_RECOVERY_PASSES):
                if not remaining_unresolved:
                    break
                if prev_resolved <= 0 and len(remaining_unresolved) > 32:
                    break
                stats['recovery_pass'] += len(remaining_unresolved)
                remaining_unresolved, prev_resolved = translate_group(
                    remaining_unresolved, server, worker_count, 'recovery',
                    skip_initial_if_negative=True,
                )
            if remaining_unresolved:
                stats['unresolved'] = len(remaining_unresolved)
    finally:
        if process is not None:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()

    for text in sources:
        translations.setdefault(text, text)
    catalog = LocalizationCatalog.from_exact_map(
        {text: translations[text] for text in sources},
        adapter,
        source_name=workbook.name if workbook is not None else '',
    )
    model_name = model if model is not None else getattr(args, 'hymt3_model', None)
    report = {
        'engine': 'hymt3',
        'pipeline': HYMT3_PIPELINE_VERSION,
        'pivot': pivot or '',
        'terms': len(explicit_terms),
        'glossary': glossary_meta,
        'localization': catalog.manifest(),
        'models': {
            'primary': Path(model_name).name if model_name else HYMT3_MODEL_NAME,
        },
        'license': 'Apache-2.0',
        'workbook': workbook.name if workbook is not None else '',
        'workbook_sha256': hashlib.sha256(workbook.read_bytes()).hexdigest() if workbook is not None else '',
        'content_key': content_key,
        'target_language': language,
        'experimental': language in HYMT3_EXPERIMENTAL_LANGUAGES,
        'entries': len(sources),
        'stats': dict(stats),
        'unresolved': stats['unresolved'],
        'cache_rejected': stats['cache_rejected'],
        'unchanged': sum(translations[text] == text for text in sources),
        'foreign_script': sum(hymt3_foreign_script(translations[text], language) for text in sources),
        'workers': worker_count,
        'elapsed_seconds': round(time.time() - started, 2),
    }
    write_json_atomic(cache, cached)
    if report['experimental']:
        record_remediation(
            f'hymt3 target language {language} is experimental: '
            'format, leak, and target-script validation was applied'
        )
    record_remediation(
        f'generated {len(sources)} HYMT3 localized text entries from '
        f'{workbook.name if workbook is not None else "in-memory rows"} '
        f'({stats["unresolved"]} unresolved)'
    )
    return catalog, report


# --- localization orchestration entry points -------------------------------
# The pipeline asks these what to do before touching the network: which route a
# game takes, whether a dry run may translate at all, and how a model run is
# assembled. None of them writes to the original game directory.

WEBVIEW_RPGM_ENGINES = ('rmmv', 'rmmz')
WEBVIEW_ENGINES = tuple(webview_preflight.WEBVIEW_ENGINE_PREFLIGHT_MODES)


def _has_electron_resources(directory):
    res_dir = directory / 'resources'
    if not res_dir.is_dir():
        return False
    return any(item.is_file() for item in res_dir.glob('*.asar')) or (res_dir / 'app').is_dir()


def _webview_scan_root(source, engine=None):
    path = Path(source).expanduser().resolve()
    if not path.is_dir():
        return path
    root = game_root(path)
    if engine == 'electron' and (
        _has_electron_resources(root) or _has_electron_resources(root / 'Data')
    ):
        return root
    if root == path or root.parent == path:
        return path
    return root


def _scan_webview_native_addons(source, engine=None):
    scan_root = _webview_scan_root(source, engine=engine)
    report = webview_preflight.scan_webview_native_addons(scan_root)
    findings = None
    if engine in WEBVIEW_RPGM_ENGINES:
        findings = [
            item for item in report['findings']
            if not (
                item.get('kind') == 'native-library'
                and str(item.get('path', '')).lower().endswith('.dll')
            )
        ]
    elif engine == 'electron' and _has_electron_resources(scan_root / 'Data'):
        def _is_data_framework_library(item):
            if item.get('kind') != 'native-library':
                return False
            parts = [
                part
                for part in str(item.get('path', '')).replace('\\', '/').strip('/').split('/')
                if part
            ]
            if len(parts) < 2 or parts[0].lower() != 'data':
                return False
            if len(parts) == 2:
                return parts[1].lower() in webview_preflight.FRAMEWORK_BINARY_NAMES
            return (
                len(parts) == 3
                and parts[1].lower() == 'swiftshader'
                and parts[2].lower() in webview_preflight.FRAMEWORK_BINARY_NAMES
            )

        findings = [
            item for item in report['findings']
            if not _is_data_framework_library(item)
        ]
    if findings is not None:
        summary = dict(report.get('summary') or {})
        summary['findings'] = len(findings)
        report = dict(report)
        report['findings'] = findings
        report['blocked'] = bool(findings)
        report['summary'] = summary
    return report


def _ensure_no_webview_native_addons(source, engine=None):
    report = _scan_webview_native_addons(source, engine=engine)
    if report['blocked']:
        details = '; '.join(
            f"{item['path']}: {item['reason']}" for item in report['findings'])
        raise webview_preflight.WebViewNativeAddonError(
            f'WebView native addons and bundled native libraries are not supported: {details}')
    return report


def ensure_hymt3_engine_supported(engine, qlie=False, willplus=False, krkr=False,
                                  localization_engine=None):
    """Return the adapter a local-model run may target, or raise by name."""
    adapter = localization_adapters.adapter_for(
        engine, qlie=qlie, willplus=willplus, krkr=krkr,
        localization_engine=localization_engine)
    if adapter is not None and adapter.can_extract:
        return adapter.name
    raise LocalizationEngineError(
        f'--localization-source hymt3 不支持引擎 {engine}：'
        '本地模型翻译仅适用于 QLIE / WillPlus / KiriKiri、CrySirror 文本引擎'
        '（Aoi / Pasture / SRPG Studio / Artemis / Bishop / RealLive / Malie / Siglus）、'
        'RGSS1/2/3、Godot 与 RPG Maker MV/MZ。'
    )


def _fill_table(table, plan):
    """Merge provided translation sources into an extracted standard table."""
    filled = table.fill_by_source(plan.get('translations') or {})
    provided = plan.get('provided') or {}
    if provided:
        filled += table.fill_by_key(provided)
    return filled


def _guard_localization_table(table, adapter_name):
    """Clear targets carrying forbidden control chars or corrupted structure."""
    if table is None:
        return 0
    rejected = localization_table.sanitize_table_targets(table, engine=adapter_name)
    if rejected:
        REMEDIATION.append(
            f'{adapter_name} control-char gate cleared {rejected} target(s) '
            'carrying forbidden control chars or corrupted structure'
        )
    return rejected


def dump_translation_table(table, args):
    """Write the filled standard table next to the APK for review and re-import."""
    if table is None or not table.filled_count() or getattr(args, 'dry_run', False):
        return None
    out = getattr(args, 'out', None)
    name = getattr(args, 'name', None)
    if out is None or not name:
        return None
    path = Path(out) / f'{name}.table.tsv'
    localization_table.write_table(path, table)
    print(f'[table] wrote {path}', flush=True)
    return path


def plan_localization(source, args, executable=None):
    """Decide the localization route for ``source`` without touching the network.

    Every extractable engine produces one standard table; a shipped workbook
    (XLSX) or standard table (TSV) only fills target cells of that table, and
    the local model fills the remaining empty cells. The rest of the pipeline
    never looks at engine-specific files.
    """
    source = Path(source)
    requested_engine = getattr(args, 'engine', 'auto')
    engine = detect_engine(source) if requested_engine == 'auto' else requested_engine
    root = game_root(source)
    if engine in RGSS_ENGINE_SPECS:
        # Same reason as --export-table: game_root() may stop on a nested www/
        # tree; RGSS data only exists at the RGSS root.
        root = rgss_root(source, engine) or root
    qlie = (root / 'GameData').is_dir() and any((root / 'GameData').glob('data*.pack'))
    willplus = willplus_layout(root)
    krkr = krkr_layout(root)
    adapter = localization_adapters.adapter_for(
        engine, qlie=qlie, willplus=willplus, krkr=krkr,
        localization_engine=getattr(args, 'localization_engine', None))
    requested = getattr(args, 'localization_source', None) or studio_options.DEFAULT_LOCALIZATION
    found = workbook_template.find_workbook(source)
    workbook = {'path': str(found[0]), 'entries': len(found[1])} if found else None
    translations = dict(found[1]) if found else {}
    terms = load_workbook_terms(found[0]) if found else []
    found_table = localization_table.find_table(source)
    table_source = None
    provided = {}
    if found_table:
        table_source = {'path': str(found_table[0]), 'entries': found_table[1].filled_count()}
        provided = {
            entry.key: (entry.source, entry.target)
            for entry in found_table[1].entries if entry.target.strip()
        }
        known = {term_source for term_source, _ in terms}
        terms.extend(pair for pair in found_table[1].all_terms() if pair[0] not in known)
    has_source = found is not None or found_table is not None
    if requested == 'hymt3':
        ensure_hymt3_engine_supported(
            engine, qlie, willplus, krkr,
            localization_engine=getattr(args, 'localization_engine', None))
        route = 'hymt3'
    elif requested == 'workbook' and not has_source:
        raise RuntimeError(
            f'--localization-source workbook requires a translation workbook or standard table '
            f'in or under {source}; none was found')
    elif requested == 'none':
        route = 'none'
    elif has_source:
        route = 'workbook'
    else:
        route = 'none'
    table = None
    if route != 'none' and adapter is not None and adapter.can_extract:
        table = adapter.extract(root, executable)
        _fill_table(table, {'translations': translations, 'provided': provided})
        if found_table:
            table.source_name = Path(found_table[0]).name
        elif found:
            table.source_name = Path(found[0]).name
    rows = table.rows() if table is not None else list(translations)
    return {'route': route, 'workbook': workbook, 'table_source': table_source,
            'table': table, 'provided': provided, 'rows': rows,
            'translations': translations, 'terms': terms, 'engine': engine, 'adapter': adapter}


def gate_dry_run_localization(args, plan):
    """Report what a run would do and stop it before any download or request.

    Returns ``True`` when the caller must not translate; the model chain, the
    llama-server and the catalog stage are all skipped in that case.
    """
    if not getattr(args, 'dry_run', False):
        return False
    route = plan.get('route')
    workbook = plan.get('workbook') or {}
    table_source = plan.get('table_source') or {}
    if route == 'workbook':
        if workbook:
            print(
                f'将使用对照表 {workbook.get("path")}（{workbook.get("entries")} 条）',
                flush=True,
            )
        elif table_source:
            print(
                f'将使用标准表 {table_source.get("path")}（{table_source.get("entries")} 条）',
                flush=True,
            )
        else:
            print('不翻译：未识别到对照表', flush=True)
    elif route == 'hymt3':
        language = (getattr(args, 'hymt3_settings', None) or {}).get('target_language') \
            or getattr(args, 'target_language', None) or studio_options.DEFAULT_TARGET_LANGUAGE
        hymt3_language_name(language)
        count = len(plan.get('rows') or [])
        hint = '' if count else '（未在游戏数据中找到可翻译文本）'
        print(f'将翻译 {count} 条（目标语言 {language}）{hint}', flush=True)
    else:
        print('不翻译：未识别到对照表', flush=True)
    return True


def run_hymt3_translation(source, rows, args, *, translator=None, downloader=None, probe=None,
                          adapter_name=None, terms=None):
    """Run one local-model translation pass and return its outcome.

    Settings are resolved again here, from the environment as it is now, so a
    caller that patches ``PC2ANDROID_HOME`` after parsing still gets the right
    home. An injected ``downloader`` replaces the whole model chain.
    ``adapter_name`` only tags the report; callers hand in their adapter so the
    translation core itself never inspects the engine.
    """
    settings = hymt3_settings.resolve_settings(args, hymt3_settings.load_settings())
    sources = list(rows)
    if settings['limit']:
        sources = sources[:settings['limit']]
    sources_for_chain = hymt3_model_sources(settings['model_url'])
    if downloader is not None:
        model = Path(downloader(settings['model'], sources_for_chain))
    else:
        model = hymt3_settings.ensure_model_chain(settings['model'], sources_for_chain)
    # An explicit worker count (flag or config) is used as given; otherwise the
    # injected probe decides here, or the real server is measured in the catalog
    # stage once it is up.
    workers = settings['workers'] if settings.get('workers_explicit', True) else None
    if probe is not None:
        workers = hymt3_settings.autotune_workers(probe, workers or hymt3_settings.baseline_workers())
    identity = [
        f'language={settings["target_language"]}',
        f'pivot={settings.get("pivot_language") or ""}',
        f'model={settings["model"].name}',
        glossary_lib.CACHE_IDENTITY,
    ]
    cache = settings['cache'] or hymt3_cache_path(
        list(sources) + [f'{term_source}={term_target}' for term_source, term_target in (terms or [])]
        + identity)
    catalog, report = prepare_hymt3_catalog(
        source, args, rows=sources, translator=translator, model=model,
        workers=workers, cache=cache, target_language=settings['target_language'],
        server=settings['server'], model_url=settings['model_url'],
        adapter=adapter_name or (
            'rpgm' if detect_engine(Path(source)) in WEBVIEW_RPGM_ENGINES else 'qlie'),
        extra_terms=terms,
    )
    record_remediation(
        f'hymt3 run: model={model.name} workers={workers} '
        f'target_language={settings["target_language"]} entries={report["entries"]}'
    )
    return {
        'translations': catalog.exact_map(),
        'cache': cache,
        'workers': workers,
        'target_language': settings['target_language'],
        'model': model,
        'report': report,
    }


def localize_webview_assets(assets, args, info=None):
    """Translate staged RPG Maker WebView assets in place.

    The staged copy is the only thing written; the game directory stays byte
    identical. The route comes from ``plan_localization``, so the dry-run report
    and the real run agree; extraction and write-back are the RPGM adapter's
    job, so this function only orchestrates the engine-neutral catalog.
    """
    assets = Path(assets)
    engine = (info or {}).get('engine')
    if engine is None:
        source = Path(getattr(args, 'source', assets))
        requested_engine = getattr(args, 'engine', 'auto')
        engine = detect_engine(source) if requested_engine == 'auto' else requested_engine
    source = Path(getattr(args, 'source', assets))
    report = {
        'engine': engine,
        'route': 'none',
        'workbook': None,
        'localization': None,
        'font': None,
        'translated_text': '',
    }
    adapter = localization_adapters.adapter_for(
        engine, willplus=willplus_layout(game_root(source)),
        krkr=krkr_layout(game_root(source)))
    if adapter is None or getattr(args, 'localization_source', None) == 'none':
        return report
    plan = (info or {}).get('plan') or plan_localization(source, args)
    route = plan['route']
    if route == 'none':
        return report
    # The staged copy is the write target: extracting it fails by name before
    # any model work when the data directory is missing.
    table = adapter.extract(assets)
    if route == 'workbook':
        shipped = plan.get('translations') or {}
        # An empty target means "not translated yet" (the exported template
        # shape); it must never blank the staged text.
        skipped = sum(1 for target in shipped.values() if not target or not target.strip())
        if skipped:
            record_remediation(f'workbook blank translations skipped: {skipped}')
        _fill_table(table, plan)
        source_path = (plan.get('workbook') or {}).get('path') \
            or (plan.get('table_source') or {}).get('path')
        report['route'] = 'workbook'
        report['workbook'] = {'path': source_path, 'entries': table.filled_count()}
    else:
        # An explicit model run re-translates every row, so provided targets
        # are replaced rather than merely filling gaps.
        rows = table.rows()
        if rows:
            result = run_hymt3_translation(source, rows, args, adapter_name=adapter.name,
                                           terms=plan.get('terms'))
            table.fill_by_source(result['translations'], overwrite=True)
        report['route'] = 'hymt3'
    _guard_localization_table(table, adapter.name)
    report['localization'] = adapter.apply(assets, table)
    report['translated_text'] = '\n'.join(table.targets())
    dump_translation_table(table, args)
    if report['route'] == 'hymt3':
        # The model route closes the glyph gap itself; the workbook route leaves
        # it to the pipeline.
        report['font'] = adapter.post_apply(assets, table)
    return report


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


def install_malie_override(game_root, override_path):
    """Place the Malie ``*-loc.pack`` override inside the staged game root.

    The adapter writes its LIBP archive under the staged root it is handed; a
    pack produced elsewhere is copied in under the same name. The staged
    product is the plaintext LIBP archive the CrySirror reader mounts with
    priority over the original ``data*.dat`` archives.
    """
    root = Path(game_root)
    source = Path(override_path)
    if not root.is_dir():
        raise RuntimeError(f'Malie staged game root is not a directory: {root}')
    if not source.is_file():
        raise RuntimeError(f'Malie override pack is not a file: {source}')
    if not source.name.endswith('-loc.pack'):
        raise RuntimeError(f'Malie override pack name lacks the -loc.pack suffix: {source.name}')
    payload = source.read_bytes()
    if not payload:
        raise RuntimeError(f'Malie override pack is empty: {source.name}')
    if payload[:4] != b'LIBP':
        raise RuntimeError(
            f'Malie override pack is not a plaintext LIBP archive: '
            f'{source.name} (magic {payload[:4]!r})'
        )
    target = root / source.name
    if source.resolve() != target.resolve():
        if target.exists() and target.read_bytes() != payload:
            raise RuntimeError(
                f'Malie override install conflict: {target} already exists in the staged game root'
            )
        shutil.copy2(source, target)
    if not target.is_file() or target.read_bytes() != payload:
        raise RuntimeError(f'Malie override pack changed after installation: {target}')
    return target


def install_siglus_override(source_root, destination, override_path):
    """Place the Siglus ``Scene-loc.pck`` next to the staged ``Scene.pck``.

    The original ``Scene.pck`` stays byte-identical to the source copy; the
    staged override sits beside it (root layout or the legacy ``Data/``
    layout), which is where the CrySirror reader resolves it first.
    """
    source_root = Path(source_root)
    destination = Path(destination)
    scene_pack = None
    for candidate in (destination / 'Scene.pck', destination / 'Data' / 'Scene.pck'):
        if candidate.is_file():
            scene_pack = candidate
            break
    if scene_pack is None:
        raise RuntimeError(
            f'Siglus runtime override needs Scene.pck in the staged game root: {destination}'
        )
    relative = scene_pack.relative_to(destination)
    original = source_root / relative
    if not original.is_file():
        raise RuntimeError(
            f'Siglus original Scene.pck is missing from the source root: {original}')
    if sha256(scene_pack) != sha256(original):
        raise RuntimeError(
            f'Siglus localization rewrote the original {relative.as_posix()} in the staged copy')
    target = scene_pack.parent / 'Scene-loc.pck'
    override = Path(override_path)
    if not override.is_file():
        raise RuntimeError(f'Siglus override pack is not a file: {override}')
    if override.resolve() != target.resolve():
        shutil.copy2(override, target)
    if not target.is_file() or target.stat().st_size == 0:
        raise RuntimeError(f'Siglus override pack is missing or empty: {target}')
    return target


def is_iv50_avi(path):
    path = Path(path)
    try:
        with path.open('rb') as handle:
            head = handle.read(65536)
    except OSError:
        return False
    if len(head) < 12 or head[:4] != b'RIFF' or head[8:12] != b'AVI ':
        return False

    def scan_strl(buf, off, end):
        is_video = False
        while off + 8 <= end:
            tag = buf[off:off + 4]
            size = struct.unpack_from('<I', buf, off + 4)[0]
            body_start = off + 8
            body_end = min(end, body_start + size)
            if tag == b'strh' and body_end - body_start >= 8:
                fcc_type = buf[body_start:body_start + 4]
                fcc_handler = buf[body_start + 4:body_start + 8]
                is_video = (fcc_type == b'vids')
                if is_video and fcc_handler.lower() == b'iv50':
                    return True
            elif tag == b'strf' and is_video and body_end - body_start >= 20:
                bi_compression = buf[body_start + 16:body_start + 20]
                if bi_compression.lower() == b'iv50':
                    return True
            off = body_start + size + (size & 1)
        return False

    off = 12
    end = len(head)
    while off + 8 <= end:
        tag = head[off:off + 4]
        size = struct.unpack_from('<I', head, off + 4)[0]
        body_start = off + 8
        if tag == b'LIST' and body_start + 4 <= end:
            form = head[body_start:body_start + 4]
            if form == b'hdrl':
                sub_off = body_start + 4
                sub_end = min(end, body_start + size)
                while sub_off + 8 <= sub_end:
                    sub_tag = head[sub_off:sub_off + 4]
                    sub_size = struct.unpack_from('<I', head, sub_off + 4)[0]
                    sub_body = sub_off + 8
                    if sub_tag == b'LIST' and sub_body + 4 <= sub_end:
                        if head[sub_body:sub_body + 4] == b'strl':
                            if scan_strl(head, sub_body + 4, min(sub_end, sub_body + sub_size)):
                                return True
                    sub_off = sub_body + sub_size + (sub_size & 1)
                return False
            if form == b'movi':
                return False
        off = body_start + size + (size & 1)
    return False


def transcode_aoi_iv50_movies(destination, *, ffmpeg_bin=None):
    destination = Path(destination)
    iv50_files = [
        path for path in sorted(destination.rglob('*'))
        if path.is_file() and path.suffix.lower() == '.avi' and is_iv50_avi(path)
    ]
    if not iv50_files:
        return []
    resolved_ffmpeg = str(ffmpeg_bin) if ffmpeg_bin else shutil.which('ffmpeg')
    if not resolved_ffmpeg:
        names = ', '.join(path.relative_to(destination).as_posix() for path in iv50_files)
        raise RuntimeError(
            f'Aoi/AGS Indeo 5 (iv50) movies require ffmpeg (libtheora/libvorbis) to transcode '
            f'for CrySirror playback, but ffmpeg was not found on PATH: {names}'
        )
    transcoded = []
    for avi_path in iv50_files:
        ogv_path = avi_path.with_suffix('.ogv')
        tmp_path = avi_path.with_name(f'.{avi_path.stem}.transcode.ogv.tmp')
        cmd = [
            resolved_ffmpeg, '-nostdin', '-y',
            '-i', str(avi_path),
            '-c:v', 'libtheora', '-q:v', '7',
            '-c:a', 'libvorbis', '-q:a', '5',
            '-f', 'ogg', str(tmp_path),
        ]
        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            tmp_path.unlink(missing_ok=True)
            detail = (result.stderr or result.stdout or '').strip()[-400:]
            raise RuntimeError(
                f'ffmpeg failed to transcode Indeo 5 movie {avi_path.name} '
                f'(exit {result.returncode}): {detail}'
            )
        header = b''
        if tmp_path.is_file():
            with tmp_path.open('rb') as handle:
                header = handle.read(4)
        if not tmp_path.is_file() or tmp_path.stat().st_size == 0 or header != b'OggS':
            tmp_path.unlink(missing_ok=True)
            raise RuntimeError(
                f'ffmpeg produced invalid Ogg/Theora output for {avi_path.name} '
                f'(missing OggS magic or empty file)'
            )
        os.replace(tmp_path, ogv_path)
        avi_path.unlink()
        rel_avi = avi_path.relative_to(destination).as_posix()
        rel_ogv = ogv_path.relative_to(destination).as_posix()
        record_remediation(f'transcoded Aoi Indeo 5 movie {rel_avi} -> {rel_ogv} (Ogg/Theora+Vorbis)')
        transcoded.append(rel_ogv)
    return transcoded


def stage_crysirror_game(source, destination, args=None, *, localize=True, plan=None):
    source = Path(source).resolve()
    destination = Path(destination)
    shutil.copytree(
        source, destination, dirs_exist_ok=True,
        copy_function=shutil.copy2,
        ignore=shutil.ignore_patterns(*CRYSIRROR_IGNORE)
    )
    if crysirror_signature(destination) == 'Aoi/AGS':
        transcode_aoi_iv50_movies(destination)
    selected, base, reason = select_crysirror_executable(source)
    is_qlie = (
        (destination / 'GameData').is_dir()
        and any((destination / 'GameData').glob('data*.pack'))
    )
    is_willplus = willplus_layout(destination)
    is_krkr = krkr_layout(destination)
    table = None
    catalog = None
    hymt3_report = None
    requested_engine = getattr(args, 'localization_engine', None) if args is not None else None
    if not localize:
        requested_source = 'none'
    else:
        requested_source = getattr(args, 'localization_source', 'auto') if args is not None else 'auto'
    if is_qlie and requested_engine:
        raise ValueError(
            '--localization-engine only applies to non-QLIE games; '
            'this game ships GameData/data*.pack and takes the QLIE pack route'
        )
    adapter = localization_adapters.adapter_for(
        'crysirror', qlie=is_qlie, willplus=is_willplus, krkr=is_krkr,
        localization_engine=requested_engine)
    if requested_source != 'none' and adapter is not None:
        if plan is None:
            planning_args = args if args is not None else argparse.Namespace(
                localization_source='auto', localization_engine=requested_engine)
            executable = source / base.name if base is not None else None
            plan = plan_localization(source, planning_args, executable)
        route = plan['route']
        if adapter.can_extract:
            table = plan.get('table')
            if table is None:
                table = adapter.extract(source)
            if route == 'hymt3' and table.rows():
                # The one orchestration entry: config model/cache/server/workers
                # are honoured here exactly as on the RPG Maker route.
                result = run_hymt3_translation(source, table.rows(), args,
                                               adapter_name=adapter.name, terms=plan.get('terms'))
                table.fill_by_source(result['translations'], overwrite=True)
                hymt3_report = result['report']
        elif route == 'hymt3':
            raise LocalizationEngineError(
                '--localization-source hymt3 requires an engine with text extraction')
        elif route == 'workbook':
            cleaned_map, ctrl_rejected = localization_table.sanitize_mapping_targets(
                plan['translations'], engine=f'{adapter.name} workbook')
            if ctrl_rejected:
                REMEDIATION.append(
                    f'{adapter.name} workbook control-char gate rejected {ctrl_rejected} target(s) '
                    'carrying forbidden control chars or corrupted structure'
                )
            catalog = LocalizationCatalog.from_exact_map(
                cleaned_map, adapter.name,
                source_name=Path(plan['workbook']['path']).name)
    if table is not None:
        _guard_localization_table(table, adapter.name)
    if (table is not None and route == 'workbook' and adapter.name == 'qlie'
            and table.filled_count() == 0):
        raise RuntimeError(
            'QLIE localization matched no catalog text in the game scripts; '
            'check that the translation workbook belongs to this game')
    localized = (table.filled_count() > 0) if table is not None else bool(catalog and catalog.units)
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
        localization = adapter.apply(destination, table if table is not None else catalog, executable)
        dump_translation_table(table, args)
        if adapter.name == 'qlie':
            translations = localization['matched_sources']
            record_remediation(
                f'wrote {localization["changed_scripts"]} localized script files into '
                f'{localization["pack"]} ({localization["pack_bytes"]} bytes)'
            )
        elif adapter.name == 'willplus':
            translations = localization['replaced']
            record_remediation(
                f'wrote {localization["scripts"]} localized WS2 scripts across '
                f'{localization["arcs"]} Pulltop ARC files '
                f'({localization["tunnel_characters"]} SJIS tunnel characters)'
            )
        elif adapter.name == 'krkr' and 'replaced' in localization:
            translations = localization['replaced']
            record_remediation(
                f'wrote {localization["scripts"]} localized KAG scripts into '
                f'{localization["archives"]} XP3 archive(s)'
            )
        else:
            translations = localization.get('matched_sources', localization.get('matched', 0))
            override_name = Path(localization['override_path']).name
            if adapter.name == 'reallive':
                installed = install_reallive_override(destination, localization['override_path'])
                record_remediation(
                    f'prepared reallive override pack {override_name} '
                    f'({translations} translated catalog sources) and installed '
                    f'{len(installed)} loose scenes into the staged game root '
                    f'(boot scans SEENnnnn.TXT there)'
                )
            elif adapter.name == 'malie':
                installed_pack = install_malie_override(destination, localization['override_path'])
                record_remediation(
                    f'prepared malie override pack {override_name} '
                    f'({translations} translated catalog sources) and installed '
                    f'{installed_pack.name} as the staged game root runtime '
                    f'override pack (*-loc.pack)'
                )
            elif adapter.name == 'siglus':
                installed_pack = install_siglus_override(
                    source, destination, localization['override_path'])
                record_remediation(
                    f'prepared siglus override pack {override_name} '
                    f'({translations} translated catalog sources) and installed '
                    f'{installed_pack.name} beside the staged Scene.pck '
                    f'(runtime override Scene-loc.pck)'
                )
            else:
                record_remediation(
                    f'prepared {adapter.name} override pack {override_name} '
                    f'({translations} translated catalog sources); '
                    f'runtime override table sits in the staged game root '
                    f'(host Options.translation)'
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
    census_root = None
    explicit_census_source = getattr(args, 'crysirror_source', None) if args is not None else None
    census_candidates = (
        Path(explicit_census_source).expanduser() if explicit_census_source else None,
        Path(os.environ['CRYSIRROR_SOURCE']).expanduser()
        if os.environ.get('CRYSIRROR_SOURCE') else None,
        TOOLCHAIN_HOME / 'crysirror',
        Path(__file__).resolve().parents[3].parent / 'crysirror',
    )
    for candidate in census_candidates:
        if candidate is not None and (candidate.resolve() / 'crates').is_dir():
            census_root = candidate.resolve()
            break
    census_engines = {}
    census_unadjudicated = 0
    census_errors = []
    if census_root is not None:
        for engine in CRYSIRROR_CENSUS_ENGINES:
            report = open_census.scan_engine(census_root, engine)
            count = open_census.unadjudicated(report)
            census_engines[engine] = {
                'ledger': report.get('ledger', ''),
                'counts': dict(report.get('counts') or {}),
                'total': report.get('total', 0),
                'unadjudicated': count,
                'errors': list(report.get('errors') or ()),
            }
            census_unadjudicated += count
            census_errors.extend(report.get('errors') or ())
    else:
        census_errors.append('crysirror source root not found for open-census scan')
    census_status = (
        'passed' if census_root is not None and census_unadjudicated == 0 and not census_errors
        else 'failed'
    )
    if census_root is None:
        census_note = 'unadjudicated=unverified;single-layer;crysirror-source-missing'
    else:
        census_note = f'unadjudicated={census_unadjudicated};single-layer'
        if census_errors:
            rejected = str(census_errors[0]).replace('\t', ' ').replace('\n', ' ')
            census_note += f';errors={rejected[:120]}'
    open_census_report = {
        'root': str(census_root) if census_root is not None else '',
        'engines': census_engines,
        'unadjudicated': census_unadjudicated if census_root is not None else None,
        'errors': census_errors,
        'status': census_status,
        'row': '\t'.join((OPEN_CENSUS_ROW, 'gate', 'scan', '0', census_status, census_note)),
    }
    return {
        'selected': selected.name if selected else None,
        'base': base.name if base else None,
        'reason': reason,
        'save_directory': save_directory,
        'save_files': len(save_files),
        'translations': translations,
        'localization': localization,
        'open_census': open_census_report,
    }


def write_game_asset_zip(staged, destination):
    """Pack the staged game as a stored zip the APK host reads in place.

    Stored members keep random access to the game's own large packs; the
    Gradle host marks the outer `zip` entry no-compress for the same reason.
    Timestamps are fixed so identical trees produce identical archives.
    """
    destination.parent.mkdir(parents=True, exist_ok=True)
    temporary = destination.with_name(destination.name + '.tmp')
    with zipfile.ZipFile(temporary, 'w', compression=zipfile.ZIP_STORED, allowZip64=True) as archive:
        staged = Path(staged)
        for path in sorted(p for p in staged.rglob('*') if p.is_file()):
            relative = path.relative_to(staged).as_posix()
            info = zipfile.ZipInfo(relative, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_STORED
            info.external_attr = 0o644 << 16
            with path.open('rb') as source, archive.open(info, 'w') as target:
                shutil.copyfileobj(source, target, 1024 * 1024)
    os.replace(temporary, destination)
    return destination


CRYSIRROR_ASSET_PAK = 'game.pak'
CRYSIRROR_PAK_MAGIC = b'PC2APAK1'
CRYSIRROR_PAK_VERSION = 1
CRYSIRROR_PAK_NAME_LIMIT = 0xFFFF

CRYSIRROR_APK_SIZE_LIMIT = 4_290_000_000
CRYSIRROR_ASSET_PACK_THRESHOLD = 3 * 1024 ** 3

_THRESHOLD_FROM_ENVIRONMENT = object()


def crysirror_asset_pack_threshold(environ=None):
    """Asset byte threshold; None disables packing ('off'/0 keep the plain tree)."""
    environ = os.environ if environ is None else environ
    raw = environ.get('PC2A_ASSET_PACK_THRESHOLD')
    if raw is None or not str(raw).strip():
        return CRYSIRROR_ASSET_PACK_THRESHOLD
    text = str(raw).strip().lower()
    if text in ('off', 'none', 'disabled', '0'):
        return None
    try:
        value = int(text)
    except ValueError as error:
        raise RuntimeError(
            f'PC2A_ASSET_PACK_THRESHOLD must be a byte count or "off": {raw!r}') from error
    if value <= 0:
        return None
    return value


def crysirror_zstandard_module():
    """The python zstandard module, or None so the packer can fall back to the CLI."""
    try:
        import zstandard
    except ImportError:
        return None
    return zstandard


def crysirror_pak_entries(game_dir):
    """Files to pack in header order: sorted POSIX paths, minus the loose build marker."""
    game_dir = Path(game_dir)
    entries = []
    for path in sorted((item for item in game_dir.rglob('*') if item.is_file()),
                       key=lambda item: item.relative_to(game_dir).as_posix()):
        relative = path.relative_to(game_dir).as_posix()
        if relative == CRYSIRROR_BUILD_MARKER:
            continue
        entries.append((relative, path))
    return entries


def crysirror_pak_name(relative):
    """u16-prefixed UTF-8 name bytes; rejects anything the Android reader could misread."""
    try:
        encoded = relative.encode('utf-8')
    except UnicodeEncodeError as error:
        raise RuntimeError(f'asset pak entry name is not valid UTF-8: {relative!r}') from error
    if not encoded or len(encoded) > CRYSIRROR_PAK_NAME_LIMIT:
        raise RuntimeError(
            f'asset pak entry name is empty or over {CRYSIRROR_PAK_NAME_LIMIT} bytes: '
            f'{relative!r}')
    if '\x00' in relative or '\\' in relative:
        raise RuntimeError(f'asset pak entry name contains NUL or backslash: {relative!r}')
    if any(part in ('', '.', '..') for part in relative.split('/')):
        raise RuntimeError(f'asset pak entry name is not a relative POSIX path: {relative!r}')
    return encoded


def copy_crysirror_asset(path, sink, size, relative):
    copied = 0
    with open(path, 'rb') as source:
        while True:
            chunk = source.read(1024 * 1024)
            if not chunk:
                break
            sink.write(chunk)
            copied += len(chunk)
    if copied != size:
        raise RuntimeError(
            f'asset changed while packing: {relative} ({copied} bytes, header says {size})')


def write_crysirror_asset_pak(entries, pak_path, level=10):
    """Header `PC2APAK1` (little-endian), then one zstd stream over the entries in order."""
    pak_path = Path(pak_path)
    names = [crysirror_pak_name(relative) for relative, _ in entries]
    sizes = [path.stat().st_size for _, path in entries]
    temporary = pak_path.with_name(pak_path.name + '.tmp')
    temporary.unlink(missing_ok=True)
    try:
        with open(temporary, 'wb') as handle:
            handle.write(CRYSIRROR_PAK_MAGIC)
            handle.write(struct.pack('<II', CRYSIRROR_PAK_VERSION, len(entries)))
            for name, size in zip(names, sizes):
                handle.write(struct.pack('<H', len(name)))
                handle.write(name)
                handle.write(struct.pack('<Q', size))
            zstandard = crysirror_zstandard_module()
            if zstandard is not None:
                compressor = zstandard.ZstdCompressor(level=level)
                with compressor.stream_writer(handle, closefd=False) as stream:
                    for (relative, path), size in zip(entries, sizes):
                        copy_crysirror_asset(path, stream, size, relative)
            else:
                executable = shutil.which('zstd')
                if executable is None:
                    raise RuntimeError(
                        'CrySirror asset pak needs zstd: install python zstandard or zstd CLI '
                        '(PC2A_ASSET_PACK_THRESHOLD=off keeps the plain asset tree instead, '
                        f'but an APK over {CRYSIRROR_APK_SIZE_LIMIT} bytes still fails)')
                # The CLI inherits the pak descriptor, so the shared file offset keeps
                # its stream right behind the header; flush first so the offset is real.
                handle.flush()
                process = subprocess.Popen(
                    [executable, '-q', '-T0', '-3', '-c'],
                    stdin=subprocess.PIPE, stdout=handle)
                failure = None
                try:
                    for (relative, path), size in zip(entries, sizes):
                        copy_crysirror_asset(path, process.stdin, size, relative)
                except OSError as error:
                    failure = error
                finally:
                    try:
                        process.stdin.close()
                    except OSError:
                        pass
                    code = process.wait()
                if failure is not None or code != 0:
                    raise RuntimeError(
                        f'zstd CLI failed while packing assets (exit {code}): {executable}'
                    ) from failure
        os.replace(temporary, pak_path)
    except BaseException:
        temporary.unlink(missing_ok=True)
        raise
    return {'bytes': sum(sizes), 'entries': len(entries), 'pak_bytes': pak_path.stat().st_size}


def pack_crysirror_assets(game_dir, pak_path=None, threshold=_THRESHOLD_FROM_ENVIRONMENT):
    """Replace an oversized asset tree with assets/game.pak, keeping the build marker loose."""
    game_dir = Path(game_dir)
    pak_path = Path(pak_path) if pak_path is not None else game_dir.parent / CRYSIRROR_ASSET_PAK
    if threshold is _THRESHOLD_FROM_ENVIRONMENT:
        threshold = crysirror_asset_pack_threshold()
    entries = crysirror_pak_entries(game_dir)
    total = sum(path.stat().st_size for _, path in entries)
    report = {'packed': False, 'bytes': total, 'entries': len(entries), 'pak_bytes': 0}
    if not entries:
        report['reason'] = 'empty-tree'
        return report
    if threshold is None:
        report['reason'] = 'disabled'
        return report
    if total <= threshold:
        report['reason'] = 'below-threshold'
        return report
    written = write_crysirror_asset_pak(entries, pak_path)
    for _, path in entries:
        path.unlink()
    for directory in sorted((item for item in game_dir.rglob('*') if item.is_dir()),
                            key=lambda item: len(item.parts), reverse=True):
        try:
            directory.rmdir()
        except OSError:
            pass
    report.update(written, packed=True, reason='packed')
    return report


def prepare_crysirror_project(args, toolchain, workdir, jni, plan=None):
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
    input_mode = getattr(args, 'input_mode', 'auto')
    profile = getattr(args, 'input_profile', None) or analyze_crysirror_input_profile(args.source, mode=input_mode)
    args.input_profile = profile
    (assets / 'input-profile.json').write_text(
        json.dumps(profile, ensure_ascii=False, indent=2), encoding='utf-8')
    staged = stage_crysirror_game(args.source, game_assets, args, plan=plan)
    (Path(args.out) / 'open-census.tsv').write_text(
        'step\tplane\taction\tdelta\tstatus\tnote\n' + staged['open_census']['row'] + '\n',
        encoding='utf-8')
    preprocessed = resource_preprocess.preprocess_assets(
        game_assets, report_path=Path(args.out) / 'assets.preprocess.tsv')
    record_remediation(resource_preprocess.describe(preprocessed))
    packed = pack_crysirror_assets(game_assets, assets / CRYSIRROR_ASSET_PAK)
    if packed['packed']:
        record_remediation(
            f'packed {packed["entries"]} game assets ({packed["bytes"]} bytes) into '
            f'{CRYSIRROR_ASSET_PAK} ({packed["pak_bytes"]} bytes)')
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


def enforce_crysirror_apk_size(apk, limit=CRYSIRROR_APK_SIZE_LIMIT):
    """zip32 hard gate: anything above the limit cannot be installed or shared safely."""
    size = Path(apk).stat().st_size
    if size > limit:
        raise RuntimeError(
            f'CrySirror APK is {size} bytes, over the {limit:,} byte (4,096MiB zip32) limit: '
            'the asset pack did not trigger or the game assets are still too large; set '
            'PC2A_ASSET_PACK_THRESHOLD below the staged asset bytes so assets/game.pak is '
            'written, or shrink the game assets')
    return size


def verify_crysirror_apk(args, apk, abi):
    enforce_crysirror_apk_size(apk)
    verify(args, apk)
    with zipfile.ZipFile(apk) as archive:
        names = set(archive.namelist())
        for library in ('libcrysirror_mobile.so', 'libc++_shared.so'):
            if f'lib/{abi}/{library}' not in names:
                raise RuntimeError(f'CrySirror APK is missing lib/{abi}/{library}')
        if (not any(name.startswith('assets/game/') for name in names)
                and f'assets/{CRYSIRROR_ASSET_PAK}' not in names):
            raise RuntimeError('CrySirror APK is missing bundled game data')
        if 'assets/input-profile.json' not in names:
            raise RuntimeError('CrySirror APK is missing assets/input-profile.json')
        try:
            profile_doc = json.loads(archive.read('assets/input-profile.json').decode('utf-8'))
        except (UnicodeDecodeError, ValueError) as error:
            raise RuntimeError(f'CrySirror APK has invalid assets/input-profile.json: {error}') from error
        if (not isinstance(profile_doc, dict)
                or profile_doc.get('class') not in ('touch', 'rich')
                or not isinstance(profile_doc.get('pad'), dict)):
            raise RuntimeError('CrySirror APK assets/input-profile.json is missing class or pad config')
        for notice in ('CRYIRROR-SOURCE.txt', 'CRYIRROR-DEPENDENCIES.txt', 'CrySirror-MPL-2.0.txt'):
            if f'assets/licenses/{notice}' not in names:
                raise RuntimeError(f'CrySirror APK is missing license notice: {notice}')


def crysirror_plan_executable(source):
    """Original main executable used as QLIE key material during planning."""
    _, base, _ = select_crysirror_executable(source)
    return Path(source) / base.name if base is not None else None


def crysirror_toolchain_fingerprint(toolchain):
    """Digest of the patched CrySirror sources, so code changes force a rebuild."""
    base = Path(toolchain['source'])
    digest = hashlib.sha256()
    digest.update(
        pipeline_state.tree_fingerprint(base / 'crates', exclude={'target'}).encode('ascii'))
    for name in ('Cargo.toml', 'Cargo.lock'):
        path = base / name
        if path.is_file():
            stat = path.stat()
            digest.update(f'{name}:{stat.st_size}:{stat.st_mtime_ns}'.encode('ascii'))
    digest.update(str(toolchain.get('rust_toolchain')).encode('utf-8'))
    return digest.hexdigest()


def run_crysirror_pipeline(args):
    if not args.source.is_dir():
        raise RuntimeError(f'Source directory not found: {args.source}')
    abi = getattr(args, 'crysirror_abi', 'arm64-v8a')
    input_mode = getattr(args, 'input_mode', 'auto')
    profile = getattr(args, 'input_profile', None) or analyze_crysirror_input_profile(
        args.source, mode=input_mode)
    args.input_profile = profile
    print(json.dumps({
        'source': str(args.source), 'engine': 'crysirror', 'name': args.name,
        'application_id': args.application_id, 'abi': abi,
        'input_mode': input_mode,
        'input_profile': {
            'class': profile['class'],
            'crysirror_engine': profile['crysirror_engine'],
            'pad': profile['pad'],
        },
    }, ensure_ascii=False, indent=2))
    studio_event('build', engine='crysirror')
    args.out.mkdir(parents=True, exist_ok=True)
    workdir = args.out / '.crysirror-work'
    if args.dry_run:
        shutil.rmtree(workdir, ignore_errors=True)
        workdir.mkdir(parents=True, exist_ok=True)
        stage = workdir / 'game'
        plan = plan_localization(args.source, args, crysirror_plan_executable(args.source))
        stage_crysirror_game(
            args.source, stage, args,
            localize=not gate_dry_run_localization(args, plan),
            plan=plan,
        )
        (workdir / 'input-profile.json').write_text(
            json.dumps(profile, ensure_ascii=False, indent=2), encoding='utf-8')
        print(f'Dry run complete. Staged CrySirror game: {stage}')
        return
    options = pipeline_state.options_fingerprint(
        args, {
            'abi': abi,
            'asset_pack_threshold': crysirror_asset_pack_threshold(),
            'input_mode': input_mode,
            'input_profile_pad': profile['pad'],
        })
    state = pipeline_state.PipelineState.open(
        args.out, args.source, options, fresh=getattr(args, 'fresh', False))
    if workdir.exists() and not state.resumed:
        shutil.rmtree(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    skip_native = getattr(args, 'crysirror_skip_native', False)
    order = ('project', 'apk') if skip_native else ('native', 'project', 'apk')
    project = workdir / 'crysirror-android'
    project_artifacts = [
        project / 'local.properties',
        project / 'app/src/main/assets/input-profile.json',
        project / 'app/src/main/assets/game' / CRYSIRROR_BUILD_MARKER,
    ]
    # A recorded project lets the fingerprint check decide below; anything else
    # runs the plan gate before toolchain work, as the dry run does.
    plan = None
    if not (state.resumed and all(path.exists() for path in project_artifacts)):
        plan = plan_localization(args.source, args, crysirror_plan_executable(args.source))
    toolchain = ensure_crysirror_toolchain(args)
    stage_fingerprint = f'{options}:{crysirror_toolchain_fingerprint(toolchain)}'
    jni = workdir / 'jniLibs'
    native_artifacts = [
        jni / abi / 'libcrysirror_mobile.so',
        jni / abi / 'libc++_shared.so',
    ]
    if skip_native:
        for library in native_artifacts:
            if not library.is_file():
                raise RuntimeError(f'Prebuilt CrySirror native library missing: {library}')
    elif state.can_skip(order, 'native', stage_fingerprint, native_artifacts):
        print('[checkpoint] native: reusing native libraries', flush=True)
    else:
        jni = build_crysirror_native(args, toolchain, workdir, abi)
        state.complete(order, 'native', stage_fingerprint, native_artifacts)
    if state.can_skip(order, 'project', stage_fingerprint, project_artifacts):
        print('[checkpoint] project: reusing the staged project', flush=True)
    else:
        if plan is None:
            plan = plan_localization(args.source, args, crysirror_plan_executable(args.source))
        project = prepare_crysirror_project(args, toolchain, workdir, jni, plan)
        state.complete(order, 'project', stage_fingerprint, project_artifacts)
    apk = project / 'app/build/outputs/apk/debug/app-debug.apk'
    if state.can_skip(order, 'apk', stage_fingerprint, [apk]):
        print('[checkpoint] apk: reusing the built APK', flush=True)
    else:
        apk = build_crysirror_apk(args, project, toolchain['gradle'])
        state.complete(order, 'apk', stage_fingerprint, [apk])
    verify_crysirror_apk(args, apk, abi)
    final = args.out / f'{args.name}-CrySirror.apk'
    temporary = final.with_name(final.name + '.tmp')
    temporary.unlink(missing_ok=True)
    shutil.copy2(apk, temporary)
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
        state.discard()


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
    preflight_mode = webview_preflight.select_webview_preflight_mode(engine)
    source = getattr(args, 'source', None)
    if source is not None and Path(source).expanduser().is_dir():
        _ensure_no_webview_native_addons(source, engine)
    if assets is not None and Path(assets).is_dir():
        _ensure_no_webview_native_addons(assets, engine)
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
            if preflight_mode == 'generic':
                session.wait_for(GENERIC_EXPRESSION, lambda state: state['ready'] == 'complete', timeout=60)
                electron_start = assets / 'electron-start.js'
                if engine == 'electron' and electron_start.is_file():
                    session.evaluate(electron_start.read_text(encoding='utf-8'))
                mode = f'{engine}-generic'
                title, current, save, failures = run_generic_preflight(session, report_dir)
                scope = (
                    f'{engine} packaged startup, DOM and localStorage; '
                    'gameplay is not scripted; Android WebView and device GPU require device validation'
                )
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


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description='Package HTML5 / RPG Maker MV/MZ / Electron / supported VN / Godot games into a single Android APK.',
        epilog='One command: python3 pc2android.py /path/to/game'
    )
    parser.add_argument('--source', required=False, type=Path, default=None, help='Game folder or data_Win/www folder')
    parser.add_argument('--list-engines', action='store_true', help='Print authoritative engine support tiers (Tier 1/2/3 and L0) and exit')
    parser.add_argument('--tier', default=None, help='Filter --list-engines output by tier (Tier 1, Tier 2, Tier 3 or L0)')
    parser.add_argument('--json', dest='json_output', action='store_true', help='Emit machine-readable JSON for --list-engines')
    parser.add_argument('--name', default=None, help='Display name used for APK filename and Android label (derived from the game when omitted)')
    parser.add_argument('--application-id', default=None, help='Android package id, e.g. com.example.game (derived from the name when omitted)')
    parser.add_argument('--out', type=Path, default=Path('.'), help='Output directory (default: current directory)')
    parser.add_argument('--engine', choices=['auto', 'rmmz', 'rmmv', 'nwjs', 'electron', 'crysirror', 'godot', 'rgss1', 'rgss2', 'rgss3'], default='auto')
    parser.add_argument('--rgss3-fork', type=Path, help='mkxp-z Android fork checkout (default: RGSS3_FORK_ROOT or ~/.pc2android/mkxp-z-android-reworked)')
    parser.add_argument('--rgss3-abi', default='arm64-v8a', help='ABIs packaged into the rgss3 preset APK (comma separated)')
    parser.add_argument('--dry-run', action='store_true', help='Only detect and stage files, do not build APK')
    parser.add_argument('--preflight', action='store_true', help='Validate packaged scenes and saves in headless Chromium')
    parser.add_argument('--browser', type=Path, help='Chrome or Chromium executable used by --preflight')
    parser.add_argument('--keep-work', action='store_true', help='Keep the generated Android project')
    parser.add_argument('--fresh', action='store_true',
                        help='Ignore stage checkpoints and rebuild everything')
    parser.add_argument('--cheat', action='store_true', help='价格/经验作弊（RPG Maker 数据 + HTML5 GameData）')
    parser.add_argument(
        '--input-mode', choices=list(crysirror_pad.INPUT_MODES), default='auto',
        help='Virtual keypad policy: auto=detect touch vs rich per game, touch=start hidden '
             '(expandable via KEY handle on CrySirror), rich=show detected/required keys, '
             'full=show all 12 CrySirror keys, none=disable on-screen keypad and KEY handle'
    )
    parser.add_argument('--sdk', type=Path, help='Android SDK root (default: ANDROID_HOME or ~/Library/Android/sdk)')
    parser.add_argument('--java-home', type=Path, help='JDK 17+ home (default: JAVA_HOME or /usr/libexec/java_home)')
    parser.add_argument('--gradle', type=Path, help='Gradle 8.14.5 executable (default: gradle on PATH)')
    parser.add_argument(
        '--localization-source', choices=['auto', 'none', 'workbook', 'hymt3'],
        default=None,
        help='Localization route: auto=use a shipped workbook and skip otherwise, none=never translate, '
             'workbook=require a workbook, hymt3=translate with the local model (default: auto, '
             'or the hymt3.localization_source value in ~/.pc2android/config.json)'
    )
    parser.add_argument(
        '--target-language', choices=['zh-Hans'], default=None,
        help='Target language of the local model translation (default: zh-Hans, '
             'or the hymt3.target_language value in ~/.pc2android/config.json)'
    )
    parser.add_argument('--export-workbook', type=Path, help='Write an empty translation workbook template and exit')
    parser.add_argument('--export-table', type=Path,
                        help='Write the standard localization table (TSV, empty targets) and exit')
    parser.add_argument('--localization-engine', choices=['krkr', 'reallive', 'malie', 'siglus', *localization_adapters.CRYSIRROR_TEXT_ENGINES], default=None, help='Localization adapter for non-QLIE games: builds the runtime translation override in the staged copy (RealLive loose SEENnnnn.TXT scenes, Malie *-loc.pack, Siglus Scene-loc.pck, KiriKiri/WillPlus rewrites, or the CrySirror runtime override table pc2android-l10n.tsv)')
    parser.add_argument('--hymt3-model', type=Path, default=None, help='Local Hy-MT3 GGUF model path (default: ~/.pc2android/hymt3)')
    parser.add_argument('--hymt3-server', help='Existing OpenAI-compatible Hy-MT3 server URL')
    parser.add_argument('--hymt3-workers', type=int, default=None, help='Concurrent Hy-MT3 requests (default: measured automatically)')
    parser.add_argument('--hymt3-limit', type=int, help='Translate only the first N workbook rows for testing')
    parser.add_argument('--hymt3-cache', type=Path, default=None, help='Resumable Hy-MT3 translation cache JSON')
    args = parser.parse_args(argv)
    if args.list_engines:
        if args.tier is not None:
            try:
                engine_tiers.list_engine_tiers(args.tier)
            except ValueError as error:
                parser.error(str(error))
        return args
    if args.source is None:
        parser.error('the following arguments are required: --source')
    args.source = args.source.expanduser().resolve()
    if args.name is None:
        args.name, _ = derive_identity(args.source.parent if args.source.is_file() else args.source)
        print(f'[identity] --name not given; derived {args.name!r}', file=sys.stderr, flush=True)
    args._explicit_application_id = args.application_id
    if args.application_id is None:
        args.application_id = _application_id_from_name(args.name)
        print(f'[identity] --application-id not given; derived {args.application_id}', file=sys.stderr, flush=True)
    args.out = args.out.expanduser().resolve()
    args.export_workbook = Path(args.export_workbook).expanduser().resolve() if args.export_workbook else None
    args.export_table = Path(args.export_table).expanduser().resolve() if args.export_table else None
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
    args.hymt3_model = Path(args.hymt3_model).expanduser().resolve() if args.hymt3_model else None
    args.hymt3_cache = Path(args.hymt3_cache).expanduser().resolve() if args.hymt3_cache else None
    if args.hymt3_workers is not None and not 1 <= args.hymt3_workers <= 64:
        parser.error('--hymt3-workers must be between 1 and 64')
    if args.hymt3_limit is not None and args.hymt3_limit <= 0:
        parser.error('--hymt3-limit must be positive')
    args.crysirror_source = Path(args.crysirror_source).expanduser().resolve() if args.crysirror_source else None
    args.crysirror_gradle = Path(args.crysirror_gradle).expanduser().resolve() if args.crysirror_gradle else None
    if args.dry_run and args.preflight:
        parser.error('--preflight cannot be combined with --dry-run')
    if args.preflight:
        args.browser = find_browser(args.browser)
    if not args.application_id or not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z][A-Za-z0-9_]*)+', args.application_id):
        parser.error('--application-id must be a valid Java package name')
    args._explicit_localization_source = args.localization_source
    args._explicit_target_language = args.target_language
    # Resolved once here for CLI feedback; every run re-resolves it against the
    # environment in force at that moment, so a patched home is honoured. The
    # resolved values are written back for direct readers; the raw flags stay
    # under _explicit_* so that re-resolve still sees the sentinel.
    args.hymt3_settings = hymt3_settings.resolve_settings(args, hymt3_settings.load_settings())
    args.localization_source = args.hymt3_settings['localization_source']
    args.target_language = args.hymt3_settings['target_language']
    if args.localization_engine and args.localization_source == 'hymt3':
        # The pack adapters have no extractor, so a model run cannot target
        # them; the CrySirror text engines extract and stay allowed.
        adapter = localization_adapters.adapter_for(
            'crysirror', localization_engine=args.localization_engine)
        if adapter is None or not adapter.can_extract:
            parser.error('--localization-engine cannot be combined with --localization-source hymt3')
    # A template export reads the game and exits; it needs no toolchain.
    if not args.dry_run and not args.export_workbook and not args.export_table:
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
# The cheat patcher reads RPG Maker data files and HTML5 GameData; every other
# engine silently has nothing to patch, so the flag is reported as inapplicable
# instead of looking like it worked.
CHEAT_APPLICABLE_ENGINES = ('rmmv', 'rmmz', 'nwjs', 'electron', *RGSS_ENGINE_ORDER)


def warn_cheat_inapplicable(engine, cheat):
    """Warn once when ``--cheat`` cannot apply to ``engine``; never abort."""
    if not cheat or engine in CHEAT_APPLICABLE_ENGINES:
        return False
    print(
        f'WARNING: --cheat 对引擎 {engine} 不生效：'
        '价格/经验作弊只作用于 RPG Maker 数据与 HTML5 GameData。',
        flush=True,
    )
    return True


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


# --- RPG Maker VX Ace (rgss3) via the mkxp-z Android fork ------------------

RGSS3_FORK_REPO = 'https://github.com/SpellingDragon/mkxp-z-android-reworked'


def rgss3_fork_root(explicit=None):
    candidates = [
        Path(explicit).expanduser() if explicit else None,
        Path(os.environ['RGSS3_FORK_ROOT']).expanduser() if os.environ.get('RGSS3_FORK_ROOT') else None,
        TOOLCHAIN_HOME / 'mkxp-z-android-reworked',
        Path.home() / 'Documents/codes/mkxp-z-android-reworked',
    ]
    for candidate in candidates:
        if not candidate:
            continue
        path = candidate.resolve()
        if (path / 'app/src/main/assets').is_dir() and (path / 'deps.json').is_file():
            return path
    raise RuntimeError(
        'rgss3 builds need the mkxp-z Android fork: set RGSS3_FORK_ROOT or pass '
        f'--rgss3-fork (clone {RGSS3_FORK_REPO})')


def refresh_rgss3_fork(fork):
    """Pull the fork engine's latest main before a preset build.

    The auto-managed copy under TOOLCHAIN_HOME is reset to the fetched head;
    a caller-owned checkout is only fast-forwarded when clean, and a dirty
    tree (in-progress work) is reported without being touched. Network
    failures keep the existing checkout, like refresh_crysirror_source.
    """
    fork = Path(fork)
    if not (fork / '.git').exists():
        return False
    git = shutil.which('git')
    if not git:
        return False

    def output(*arguments):
        return subprocess.check_output(
            [git, '-C', str(fork), *arguments],
            text=True, stderr=subprocess.STDOUT, timeout=60).strip()

    try:
        before = output('rev-parse', '--short=9', 'HEAD')
        run([git, '-C', str(fork), 'fetch', '--depth', '1', 'origin', 'main'])
        after = output('rev-parse', '--short=9', 'FETCH_HEAD')
        if before == after:
            print(f'[rgss3] fork {before} up to date', flush=True)
            return True
        auto = fork.resolve() == (TOOLCHAIN_HOME / 'mkxp-z-android-reworked').resolve()
        if auto or not output('status', '--porcelain'):
            run([git, '-C', str(fork), 'reset', '--hard', 'FETCH_HEAD'])
            print(f'[rgss3] fork updated {before} -> {after}', flush=True)
        else:
            record_remediation(
                f'rgss3 fork has local changes ({fork}); kept {before}, '
                f'{after} available on origin/main')
            print(f'[rgss3] fork keeps local changes ({before} -> {after} available)', flush=True)
        return True
    except (OSError, subprocess.SubprocessError) as error:
        record_remediation(
            f'rgss3 fork refresh failed ({error}); using the existing checkout')
        return False


def rgss3_ini_title(root):
    text, _ = rgss3_ini_text(root)
    match = re.search(r'^Title\s*=\s*(.+)$', text, re.M)
    return match.group(1).strip() if match else ''


def rgss3_stage(source_root, stage_dir, engine=None):
    """原样暂存（C2 字节保真），返回 {rel: sha256} 并复验。"""
    source_root = Path(source_root)
    if engine is None:
        engine = rgss_engine_at(source_root)
    if engine not in RGSS_ENGINE_SPECS or not rgss_has_content(source_root, engine):
        spec_text = ' or '.join(
            f'{spec["archive"]} / {spec["scripts"]}'
            for spec in RGSS_ENGINE_SPECS.values())
        raise RuntimeError(
            f'rgss_incomplete_project: {source_root} needs {spec_text}')
    spec = RGSS_ENGINE_SPECS[engine]
    stage_dir.mkdir(parents=True, exist_ok=True)
    manifest = {}
    top_level = [spec['archive'], 'Game.ini']
    if spec['public_data']:
        top_level.append(spec['public_data'])
    for name in top_level:
        src = source_root / name
        if src.is_file():
            shutil.copy2(src, stage_dir / name)
            manifest[name] = sha256(src)
    for name in ('Data', 'Graphics', 'Audio', 'Fonts'):
        src = source_root / name
        if not src.is_dir():
            continue
        for entry in sorted(src.rglob('*')):
            if not entry.is_file() or entry.is_symlink():
                continue
            rel = entry.relative_to(source_root).as_posix()
            if len(rel) > 240:
                raise RuntimeError(f'rgss3 stage: path too long {rel}')
            dst = stage_dir / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(entry, dst)
            manifest[rel] = sha256(entry)
    drift = [rel for rel, digest in manifest.items() if sha256(stage_dir / rel) != digest]
    if drift:
        raise RuntimeError(f'rgss3_stage_hash_drift: {drift[0]}')
    return manifest


def rgss3_font_placeholder(stage_dir):
    """D2：缺 VL-Gothic-Regular.ttf 时以游戏自带 TTF 注入占位并记录。"""
    fonts = stage_dir / 'Fonts'
    target = fonts / 'VL-Gothic-Regular.ttf'
    if target.is_file():
        return False
    candidates = [
        p for p in sorted(fonts.glob('*.ttf'))
        if p.is_file() and p.name != target.name
    ] if fonts.is_dir() else []
    if candidates:
        shutil.copy2(candidates[0], target)
        print(f'Font placeholder: {candidates[0].name} -> {target.name}', flush=True)
        return True
    print('Font warning: no TTF under Fonts/ to stand in for VL-Gothic-Regular.ttf', flush=True)
    return False


def rgss3_write_game_config(stage_dir, rgss_version=3):
    """游戏目录 mkxp.json：写出 RGSS 世代，并在请求 VL Gothic 时替换为游戏自带日文字体。"""
    config = {'rgssVersion': int(rgss_version)}
    if (stage_dir / 'Fonts' / 'VL-PGothic-Regular.ttf').is_file():
        config['fontSub'] = ['VL Gothic>VL PGothic']
    (stage_dir / 'mkxp.json').write_text(
        json.dumps(config, ensure_ascii=False, indent=2), encoding='utf-8')


def rgss3_tree_manifest(root):
    lines = []
    for path in sorted(root.rglob('*')):
        if path.is_file() and not path.is_symlink():
            lines.append(f'{sha256(path)}  {path.relative_to(root).as_posix()}')
    return '\n'.join(lines) + '\n'


def rgss3_write_licenses(assets, fork):
    """C3：GPL-3.0 文本与源码入口（fork pin）随包，缺失即阻断。"""
    license_src = fork / 'LICENSE'
    if not license_src.is_file():
        raise RuntimeError('gpl_entry_missing: fork LICENSE (GPL-3.0 text) not found')
    licenses = assets / 'licenses'
    licenses.mkdir(parents=True, exist_ok=True)
    shutil.copy2(license_src, licenses / 'GPL-3.0.txt')
    try:
        pin = subprocess.check_output(
            ['git', '-C', str(fork), 'rev-parse', 'HEAD'],
            text=True, stderr=subprocess.DEVNULL).strip()
        dirty = subprocess.run(
            ['git', '-C', str(fork), 'status', '--porcelain'],
            capture_output=True, text=True).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        pin, dirty = 'unknown', ''
    lines = [
        'mkxp-z Android runtime (GPL-3.0+)',
        f'Source: {RGSS3_FORK_REPO}',
        f'Pin: {pin}',
    ]
    if dirty:
        lines.append('Worktree: dirty (uncommitted changes at build time; see fork diff)')
    lines.append('Build: PC2Android rgss3 preset integration.')
    (licenses / 'SOURCE.txt').write_text('\n'.join(lines) + '\n', encoding='utf-8')


def rgss3_slug(name):
    return re.sub(r'-+', '-', re.sub(r'[^a-z0-9]+', '-', name.lower())).strip('-') or 'game'


def rgss3_localize_assets(game_assets, args, engine='rgss3'):
    """04：对暂存游戏目录做表驱动翻译、回写归档/Data 并注入中文字体。

    路线复用 ``--localization-source auto/workbook/hymt3`` 的既有规划
    （``plan_localization``），但与 WebView 路线一样只写暂存副本
    ``assets/game``；游戏原目录保持字节不变。干跑沿用
    ``gate_dry_run_localization``，只报告不下载、不翻译。
    """
    plan = plan_localization(args.source, args)
    if gate_dry_run_localization(args, plan):
        return None
    adapter = localization_adapters.adapter_for(engine)
    route = plan.get('route')
    if adapter is None or route == 'none':
        return None
    table = adapter.extract(game_assets)
    if route == 'workbook':
        shipped = plan.get('translations') or {}
        skipped = sum(1 for target in shipped.values() if not target or not target.strip())
        if skipped:
            record_remediation(f'workbook blank translations skipped: {skipped}')
        _fill_table(table, plan)
        rejected = rgss3_localization.reject_invalid_targets(table)
        if rejected:
            record_remediation(
                f'{engine} workbook targets rejected (source-language residue): {rejected}')
            print(f'{engine} workbook targets rejected: {rejected}', flush=True)
    else:
        # An explicit model run re-translates every row, so provided targets
        # are replaced rather than merely filling gaps (same as WebView).
        rows = table.rows()
        if rows:
            result = run_hymt3_translation(
                args.source, rows, args, adapter_name=adapter.name,
                terms=plan.get('terms'))
            table.fill_by_source(result['translations'], overwrite=True)
    _guard_localization_table(table, adapter.name)
    stats = adapter.apply(game_assets, table)
    font = adapter.post_apply(game_assets, table)
    if stats.get('drift'):
        record_remediation(f'{engine} table source drift rejected: {stats["drift"]}')
    dump_translation_table(table, args)
    print(
        f'{engine} translation: route={route} applied={stats.get("applied", 0)} '
        f'drift={stats.get("drift", 0)} files={stats.get("files", 0)}',
        flush=True)
    if font:
        missing = font.get('missing') or []
        print(f'{engine} font: path={font.get("font")} missing={len(missing)}', flush=True)
        subs = font.get('fontSub') or {}
        if subs:
            pairs = ', '.join(f'{key}>{value}' for key, value in subs.items())
            print(f'{engine} fontSub: {pairs}', flush=True)
    return {'route': route, 'apply': stats, 'font': font}


def rgss_pipeline_engine(args):
    requested = getattr(args, 'engine', 'auto')
    if requested in RGSS_ENGINE_SPECS:
        source_root = rgss_root_for(args.source, requested)
        if source_root is None:
            spec = RGSS_ENGINE_SPECS[requested]
            raise RuntimeError(
                f'rgss_incomplete_project: {requested} needs {spec["archive"]} or '
                f'{spec["scripts"]}: {args.source}')
        return requested, source_root
    engine, source_root = rgss_engine_root(args.source)
    if engine is None:
        raise RuntimeError(
            'rgss_incomplete_project: no RGSS project found under '
            f'{args.source} (need Game.rgssad/Game.rgss2a/Game.rgss3a or '
            'Data/Scripts.{rxdata,rvdata,rvdata2})')
    return engine, source_root


def rgss_apk_target(out, name, engine):
    version = RGSS_ENGINE_SPECS.get(engine, RGSS_ENGINE_SPECS['rgss3'])['version']
    return Path(out) / f'{name}-Rgss{version}.apk'


def run_rgss3_pipeline(args):
    engine, source_root = rgss_pipeline_engine(args)
    source_root = source_root.resolve()
    spec = RGSS_ENGINE_SPECS[engine]
    name = args.name or source_root.name
    explicit_appid = getattr(args, '_explicit_application_id', None)
    application_id = explicit_appid or f'com.p2a.{engine}.{rgss3_slug(name)}'
    print(json.dumps({'source': str(args.source), 'engine': engine, 'name': name,
                      'application_id': application_id}, ensure_ascii=False, indent=2))
    out = Path(args.out).expanduser().resolve()
    out.mkdir(parents=True, exist_ok=True)
    work = out / '.rgss3-work'
    stage_dir = work / 'stage'
    assets = work / 'assets'
    game_assets = assets / 'game'
    title = rgss3_ini_title(source_root) or name
    order = ('stage', 'localize', 'build')
    dry_run = getattr(args, 'dry_run', False)
    state = None
    options = None
    if dry_run:
        if work.exists():
            shutil.rmtree(work)
    else:
        options = pipeline_state.options_fingerprint(
            args, {'rgss_engine': engine, 'rgss_version': spec['version']})
        state = pipeline_state.PipelineState.open(
            out, source_root, options, fresh=getattr(args, 'fresh', False))
        if work.exists() and not state.resumed:
            shutil.rmtree(work)
    stage_artifacts = [game_assets, assets / 'game.preset.json']
    if state is not None and state.can_skip(order, 'stage', options, stage_artifacts):
        print('[checkpoint] stage: reusing the staged game', flush=True)
    else:
        if stage_dir.exists():
            shutil.rmtree(stage_dir)
        stage_dir.mkdir(parents=True, exist_ok=True)
        manifest = rgss3_stage(source_root, stage_dir, engine)
        print(f'Staged {len(manifest)} file(s); hashes verified', flush=True)
        rgss3_font_placeholder(stage_dir)
        rgss3_write_game_config(stage_dir, spec['version'])
        if game_assets.exists():
            shutil.rmtree(game_assets)
        game_assets.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(stage_dir, game_assets)
        preset = {'gameDir': 'game', 'targetDir': 'game', 'externalDir': True, 'title': title}
        assets.mkdir(parents=True, exist_ok=True)
        (assets / 'game.preset.json').write_text(
            json.dumps(preset, ensure_ascii=False, indent=2), encoding='utf-8')
        if state is not None:
            state.complete(order, 'stage', options, stage_artifacts)
    localize_artifacts = [
        game_assets,
        assets / 'game.manifest.sha256',
        assets / 'licenses' / 'GPL-3.0.txt',
        assets / 'licenses' / 'SOURCE.txt',
    ]
    if state is not None and state.can_skip(order, 'localize', options, localize_artifacts):
        print('[checkpoint] localize: reusing the localized game', flush=True)
    else:
        rgss3_localize_assets(game_assets, args, engine=engine)
        if getattr(args, 'cheat', False):
            cheat = rgss3_localization.apply_cheats(game_assets)
            print(
                f'Cheat: {engine} prices negated {cheat["prices"]}, '
                f'exp boosted {cheat["exp"]} (files {cheat["files"]})',
                flush=True)
        # Translation rewrites the archive and may inject a font, so the manifest
        # is built from the final staged bytes rather than the pre-translation copy.
        (assets / 'game.manifest.sha256').write_text(
            rgss3_tree_manifest(game_assets), encoding='utf-8')
        rgss3_write_licenses(assets, rgss3_fork_root(getattr(args, 'rgss3_fork', None)))
        if state is not None:
            state.complete(order, 'localize', options, localize_artifacts)
    if dry_run:
        print(f'Dry run: {engine} preset assets prepared at {assets}', flush=True)
        return
    target = rgss_apk_target(out, name, engine)
    if state is not None and state.can_skip(order, 'build', options, [target]):
        print('[checkpoint] build: reusing the built APK', flush=True)
        print(f'APK: {target}', flush=True)
        print(f'SHA-256: {sha256(target)}', flush=True)
    else:
        target = rgss3_build_apk(args, assets, name, application_id, out, engine=engine)
        if state is not None:
            state.complete(order, 'build', options, [target])
    if not getattr(args, 'keep_work', False):
        shutil.rmtree(work, ignore_errors=True)
        if state is not None:
            state.discard()


def rgss3_build_apk(args, assets, name, application_id, out, engine='rgss3'):
    fork = rgss3_fork_root(getattr(args, 'rgss3_fork', None))
    refresh_rgss3_fork(fork)
    sdk = getattr(args, 'sdk', None)
    java_home = getattr(args, 'java_home', None)
    if not sdk or not java_home:
        toolchain = ensure_toolchain(need_browser=False, need_gradle=True)
        sdk = sdk or toolchain['sdk']
        java_home = java_home or toolchain['java_home']
    env = os.environ.copy()
    env['ANDROID_HOME'] = str(sdk)
    if java_home:
        env['JAVA_HOME'] = str(java_home)
    abis = getattr(args, 'rgss3_abi', None) or 'arm64-v8a'
    studio_event('build', engine=engine)
    print(f'Building {engine} preset APK (fork: {fork}, ABIs: {abis})', flush=True)
    os.chmod(fork / 'gradlew', 0o755)
    subprocess.run(
        [str(fork / 'gradlew'), 'assembleRelease', '--no-daemon',
         f'-PmkxpAbis={abis}', f'-PapplicationId={application_id}',
         f'-PextraAssets={assets}'],
        cwd=str(fork), env=env, check=True)
    candidates = sorted((fork / 'app/build/outputs/apk/release').glob('*.apk'))
    if not candidates:
        raise RuntimeError('rgss3 build produced no APK')
    first_abi = abis.split(',')[0].strip()
    pick = next((p for p in candidates if first_abi in p.name), candidates[0])
    target = rgss_apk_target(out, name, engine)
    shutil.copy2(pick, target)
    digest = sha256(target)
    print(f'APK: {target}', flush=True)
    print(f'SHA-256: {digest}', flush=True)
    return target


def run_pipeline(args):
    if getattr(args, 'list_engines', False):
        entries = engine_tiers.list_engine_tiers(getattr(args, 'tier', None))
        if getattr(args, 'json_output', False):
            print(json.dumps(entries, ensure_ascii=False, indent=2))
        else:
            print(engine_tiers.format_engine_tiers_text(entries))
        return entries
    engine = detect_engine(args.source) if args.engine == 'auto' else args.engine
    studio_event('inspect', engine=engine, source=str(args.source))
    warn_cheat_inapplicable(engine, getattr(args, 'cheat', False))
    if getattr(args, 'export_workbook', None):
        # A template is the untranslated source text read from the game itself,
        # never from the staged copy a translation may already have rewritten.
        if engine not in WEBVIEW_RPGM_ENGINES:
            raise LocalizationEngineError(
                f'--export-workbook 仅适用于 RPG Maker MV/MZ，当前引擎为 {engine}。')
        root = game_root(args.source).resolve()
        target = Path(args.export_workbook).resolve()
        if target == root or root in target.parents:
            # A template inside the game tree would be picked up as a workbook
            # by the next run and, being blank, silence the real translations.
            raise LocalizationEngineError(
                f'--export-workbook 目标位于游戏目录内（{root}），会被对照表发现器选中；请导出到游戏目录之外。')
        assets = root / 'www' if (root / 'www' / 'data').is_dir() else root
        try:
            rows = workbook_template.rows_from_scripts(rpgm_localization.extract_texts(assets))
        except FileNotFoundError as error:
            raise LocalizationEngineError(f'--export-workbook: {error}') from None
        destination = workbook_template.write_workbook_template(target, rows)
        print(f'Exported translation workbook template: {destination} ({len(rows)} rows)')
        studio_event('export-workbook', engine=engine, path=str(destination), rows=len(rows))
        return
    if getattr(args, 'export_table', None):
        if engine in RGSS_ENGINE_SPECS:
            # game_root() descends toward any nested www/ tree (MTool/Tool/www),
            # leaving the RGSS root; the archive/Data live at the RGSS root.
            spec = RGSS_ENGINE_SPECS[engine]
            rgss_source = rgss_root(args.source, engine)
            if rgss_source is None:
                raise LocalizationEngineError(
                    f'--export-table: 未找到 {engine} 项目'
                    f'（缺少 {spec["archive"]} 或 {spec["scripts"]}）：{args.source}')
            root = rgss_source.resolve()
        else:
            root = game_root(args.source).resolve()
        target = Path(args.export_table).resolve()
        if target == root or root in target.parents:
            raise LocalizationEngineError(
                f'--export-table 目标位于游戏目录内（{root}），会被标准表发现器选中；请导出到游戏目录之外。')
        qlie = (root / 'GameData').is_dir() and any((root / 'GameData').glob('data*.pack'))
        adapter = localization_adapters.adapter_for(
            engine, qlie=qlie, willplus=willplus_layout(root), krkr=krkr_layout(root),
            localization_engine=getattr(args, 'localization_engine', None))
        if adapter is None or not adapter.can_extract:
            raise LocalizationEngineError(
                f'--export-table 仅适用于支持文本抽取的引擎，当前引擎为 {engine}。')
        executable = crysirror_plan_executable(args.source) if engine == 'crysirror' else None
        try:
            table = adapter.extract(root, executable)
        except (FileNotFoundError, RuntimeError) as error:
            raise LocalizationEngineError(f'--export-table: {error}') from None
        destination = localization_table.write_table(target, table)
        print(f'Exported standard table: {destination} ({len(table.entries)} rows)')
        studio_event('export-table', engine=engine, path=str(destination), rows=len(table.entries))
        return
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
    if engine in RGSS_ENGINE_SPECS:
        return run_rgss3_pipeline(args)
    if engine in ('windows', 'unknown'):
        raise RuntimeError('This tool handles RPG Maker MV/MZ, NW.js, Electron, CrySirror-supported VN and Godot games. Use Winlator for unsupported Windows-native engines.')
    if engine in WEBVIEW_ENGINES:
        _ensure_no_webview_native_addons(args.source, engine)
    print(json.dumps({'source': str(args.source), 'engine': engine, 'name': args.name, 'application_id': args.application_id}, ensure_ascii=False, indent=2))
    args.out.mkdir(parents=True, exist_ok=True)
    workdir = args.out / '.android-port-work'
    assets = workdir / 'app/src/main/assets'
    order = ('prepare', 'translate', 'build')
    state = None
    options = None
    if not args.dry_run:
        options = pipeline_state.options_fingerprint(args)
        state = pipeline_state.PipelineState.open(
            args.out, args.source, options, fresh=getattr(args, 'fresh', False))
    if workdir.exists() and (state is None or not state.resumed):
        shutil.rmtree(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    prepare_artifacts = [assets, workdir / 'app/src/main/AndroidManifest.xml']
    if state is not None and state.can_skip(order, 'prepare', options, prepare_artifacts):
        print('[checkpoint] prepare: reusing the staged project', flush=True)
    else:
        if engine == 'electron':
            stage_electron(args.source, assets)
        elif engine == 'nwjs':
            stage_nwjs(game_root(args.source), assets)
        else:
            copy_common(game_root(args.source), assets)
        if engine in ('rmmz', 'rmmv'):
            split_large_plugin_images(assets)
        write_project(workdir, args, engine)
        if engine in ('rmmz', 'rmmv') and uses_access_sync(assets):
            write_asset_manifest(assets)
        if args.cheat:
            args.cheat_summary = apply_cheats(assets)
        if state is not None:
            state.complete(order, 'prepare', options, prepare_artifacts)
    if state is not None and state.can_skip(order, 'translate', options, prepare_artifacts):
        print('[checkpoint] translate: reusing the staged text', flush=True)
    else:
        plan = plan_localization(args.source, args)
        if not gate_dry_run_localization(args, plan):
            report = localize_webview_assets(assets, args, info={'engine': engine, 'plan': plan})
            if report['translated_text'] and report['font'] is None:
                font_fallback.ensure_glyph_coverage(assets, report['translated_text'])
        if state is not None:
            state.complete(order, 'translate', options, prepare_artifacts)
    if args.dry_run:
        print(f'Dry run complete. Staged project: {workdir}')
        studio_event('dry-run', engine=engine, staged=str(workdir))
        return
    studio_event('build', engine=engine)
    apk = workdir / 'app/build/outputs/apk/debug/app-debug.apk'
    if state is not None and state.can_skip(order, 'build', options, [apk]):
        print('[checkpoint] build: reusing the built APK', flush=True)
    else:
        apk = build(args, workdir, engine)
        if state is not None:
            state.complete(order, 'build', options, [apk])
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
            if state is not None:
                state.complete(order, 'build', options, [apk])
    final = args.out / f'{args.name}-WebView.apk'
    temporary = final.with_name(final.name + '.tmp')
    if temporary.exists():
        temporary.unlink()
    # Copy, not move: the checkpointed build artifact must survive in the work
    # directory when ``--keep-work`` keeps it for the next run.
    shutil.copy2(apk, temporary)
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
        if state is not None:
            state.discard()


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
    return name, _application_id_from_name(name)


def _application_id_from_name(name):
    slug = re.sub(r'[^a-z0-9]', '', name.lower())
    if not re.fullmatch(r'[a-z][a-z0-9]{2,}', slug):
        slug = 'g' + hashlib.sha1(name.encode('utf-8')).hexdigest()[:10]
    return f'com.pc2android.{slug}'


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
    subprocess.run([str(python), '-m', 'pip', 'install', 'Pillow>=10,<14', 'websocket-client>=1.8,<2'], check=True)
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
STUDIO_PYTHON_REQUIREMENTS = ('Pillow>=10,<14', 'websocket-client>=1.8,<2', 'fonttools>=4.50')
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


def studio_workbook_info(source):
    """Workbook metadata for the inspect payload, discovered recursively."""
    found = workbook_template.find_workbook(source)
    if found is None:
        return None
    return {'path': str(found[0]), 'entries': len(found[1])}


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
    root = game_root(path)
    qlie = (root / 'GameData').is_dir() and any((root / 'GameData').glob('data*.pack'))
    willplus = willplus_layout(root)
    krkr = krkr_layout(root)
    rgss_engine = engine if engine in RGSS_ENGINE_SPECS else None
    rgss3 = (rgss_layout(rgss_root(path, rgss_engine) or root, rgss_engine)
             if rgss_engine else False)
    sub_engine = crysirror_signature(root) if engine == 'crysirror' else None
    localization_engine = (
        TEXT_ENGINE_SIGNATURES.get(sub_engine) if engine == 'crysirror' else None)
    support_tier = engine_tiers.engine_tier_info(engine, sub_engine=sub_engine)
    native_addons = None
    if engine in WEBVIEW_ENGINES and path.is_dir():
        native_addons = _scan_webview_native_addons(path, engine)
        if native_addons['blocked']:
            details = '; '.join(
                f"{item['path']}: {item['reason']}"
                for item in native_addons['findings'][:8]
            )
            extra = (
                f'（另有 {len(native_addons["findings"]) - 8} 项）'
                if len(native_addons['findings']) > 8 else ''
            )
            problems.append(
                f'检测到不支持的 WebView 原生插件或捆绑动态库（L0 阻断）：{details}{extra}'
            )
    input_profile = analyze_crysirror_input_profile(root) if engine == 'crysirror' else None
    workbook = studio_workbook_info(path)
    info = {'engine': engine, 'qlie': qlie, 'willplus': willplus, 'krkr': krkr,
            'rgss3': rgss3, 'localization_engine': localization_engine,
            'workbook': workbook}
    payload = {
        'contract': STUDIO_CONTRACT_VERSION,
        'source': str(path),
        'engine': engine,
        'support_tier': support_tier,
        'name': name,
        'application_id': application_id,
        'requires_toolchain': engine not in ('crysirror', 'godot'),
        'problems': problems,
        'options': studio_options.build_options(info),
        'backend_version': studio_options.backend_version(Path(__file__).resolve().parent),
        'workbook': workbook,
        'qlie': qlie,
        'willplus': willplus,
        'krkr': krkr,
        'rgss3': rgss3,
        'localization_engine': localization_engine,
    }
    if native_addons is not None:
        payload['native_addons'] = native_addons
    if input_profile is not None:
        payload['input_profile'] = input_profile
    return payload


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
        'import json, PIL, websocket, fontTools; from importlib.metadata import version;'
        'p=version("Pillow"); w=version("websocket-client"); f=version("fonttools");'
        'assert 10 <= int(p.split(".")[0]) < 13;'
        'assert int(w.split(".")[0]) == 1 and int(w.split(".")[1]) >= 8;'
        'assert int(f.split(".")[0]) >= 4;'
        'print(json.dumps({"pillow": p, "websocket": w, "fonttools": f}))'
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
        if not any(flag in sys.argv for flag in ('--help', '-h', '--list-engines', '--studio-inspect', '--studio-result', '--ensure-env')):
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

"""Static contract for the host window_fullscreen publication (leaf 07.14).

The Rust side publishes the platform's multi-window observation through
`SharedHost.window_fullscreen`; the Android host derives it from
`!isInMultiWindowMode()` at start and on mode changes. The runtime behavior is
covered by `cargo test -p crysirror-desktop --lib window_observation_tests`;
this file pins the wiring the unit tests cannot reach (JNI parameter, Java
call sites, command branch) against the CrySirror source tree.

The tree is supplied with CRYSIRROR_SOURCE; a missing tree is a named gap, not
a pass.
"""

import os
import unittest
from pathlib import Path

SOURCE_ENV = 'CRYSIRROR_SOURCE'
DEFAULT_SOURCE = Path('/tmp/wt-integration')

EMBEDDED = Path('crates/crysirror-desktop/src/app/embedded.rs')
MOBILE_LIB = Path('crates/crysirror-mobile/src/lib.rs')
MOBILE_ANDROID = Path('crates/crysirror-mobile/src/android.rs')
PLATFORM_JAVA = Path('platform/android/app/src/main/java/org/crysirror/player')


def source_tree(case):
    override = os.environ.get(SOURCE_ENV)
    tree = Path(override) if override else DEFAULT_SOURCE
    if not tree.is_dir():
        if override:
            case.fail(f'{SOURCE_ENV}={tree} is not a directory')
        case.skipTest(
            f'{SOURCE_ENV} unset and default {tree} missing: host fullscreen '
            'contract unverified (named gap)'
        )
    return tree


def read(case, tree, rel):
    path = tree / rel
    if not path.is_file():
        case.fail(f'{rel} is missing from CRYSIRROR_SOURCE={tree}')
    return path.read_text(encoding='utf-8', errors='replace')


class TestCrysirrorHostFullscreen(unittest.TestCase):
    def test_fullscreen_observation_follows_multi_window_state(self):
        tree = source_tree(self)

        rust = read(self, tree, EMBEDDED)
        self.assertIn(
            'fullscreen: Option<bool>',
            rust,
            'the mailbox must keep the platform observation as a tri-state',
        )
        self.assertIn(
            'host.window_fullscreen = observation.fullscreen',
            rust,
            'the worker must publish the observation to SharedHost.window_fullscreen',
        )
        self.assertIn(
            'pub fn set_fullscreen',
            rust,
            'the session needs the platform command entry point',
        )

        mobile = read(self, tree, MOBILE_LIB)
        self.assertIn(
            '"fullscreen" =>',
            mobile,
            'crysirror_command must route the fullscreen op',
        )
        self.assertIn(
            'a boolean payload',
            mobile,
            'a non-boolean fullscreen payload must fail by name',
        )

        jni = read(self, tree, MOBILE_ANDROID)
        self.assertIn(
            'fullscreen: jboolean',
            jni,
            'Native.start must take the multi-window boolean',
        )
        self.assertIn(
            'Some(fullscreen != 0)',
            jni,
            'the JNI side must map the boolean into the tri-state observation',
        )

        native_java = read(self, tree, PLATFORM_JAVA / 'Native.java')
        self.assertIn(
            'int height, boolean fullscreen',
            native_java,
            'the Java declaration must match the JNI signature',
        )
        activity = read(self, tree, PLATFORM_JAVA / 'MainActivity.java')
        self.assertIn(
            '!isInMultiWindowMode()',
            activity,
            'start must derive fullscreen from the multi-window state',
        )
        self.assertIn(
            'onMultiWindowModeChanged',
            activity,
            'a mode change must publish a fullscreen command',
        )
        self.assertIn(
            'object("op","fullscreen","fullscreen",!isInMultiWindowMode)',
            activity,
            'the mode-change command must carry the boolean payload',
        )


if __name__ == '__main__':
    unittest.main()

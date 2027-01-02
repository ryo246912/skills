"""Verify target selection before any DevTools WebSocket connection."""
import json
from pathlib import Path
import subprocess
import unittest

WATCHER = Path(__file__).resolve().parents[1] / 'scripts' / 'cdp-watch.mjs'


class TargetSelectionTest(unittest.TestCase):
    def run_watcher(self, tabs):
        setup = (
            "process.argv = ['node', 'cdp-watch.mjs', 'https://example.test/app'];\n"
            f"globalThis.fetch = async () => ({{json: async () => {json.dumps(tabs)}}});\n"
            "globalThis.WebSocket = class { constructor(url) { console.log('CONNECTED', url); } };\n"
            f"await import({json.dumps(WATCHER.as_uri())});\n"
        )
        return subprocess.run(
            ['node', '--input-type=module', '--eval', setup],
            capture_output=True, text=True, timeout=10,
        )

    def tab(self, url, socket='ws://test/selected', kind='page'):
        return {'type': kind, 'url': url, 'webSocketDebuggerUrl': socket}

    def test_multiple_matches_never_connect_or_print_tab_urls(self):
        result = self.run_watcher([
            self.tab('https://example.test/app?token=private-one'),
            self.tab('https://example.test/app/detail?token=private-two'),
        ])
        self.assertEqual(result.returncode, 1)
        self.assertIn('multiple tabs match (2)', result.stderr)
        self.assertEqual(result.stdout, '')
        self.assertNotIn('private-', result.stderr)

    def test_unique_match_connects_despite_unrelated_targets(self):
        result = self.run_watcher([
            self.tab('http://example.test/app'),
            self.tab('https://other.test/app'),
            self.tab('https://example.test/other'),
            self.tab('https://example.test/app', kind='service_worker'),
            self.tab('not a URL'),
            self.tab('https://example.test/app/detail'),
        ])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.strip(), 'CONNECTED ws://test/selected')

    def test_no_match_never_connects(self):
        result = self.run_watcher([self.tab('https://other.test/app')])
        self.assertEqual(result.returncode, 1)
        self.assertIn('no tab starts with', result.stderr)
        self.assertEqual(result.stdout, '')


if __name__ == '__main__':
    unittest.main()

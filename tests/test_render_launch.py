"""Keep sequential captures clean in both supported Chromium launch paths."""
import importlib.util
from pathlib import Path
import sys
from types import ModuleType
import unittest
from unittest.mock import Mock, call, patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('render_outputs', ROOT / 'scripts/render_outputs.py')
renderer = importlib.util.module_from_spec(spec)
# The standard-library suite also runs without the optional rendering packages.
playwright_stub = ModuleType('playwright.sync_api')
playwright_stub.sync_playwright = Mock()
with patch.dict(sys.modules, {'playwright.sync_api': playwright_stub}):
    spec.loader.exec_module(renderer)


class RenderLaunchTests(unittest.TestCase):
    def test_bundled_chromium_disables_partial_rasterization(self):
        playwright = Mock()
        browser = renderer.launch(playwright)

        self.assertIs(browser, playwright.chromium.launch.return_value)
        playwright.chromium.launch.assert_called_once_with(args=['--disable-partial-raster'])

    def test_chrome_fallback_keeps_partial_rasterization_disabled(self):
        playwright = Mock()
        browser = Mock()
        playwright.chromium.launch.side_effect = [RuntimeError('Bundled browser unavailable'), browser]

        self.assertIs(renderer.launch(playwright), browser)
        self.assertEqual(playwright.chromium.launch.call_args_list, [
            call(args=['--disable-partial-raster']),
            call(channel='chrome', args=['--disable-partial-raster']),
        ])

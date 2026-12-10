"""Exercise optional browser gating without launching or requiring a browser."""

import os
import unittest
from unittest.mock import Mock, patch

import test_ui_browser as browser_tests


class BrowserGateTests(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, {
            "ATLAS_REQUIRE_BROWSER": "0",
            "LANE_REQUIRE_BROWSER": "0",
            "ATLAS_BROWSER_EXE": "",
        })
        env.start()
        self.addCleanup(env.stop)

    def missing_browser(self):
        return browser_tests.PlaywrightError(
            "BrowserType.launch: Executable doesn't exist at /missing/chromium"
        )

    def test_successful_default_launch_returns_browser(self):
        chromium = Mock()
        self.assertIs(browser_tests.launch_browser(chromium), chromium.launch.return_value)
        chromium.launch.assert_called_once_with(executable_path=None)

    def test_optional_missing_default_browser_skips(self):
        error = self.missing_browser()
        chromium = Mock()
        chromium.launch.side_effect = error
        with self.assertRaisesRegex(unittest.SkipTest, "optional Playwright Chromium") as caught:
            browser_tests.launch_browser(chromium)
        self.assertIs(caught.exception.__cause__, error)

    def test_required_missing_browser_fails_for_either_gate(self):
        for flag in ("ATLAS_REQUIRE_BROWSER", "LANE_REQUIRE_BROWSER"):
            with self.subTest(flag=flag), patch.dict(os.environ, {flag: "1"}):
                error = self.missing_browser()
                chromium = Mock()
                chromium.launch.side_effect = error
                with self.assertRaises(browser_tests.PlaywrightError) as caught:
                    browser_tests.launch_browser(chromium)
                self.assertIs(caught.exception, error)

    def test_explicit_executable_failure_is_not_skipped(self):
        error = self.missing_browser()
        chromium = Mock()
        chromium.launch.side_effect = error
        with patch.dict(os.environ, {"ATLAS_BROWSER_EXE": "requested-browser"}):
            with self.assertRaises(browser_tests.PlaywrightError) as caught:
                browser_tests.launch_browser(chromium)
        self.assertIs(caught.exception, error)
        chromium.launch.assert_called_once_with(executable_path="requested-browser")

    def test_unrelated_playwright_failure_is_not_skipped(self):
        error = browser_tests.PlaywrightError("BrowserType.launch: Browser closed unexpectedly")
        chromium = Mock()
        chromium.launch.side_effect = error
        with self.assertRaises(browser_tests.PlaywrightError) as caught:
            browser_tests.launch_browser(chromium)
        self.assertIs(caught.exception, error)

    def test_non_playwright_failure_is_not_skipped(self):
        error = RuntimeError(str(self.missing_browser()))
        chromium = Mock()
        chromium.launch.side_effect = error
        with self.assertRaises(RuntimeError) as caught:
            browser_tests.launch_browser(chromium)
        self.assertIs(caught.exception, error)

    def test_optional_missing_sdk_skips_before_preparing_review(self):
        with patch.object(browser_tests, "sync_playwright", None):
            with self.assertRaisesRegex(unittest.SkipTest, "optional Playwright SDK"):
                browser_tests.ProofDesk.setUpClass()

    def test_required_missing_sdk_fails_for_either_gate(self):
        for flag in ("ATLAS_REQUIRE_BROWSER", "LANE_REQUIRE_BROWSER"):
            with self.subTest(flag=flag), patch.dict(os.environ, {flag: "1"}):
                with patch.object(browser_tests, "sync_playwright", None):
                    with self.assertRaisesRegex(RuntimeError, "requires Playwright and Chromium"):
                        browser_tests.ProofDesk.setUpClass()

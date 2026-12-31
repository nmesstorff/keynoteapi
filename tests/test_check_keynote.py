"""Exercise the guarded check without contacting the Keynote service."""
import imp
from StringIO import StringIO
import sys
import unittest

import nagiosplugin
import requesocks

from keynoteapi import keynoteapi


class CheckKeynoteTest(unittest.TestCase):
    def setUp(self):
        self.plugin = imp.load_source('check_keynote', 'check_keynote')
        self.old_cache = keynoteapi.KeynoteApi.check_cache_usable
        self.old_open = keynoteapi.request.urlopen
        self.old_session = requesocks.session
        self.old_argv = sys.argv
        self.old_stdout = sys.stdout
        self.old_runtime = nagiosplugin.Runtime.instance
        self.old_output = nagiosplugin.Runtime.stdout
        nagiosplugin.Runtime.instance = None
        sys.stdout = nagiosplugin.Runtime.stdout = StringIO()
        sys.argv = ['check_keynote', '-k', 'test-only', '-m', 'sample']
        keynoteapi.KeynoteApi.check_cache_usable = lambda self, path: False

    def tearDown(self):
        keynoteapi.KeynoteApi.check_cache_usable = self.old_cache
        keynoteapi.request.urlopen = self.old_open
        requesocks.session = self.old_session
        sys.argv = self.old_argv
        sys.stdout = self.old_stdout
        nagiosplugin.Runtime.instance = self.old_runtime
        nagiosplugin.Runtime.stdout = self.old_output

    def check_status(self, expected, state):
        try:
            self.plugin.main()
        except SystemExit as exc:
            self.assertEqual(exc.code, expected)
        else:
            self.fail('Plugin did not exit')
        output = sys.stdout.getvalue()
        assert state in output
        assert 'test-only' not in output

    def test_unreachable(self):
        def fail(url):
            raise keynoteapi.request.URLError(url)
        keynoteapi.request.urlopen = fail
        self.check_status(2, 'CRITICAL')

    def test_server_error_reading_thresholds(self):
        def fail(url):
            raise keynoteapi.request.HTTPError(url, 503, 'Busy', {}, None)
        keynoteapi.request.urlopen = fail
        sys.argv.append('--use-api-thresholds')
        self.check_status(2, 'CRITICAL')

    def test_client_error_stays_unknown(self):
        def fail(url):
            raise keynoteapi.request.HTTPError(url, 403, 'Forbidden', {}, None)
        keynoteapi.request.urlopen = fail
        self.check_status(3, 'UNKNOWN')

    def test_timeout_through_socks(self):
        class Session(object):
            def get(self, url):
                raise requesocks.Timeout(url)
        requesocks.session = Session
        sys.argv.extend(['--socks-proxy', 'localhost:8080'])
        self.check_status(2, 'CRITICAL')

    def test_server_error_through_socks(self):
        class Session(object):
            def get(self, url):
                response = requesocks.Response()
                response.status_code = 502
                return response
        requesocks.session = Session
        sys.argv.extend(['--socks-proxy', 'localhost:8080'])
        self.check_status(2, 'CRITICAL')

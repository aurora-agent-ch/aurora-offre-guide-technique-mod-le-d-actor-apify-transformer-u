import io
import unittest
from contextlib import redirect_stderr
from unittest import mock

import actor_main
import x402_server as s

SECURE = 'https' + '://'
PLAIN = 'http' + '://'
FACILITATOR = SECURE + 'facilitator-test'
SOURCE = SECURE + 'data-test'

CFG = {
    'X402_PAY_TO': 'test-address',
    'X402_ASSET': 'test-asset',
    'X402_NETWORK': 'test-network',
    'X402_PRICE_ATOMIC': '10000',
    'FACILITATOR_URL': FACILITATOR,
}
REC = [{'name': 'Alpha'}, {'name': 'Beta'}]


def ok(cfg, h, r):
    return True


def no(cfg, h, r):
    return False


def down(cfg, h, r):
    raise s.FacilitatorError('down')


class ConfigTests(unittest.TestCase):
    def test_missing_variables(self):
        with self.assertRaises(s.ConfigError) as c:
            s.load_config({})
        self.assertIn('X402_PAY_TO', str(c.exception))

    def test_bad_price(self):
        env = dict(CFG, X402_PRICE_ATOMIC='1.5')
        with self.assertRaises(s.ConfigError):
            s.load_config(env)

    def test_bad_facilitator_scheme(self):
        env = dict(CFG, FACILITATOR_URL=PLAIN + 'facilitator-test')
        with self.assertRaises(s.ConfigError):
            s.load_config(env)

    def test_valid(self):
        self.assertEqual(s.load_config(CFG)['X402_NETWORK'], 'test-network')

    def test_public_url_must_be_https(self):
        with self.assertRaises(s.ConfigError):
            s.load_config(dict(CFG, PUBLIC_URL=PLAIN + 'api.test'))
        self.assertEqual(s.load_config(dict(CFG, PUBLIC_URL=SECURE + 'api.test/'))['PUBLIC_URL'], SECURE + 'api.test')

    def test_parse_records(self):
        self.assertEqual(s.parse_records('[{"a": 1}]'), [{'a': 1}])
        with self.assertRaises(s.ConfigError):
            s.parse_records('{"a": 1}')
        with self.assertRaises(s.ConfigError):
            s.parse_records('not json')


class SearchTests(unittest.TestCase):
    def test_empty_query_returns_all(self):
        self.assertEqual(len(s.search(REC, '')), 2)
        self.assertEqual(len(s.search(REC, None)), 2)

    def test_filter_case_insensitive(self):
        self.assertEqual(s.search(REC, 'BET'), [{'name': 'Beta'}])


class HandleTests(unittest.TestCase):
    def test_health_is_free(self):
        self.assertEqual(s.handle('/health', {}, CFG, REC)[0], 200)

    def test_unknown_path(self):
        self.assertEqual(s.handle('/x', {}, CFG, REC)[0], 404)

    def test_no_payment_returns_402_with_requirements(self):
        status, body = s.handle('/records', {}, CFG, REC)
        self.assertEqual(status, 402)
        self.assertEqual(body['accepts'][0]['payTo'], 'test-address')

    def test_resource_uses_public_url(self):
        cfg = dict(CFG, PUBLIC_URL=SECURE + 'api.test')
        status, body = s.handle('/records', {}, cfg, REC)
        self.assertEqual(body['accepts'][0]['resource'], SECURE + 'api.test/records')

    def test_invalid_payment(self):
        self.assertEqual(s.handle('/records', {'X-PAYMENT': 'x'}, CFG, REC, no, ok)[0], 402)

    def test_settlement_failure_gives_no_data(self):
        status, body = s.handle('/records', {'X-PAYMENT': 'x'}, CFG, REC, ok, no)
        self.assertEqual(status, 402)
        self.assertNotIn('results', body)

    def test_facilitator_down(self):
        self.assertEqual(s.handle('/records', {'X-PAYMENT': 'x'}, CFG, REC, down, ok)[0], 503)

    def test_paid_request_with_filter(self):
        status, body = s.handle('/records?q=alp', {'X-PAYMENT': 'x'}, CFG, REC, ok, ok)
        self.assertEqual(status, 200)
        self.assertEqual(body['count'], 1)

    def test_header_name_is_case_insensitive(self):
        status, body = s.handle('/records', {'x-payment': 'x'}, CFG, REC, ok, ok)
        self.assertEqual(status, 200)

    def test_query_too_long(self):
        status, body = s.handle('/records?q=' + 'a' * 201, {'X-PAYMENT': 'x'}, CFG, REC, ok, ok)
        self.assertEqual(status, 400)

    def test_replayed_header_is_refused(self):
        seen = set()
        first = s.handle('/records', {'X-PAYMENT': 'x'}, CFG, REC, ok, ok, seen=seen)
        second = s.handle('/records', {'X-PAYMENT': 'x'}, CFG, REC, ok, ok, seen=seen)
        self.assertEqual(first[0], 200)
        self.assertEqual(second[0], 402)
        self.assertNotIn('results', second[1])

    def test_failed_payment_is_not_remembered(self):
        seen = set()
        s.handle('/records', {'X-PAYMENT': 'x'}, CFG, REC, ok, no, seen=seen)
        self.assertEqual(len(seen), 0)

    def test_search_not_run_when_settlement_fails(self):
        with mock.patch.object(s, 'search') as fake:
            s.handle('/records', {'X-PAYMENT': 'x'}, CFG, REC, ok, no)
            fake.assert_not_called()


class RateLimitTests(unittest.TestCase):
    def test_limit_and_window(self):
        hits = {}
        self.assertTrue(s.allow(hits, 'ip', 0, 2, 60))
        self.assertTrue(s.allow(hits, 'ip', 1, 2, 60))
        self.assertFalse(s.allow(hits, 'ip', 2, 2, 60))
        self.assertTrue(s.allow(hits, 'ip', 100, 2, 60))

    def test_keys_are_separate(self):
        hits = {}
        self.assertTrue(s.allow(hits, 'a', 0, 1, 60))
        self.assertTrue(s.allow(hits, 'b', 0, 1, 60))


class CommandLineTests(unittest.TestCase):
    def test_parser_defaults_and_values(self):
        args = s.build_parser().parse_args(['--pay-to', 'addr', '--price-atomic', '5'])
        self.assertEqual(args.X402_PAY_TO, 'addr')
        self.assertEqual(args.X402_PRICE_ATOMIC, '5')
        self.assertEqual(args.port, 8402)
        self.assertEqual(args.host, '127.0.0.1')
        self.assertFalse(args.records_stdin)

    def test_main_stops_on_missing_settings(self):
        err = io.StringIO()
        with redirect_stderr(err):
            code = s.main([])
        self.assertEqual(code, 1)
        self.assertIn('Missing settings', err.getvalue())

    def test_main_stops_on_plain_facilitator(self):
        argv = ['--pay-to', 'a', '--asset', 'b', '--network', 'c', '--price-atomic', '1',
                '--facilitator-url', PLAIN + 'facilitator-test']
        err = io.StringIO()
        with redirect_stderr(err):
            code = s.main(argv)
        self.assertEqual(code, 1)
        self.assertIn('https', err.getvalue())


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def read(self, n=-1):
        return self.payload


class ActorTests(unittest.TestCase):
    def test_rejects_non_https(self):
        with self.assertRaises(actor_main.InputError):
            actor_main.fetch_records(PLAIN + 'data-test')

    def test_rejects_missing_url(self):
        with self.assertRaises(actor_main.InputError):
            actor_main.fetch_records(None)

    def test_rejects_loopback_and_private_addresses(self):
        for host in ('127.0.0.1', '10.0.0.1', '192.168.1.5', '169.254.169.254', 'localhost'):
            with self.assertRaises(actor_main.InputError):
                actor_main.fetch_records(SECURE + host + '/data')

    def test_redirects_are_refused(self):
        handler = actor_main.NoRedirect()
        self.assertIsNone(handler.redirect_request(None, None, 302, 'Found', {}, PLAIN + 'elsewhere'))

    def test_rejects_non_list(self):
        with mock.patch.object(actor_main, '_check_host'), \
                mock.patch('urllib.request.OpenerDirector.open', return_value=FakeResponse(b'{"a": 1}')):
            with self.assertRaises(actor_main.InputError):
                actor_main.fetch_records(SOURCE)

    def test_accepts_list(self):
        with mock.patch.object(actor_main, '_check_host'), \
                mock.patch('urllib.request.OpenerDirector.open', return_value=FakeResponse(b'[{"a": 1}]')):
            self.assertEqual(actor_main.fetch_records(SOURCE), [{'a': 1}])

    def test_rejects_too_large_source(self):
        big = b'[' + b' ' * (actor_main.MAX_BYTES + 5) + b']'
        with mock.patch.object(actor_main, '_check_host'), \
                mock.patch('urllib.request.OpenerDirector.open', return_value=FakeResponse(big)):
            with self.assertRaises(actor_main.InputError):
                actor_main.fetch_records(SOURCE)


if __name__ == '__main__':
    unittest.main()

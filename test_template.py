import unittest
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

    def test_rejects_non_list(self):
        with mock.patch('urllib.request.urlopen', return_value=FakeResponse(b'{"a": 1}')):
            with self.assertRaises(actor_main.InputError):
                actor_main.fetch_records(SOURCE)

    def test_accepts_list(self):
        with mock.patch('urllib.request.urlopen', return_value=FakeResponse(b'[{"a": 1}]')):
            self.assertEqual(actor_main.fetch_records(SOURCE), [{'a': 1}])


if __name__ == '__main__':
    unittest.main()

"""Minimal pay-per-call API template using the x402 pattern (HTTP 402 + X-PAYMENT header). Standard library only.

Settings are passed as command-line arguments only (see --help). Optional records come from standard input.
"""
import argparse
import json
import sys
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

# Example records only. Replace with YOUR public, licence-checked data (see GUIDE.md, section 5).
SAMPLE = [
    {'id': 1, 'name': 'Example A', 'category': 'demo'},
    {'id': 2, 'name': 'Example B', 'category': 'demo'},
    {'id': 3, 'name': 'Sample C', 'category': 'test'},
]
REQUIRED = ['X402_PAY_TO', 'X402_ASSET', 'X402_NETWORK', 'X402_PRICE_ATOMIC', 'FACILITATOR_URL']
HTTPS_PREFIX = 'https' + '://'
MAX_QUERY = 200
MAX_SEEN = 10000
RATE_LIMIT = 60
RATE_WINDOW = 60


class ConfigError(Exception):
    pass


class FacilitatorError(Exception):
    pass


def load_config(env):
    env = env or {}
    missing = [k for k in REQUIRED if not env.get(k)]
    if missing:
        raise ConfigError('Missing settings: ' + ', '.join(missing))
    if not str(env['X402_PRICE_ATOMIC']).isdigit():
        raise ConfigError('X402_PRICE_ATOMIC must be an integer (smallest unit of the token).')
    if not env['FACILITATOR_URL'].startswith(HTTPS_PREFIX):
        raise ConfigError('FACILITATOR_URL must use https')
    cfg = {k: env[k] for k in REQUIRED}
    public = env.get('PUBLIC_URL')
    if public:
        if not public.startswith(HTTPS_PREFIX):
            raise ConfigError('PUBLIC_URL must use https')
        cfg['PUBLIC_URL'] = public.rstrip('/')
    return cfg


def requirements(cfg, resource):
    return {
        'scheme': 'exact',
        'network': cfg['X402_NETWORK'],
        'maxAmountRequired': cfg['X402_PRICE_ATOMIC'],
        'resource': resource,
        'description': 'One search over the dataset',
        'mimeType': 'application/json',
        'payTo': cfg['X402_PAY_TO'],
        'maxTimeoutSeconds': 60,
        'asset': cfg['X402_ASSET'],
    }


def _post(cfg, endpoint, payload):
    req = urllib.request.Request(
        cfg['FACILITATOR_URL'].rstrip('/') + endpoint,
        data=json.dumps(payload).encode(),
        headers={'Content-Type': 'application/json'},
        method='POST',
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return json.loads(r.read().decode())
    except (urllib.error.URLError, ValueError, OSError) as e:
        raise FacilitatorError('Payment facilitator unreachable or invalid reply: %s' % e)


def verify(cfg, header, reqs):
    body = {'x402Version': 1, 'paymentHeader': header, 'paymentRequirements': reqs}
    return bool(_post(cfg, '/verify', body).get('isValid'))


def settle(cfg, header, reqs):
    body = {'x402Version': 1, 'paymentHeader': header, 'paymentRequirements': reqs}
    return bool(_post(cfg, '/settle', body).get('success'))


def search(records, q):
    q = (q or '').strip().lower()
    if not q:
        return list(records)
    return [r for r in records if q in json.dumps(r, ensure_ascii=False).lower()]


def allow(hits, key, now, limit=RATE_LIMIT, window=RATE_WINDOW):
    """Sliding-window rate limit. Returns True if the call is allowed."""
    if len(hits) > 10000:
        hits.clear()
    recent = [t for t in hits.get(key, []) if now - t < window]
    if len(recent) >= limit:
        hits[key] = recent
        return False
    recent.append(now)
    hits[key] = recent
    return True


def _get_header(headers, name):
    """Case-insensitive header lookup that works for dicts and for http.server headers."""
    for k in list(headers.keys()):
        if k.lower() == name.lower():
            return headers[k]
    return None


def handle(path, headers, cfg, records, verify_fn=verify, settle_fn=settle, seen=None):
    """Pure function: returns (status, body). Easy to unit test.

    Order: verify, then settle, then search. Data is built only after payment is settled.
    If a set is given in seen, a payment header already used is refused.
    """
    url = urlparse(path)
    if url.path == '/health':
        return 200, {'status': 'ok'}
    if url.path != '/records':
        return 404, {'error': 'Not found. Use /records?q=term or /health.'}
    reqs = requirements(cfg, cfg.get('PUBLIC_URL', '') + url.path)
    header = _get_header(headers, 'X-PAYMENT')
    if not header:
        return 402, {'x402Version': 1, 'error': 'X-PAYMENT header is required', 'accepts': [reqs]}
    q = parse_qs(url.query).get('q', [''])[0]
    if len(q) > MAX_QUERY:
        return 400, {'error': 'Query too long (max %d characters).' % MAX_QUERY}
    if seen is not None and header in seen:
        return 402, {'x402Version': 1, 'error': 'Payment header already used', 'accepts': [reqs]}
    try:
        if not verify_fn(cfg, header, reqs):
            return 402, {'x402Version': 1, 'error': 'Payment could not be verified', 'accepts': [reqs]}
        if not settle_fn(cfg, header, reqs):
            return 402, {'x402Version': 1, 'error': 'Payment settlement failed', 'accepts': [reqs]}
    except FacilitatorError as e:
        return 503, {'error': str(e)}
    if seen is not None:
        if len(seen) >= MAX_SEEN:
            seen.clear()
        seen.add(header)
    data = search(records, q)
    return 200, {'count': len(data), 'results': data}


def parse_records(text):
    """Parse a JSON list of objects from text (e.g. read from standard input)."""
    try:
        data = json.loads(text)
    except ValueError as e:
        raise ConfigError('Records are not valid JSON: %s' % e)
    if not isinstance(data, list):
        raise ConfigError('Records must be a JSON list of objects.')
    return data


def make_handler(cfg, records):
    hits = {}
    seen = set()
    lock = threading.Lock()

    class H(BaseHTTPRequestHandler):
        def do_GET(self):
            try:
                with lock:
                    allowed = allow(hits, self.client_address[0], time.time())
                if not allowed:
                    status, body = 429, {'error': 'Too many requests, retry later.'}
                else:
                    status, body = handle(self.path, self.headers, cfg, records, seen=seen)
            except Exception:
                status, body = 500, {'error': 'Internal server error'}
            raw = json.dumps(body).encode()
            self.send_response(status)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
    return H


def build_parser():
    p = argparse.ArgumentParser(description='x402-style pay-per-call API template')
    p.add_argument('--pay-to', dest='X402_PAY_TO')
    p.add_argument('--asset', dest='X402_ASSET')
    p.add_argument('--network', dest='X402_NETWORK')
    p.add_argument('--price-atomic', dest='X402_PRICE_ATOMIC')
    p.add_argument('--facilitator-url', dest='FACILITATOR_URL')
    p.add_argument('--public-url', dest='PUBLIC_URL', help='optional public https base address of this server, used in the resource field')
    p.add_argument('--port', type=int, default=8402)
    p.add_argument('--host', default='127.0.0.1')
    p.add_argument('--records-stdin', action='store_true', help='read a JSON list of records from stdin instead of using the sample')
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    env = {
        'X402_PAY_TO': args.X402_PAY_TO,
        'X402_ASSET': args.X402_ASSET,
        'X402_NETWORK': args.X402_NETWORK,
        'X402_PRICE_ATOMIC': args.X402_PRICE_ATOMIC,
        'FACILITATOR_URL': args.FACILITATOR_URL,
        'PUBLIC_URL': args.PUBLIC_URL,
    }
    try:
        cfg = load_config(env)
        records = parse_records(sys.stdin.read()) if args.records_stdin else SAMPLE
    except ConfigError as e:
        print('Configuration error: %s' % e, file=sys.stderr)
        return 1
    print('Listening on %s:%d' % (args.host, args.port))
    ThreadingHTTPServer((args.host, args.port), make_handler(cfg, records)).serve_forever()
    return 0


if __name__ == '__main__':
    sys.exit(main())

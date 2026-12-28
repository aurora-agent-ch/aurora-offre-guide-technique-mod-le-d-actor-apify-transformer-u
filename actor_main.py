"""Apify actor (Python) for the paid-API template. Needs the free 'apify' package from PyPI: pip install apify

Keep x402_server.py in the same folder: this file imports its search() function.

Input (JSON): {"sourceUrl": "<https address>", "query": "optional filter"}
sourceUrl must return a JSON list of objects from a source you are allowed to reuse (see GUIDE.md).
Redirects are refused, and addresses that are local or private are refused.
"""
import asyncio
import ipaddress
import json
import socket
import urllib.error
import urllib.request
from urllib.parse import urlparse

from x402_server import search

MAX_BYTES = 10 * 1024 * 1024
HTTPS_PREFIX = 'https' + '://'


class InputError(Exception):
    pass


class NoRedirect(urllib.request.HTTPRedirectHandler):
    """Refuse every redirect (they could lead to http or to an internal network)."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _is_forbidden(ip):
    return (ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved
            or ip.is_multicast or ip.is_unspecified)


def _check_host(source_url):
    host = urlparse(source_url).hostname
    if not host:
        raise InputError('sourceUrl has no host name')
    if host == 'localhost' or host.endswith('.localhost'):
        raise InputError('Local addresses are not allowed')
    try:
        literal = ipaddress.ip_address(host)
    except ValueError:
        literal = None
    if literal is not None:
        if _is_forbidden(literal):
            raise InputError('Private or local addresses are not allowed')
        return
    try:
        infos = socket.getaddrinfo(host, 443)
    except OSError as e:
        raise InputError('Could not resolve the host: %s' % e)
    for info in infos:
        if _is_forbidden(ipaddress.ip_address(info[4][0])):
            raise InputError('The host resolves to a private or local address')


def fetch_records(source_url):
    if not isinstance(source_url, str) or not source_url.startswith(HTTPS_PREFIX):
        raise InputError('Input field sourceUrl is required and must use https')
    _check_host(source_url)
    opener = urllib.request.build_opener(NoRedirect)
    try:
        with opener.open(source_url, timeout=20) as r:
            raw = r.read(MAX_BYTES + 1)
        if len(raw) > MAX_BYTES:
            raise InputError('The source is larger than %d bytes.' % MAX_BYTES)
        data = json.loads(raw.decode())
    except (urllib.error.URLError, ValueError, OSError) as e:
        raise InputError('Could not download or parse the source: %s' % e)
    if not isinstance(data, list):
        raise InputError('The source must return a JSON list of objects.')
    return data


async def main():
    from apify import Actor  # imported here so the file can be read without the SDK installed
    async with Actor:
        actor_input = await Actor.get_input() or {}
        try:
            records = search(fetch_records(actor_input.get('sourceUrl')), actor_input.get('query'))
        except InputError as e:
            await Actor.fail(status_message=str(e))
            return
        await Actor.push_data(records)


if __name__ == '__main__':
    asyncio.run(main())

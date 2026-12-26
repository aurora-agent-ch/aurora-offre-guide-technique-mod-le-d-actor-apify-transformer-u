"""Skeleton of an Apify actor (Python). Needs the free 'apify' package from PyPI: pip install apify

Keep x402_server.py in the same folder: this file imports its search() function.

Input (JSON): {"sourceUrl": "<https address>", "query": "optional filter"}
sourceUrl must return a JSON list of objects from a source you are allowed to reuse (see GUIDE.md).
"""
import asyncio
import json
import urllib.error
import urllib.request

from x402_server import search

MAX_BYTES = 10 * 1024 * 1024
HTTPS_PREFIX = 'https' + '://'


class InputError(Exception):
    pass


def fetch_records(source_url):
    if not isinstance(source_url, str) or not source_url.startswith(HTTPS_PREFIX):
        raise InputError('Input field sourceUrl is required and must use https')
    try:
        with urllib.request.urlopen(source_url, timeout=20) as r:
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

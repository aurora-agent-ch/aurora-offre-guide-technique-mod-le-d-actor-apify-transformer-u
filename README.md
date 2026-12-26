# Paid-API template: x402 endpoint + Apify actor skeleton

A small starter kit to turn a public data source into a pay-per-call API that developers and AI agents can call. It includes a written guide (`GUIDE.md`), a standard-library Python endpoint that answers HTTP 402 until a payment is verified (`x402_server.py`), an Apify actor skeleton (`actor_main.py`) and unit tests (`test_template.py`).

<!-- aurora:vente -->
## Buy

**[Buy this product: 10.00 USD](https://buy.stripe.com/14A14ngFr9K6acl5Qh9IQ01)** (one-time payment, handled by Stripe)

The files are public in this repository, so you can read them before you buy. See [what you get](VENTE.md) and [terms of sale](CONDITIONS.md). Questions or a problem with a purchase: open an issue here.
<!-- /aurora:vente -->

## Install
Python 3.9 or newer. Nothing to install for the endpoint and the tests. For the actor only: `pip install apify`.

## Test
`python -m unittest discover -s .`

The tests use fake payment checks; they never contact a real facilitator or move money.

## Run the endpoint
Settings are passed as command-line arguments (no key goes in the code):
`python x402_server.py --pay-to ADDRESS --asset ASSET --network NETWORK --price-atomic 10000 --facilitator-url FACILITATOR_ADDRESS`
The facilitator address must use https. Optional: `--port` (default 8402), `--host` (default 127.0.0.1), and `--records-stdin` to read your own JSON list of records from standard input, for example `python x402_server.py ... --records-stdin < mydata.json`. Without `--records-stdin` the three fake sample rows are served. With missing settings it stops with a clear message.
Routes: `GET /health` (free), `GET /records?q=term` (paid per call).

## Pay per call for agents and developers
A caller (a developer's script or an AI agent) requests `/records`, receives HTTP 402 with the payment requirements, pays, and repeats the request with an `X-PAYMENT` header. Data is returned only after verification and settlement. See GUIDE.md section 8.

## Honest limits
- This code has not been executed by its author. Run the tests first.
- The x402 field names and facilitator routes follow the common pattern as understood by the author; they may differ from the current specification. Compare with the official documentation and test on a test network before accepting real payments.
- The bundled data is three fake example rows. You must bring your own legal data source.
- The actor skeleton is not a complete Apify project (the actor configuration, input schema and Dockerfile are described in the guide, not included).
- Basic server, no rate limiting, no HTTPS termination, no replay protection of its own: put it behind a reverse proxy or a host that provides HTTPS, and rely on the facilitator for payment checks.
- The compliance checklist is a working aid, not legal advice.

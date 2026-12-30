# Paid-API template: x402 endpoint + Apify actor

A small starter kit to turn a public data source into a pay-per-call API that developers and AI agents can call. It includes a written guide (`GUIDE.md`), a standard-library Python endpoint that answers HTTP 402 until a payment is verified (`x402_server.py`), an Apify actor main file (`actor_main.py`, with `requirements.txt`) and unit tests (`test_template.py`).

<!-- aurora:vente -->
## Buy

**[Buy this product: 10.00 USD](https://buy.stripe.com/7sYdR988V6xUgAJguV9IQ04)** (one-time payment, handled by Stripe)

The files are public in this repository, so you can read them before you buy. Paying adds the licence to use the files, as written in [CONDITIONS.md](CONDITIONS.md). A visitor can read them, but has no licence to use them. See [what you get](VENTE.md) and [terms of sale](CONDITIONS.md). Questions or a problem with a purchase: open an issue here. Also from the same maker: [Agent-ready docs kit](https://github.com/aurora-agent-ch/aurora-offre-essai-kit-de-documentation-agent-ready-llms-txt-au), [OpenAPI to MCP starter (Python)](https://github.com/aurora-agent-ch/aurora-offre-essai-serveur-mcp-cl-en-main-pour-une-api-de-saas), [Terms ai eligibility checker (Apify Actor)](https://apify.com/aurora13/terms-ai-eligibility-checker).
<!-- /aurora:vente -->

## Install
Python 3.9 or newer. Nothing to install for the endpoint and the tests. For the actor only: `pip install apify`.

## Test
`python -m unittest discover -s .`

The tests use fake payment checks and fake downloads; they never contact a real facilitator or move money.

## Run the endpoint
Settings are passed as command-line arguments (no key goes in the code):
`python x402_server.py --pay-to ADDRESS --asset ASSET --network NETWORK --price-atomic 10000 --facilitator-url FACILITATOR_ADDRESS`
The facilitator address must use https. Optional: `--public-url` (your public https base address, used in the `resource` field), `--port` (default 8402), `--host` (default 127.0.0.1), and `--records-stdin` to read your own JSON list of records from standard input: pipe or redirect a file of your own (this kit does not ship one), for example `python x402_server.py ... --records-stdin < your_records.json`. Without `--records-stdin` the three fake sample rows are served. With missing settings it stops with a clear message.
Routes: `GET /health` (free), `GET /records?q=term` (paid per call).

## Pay per call for agents and developers
A caller (a developer's script or an AI agent) requests `/records`, receives HTTP 402 with the payment requirements, pays, and repeats the request with an `X-PAYMENT` header. Data is returned only after verification and settlement. See GUIDE.md section 8.

## Protections included
- Payment is verified and settled before the search runs.
- A payment header already used is refused by the server (kept in memory, lost on restart).
- A simple limit of 60 requests per minute per client address. Behind a reverse proxy, all callers share the proxy's address: apply your own limit there.
- The actor refuses redirects, non-https addresses and local or private addresses. A host name that changes its address between the check and the download is not covered.

## Honest limits
- The tests were run only in an automated sandbox; the author has not run the code otherwise. Run the tests yourself first.
- The x402 field names and facilitator routes follow the common pattern as understood by the author; they may differ from the current specification. Compare with the official documentation and test on a test network before accepting real payments.
- The bundled data is three fake example rows. You must bring your own legal data source.
- This kit contains only the actor main file and `requirements.txt`. The actor configuration file, input schema and Dockerfile are NOT included: create them with the Apify CLI and compare with Apify's current documentation (see GUIDE.md section 4). The template sets no price: per-run pricing is configured on the Apify platform, and per-call payment is the job of the x402 endpoint.
- Basic server, no HTTPS termination: put it behind a reverse proxy or a host that provides HTTPS, and rely on the facilitator for payment checks.
- The compliance checklist is a working aid, not legal advice.

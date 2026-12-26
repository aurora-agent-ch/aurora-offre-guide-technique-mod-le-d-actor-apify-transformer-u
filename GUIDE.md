# From a public data source to a paid API: step-by-step guide

This guide goes with the template files in this repository: `x402_server.py` (pay-per-call endpoint), `actor_main.py` (Apify actor skeleton) and `test_template.py` (tests). None of it has been run by the author yet: run the tests yourself first (section 2).

## 1. The idea in one paragraph
Pick a data source you are legally allowed to reuse, wrap it in a small API, and charge per call. You can sell it two ways: (a) as an Apify actor, where the platform handles runs and billing; (b) as your own HTTP endpoint using the x402 pattern, where a request without payment gets HTTP 402 and payment requirements, and a request with a valid `X-PAYMENT` header gets the data. Offering both reduces dependence on a single platform.

## 2. Set up and test
1. Python 3.9+ is required. No paid dependency.
2. Run `python -m unittest discover -s .` in the folder. All tests must pass before you change anything.
3. Optional: `pip install apify` only if you build the actor.

## 3. The x402 endpoint (`x402_server.py`)
Flow implemented:
1. Client calls `GET /records?q=term` with no payment: server answers 402 with a JSON body listing what it accepts (`accepts`: network, asset, amount, payTo).
2. Client pays and retries with an `X-PAYMENT` header.
3. Server asks a payment facilitator to `/verify`, then `/settle`. Data is returned only if both succeed.
4. If the facilitator is unreachable the server answers 503 and returns no data.

Configuration is by command-line arguments only (never write keys in code): `--pay-to` (your receiving address), `--asset`, `--network`, `--price-atomic` (integer, smallest token unit), `--facilitator-url` (must use https). Optional: `--port`, `--host`, and `--records-stdin` to read a JSON list of objects from standard input.

Important: the x402 specification and facilitators evolve. Before going live, compare the field names in `requirements()`, `verify()` and `settle()` with the current official x402 documentation and your chosen facilitator's documentation, and adjust. Test on a test network first. The `resource` field here is the path only; use your full public address if your facilitator requires it.

## 4. The Apify actor (`actor_main.py`)
The skeleton reads an input (`sourceUrl`, `query`), downloads a JSON list over https, filters it and pushes the rows to the dataset. Around it you still need the standard actor files (the actor configuration file, an input schema and a Dockerfile). The simplest way is to create a new Python actor with the Apify CLI, then replace its main file with `actor_main.py` and keep `x402_server.py` next to it. Follow Apify's current documentation for pricing and publishing options.

## 5. Compliance checklist (do this BEFORE selling)
Tick every line, in writing, for your data source:
- [ ] Licence: the data is under a licence or terms that allow reuse and commercial use. Keep the licence name and the page where you read it.
- [ ] Attribution: if the licence requires credit, your API response or docs include it.
- [ ] Site terms: the website's terms of service do not forbid automated access or resale. If unclear, use an official API, an open-data portal, or ask the owner in writing.
- [ ] Crawling rules and rate limits (the site's robot exclusion file, if any) are respected; you do not bypass logins, paywalls, CAPTCHAs or other access controls.
- [ ] No personal data: no names, emails, phone numbers, addresses of private individuals, or anything that identifies a person. If a field might, drop it.
- [ ] Database rights: in some jurisdictions a database is protected even when its items are not. Check this for your source.
- [ ] Accuracy: your docs state where the data comes from, how fresh it is, and that you do not guarantee accuracy.
- [ ] Your own obligations: taxes, terms of sale and a contact address for complaints and takedown requests.
If one box cannot be ticked, do not sell that source. This list is a working aid, not legal advice.

## 6. Documentation template for your own API
Copy this into your product page:
- **What it returns:** one sentence and one example response.
- **Source and licence:** name, link, licence, date of last update.
- **Endpoint:** `GET /records?q=term`.
- **Price:** amount per call and the accepted network/asset.
- **Errors:** 402 payment needed or failed; 404 unknown path; 503 payment service unavailable (retry later, you are not charged because nothing is settled).
- **Limits:** rate limits, freshness, no accuracy guarantee.
- **Contact:** an email for support and takedown.

## 7. Before you charge anyone
Run the tests; call your endpoint yourself on a test network; read the compliance list again; write your terms; publish a small version first.

## 8. Pay per call for AI agents and developers
The 402 flow lets a program pay per call without an account or subscription, which suits AI agents and scripts:
1. The caller requests the endpoint and reads the 402 body: `accepts` gives network, asset, amount and `payTo`.
2. The caller (or its wallet tool) makes the payment as the requirements describe and builds the payment header.
3. The caller repeats the same request with `X-PAYMENT`. On success it receives `count` and `results`.
4. On 402 after a payment, nothing was served: read the `error` field. On 503, retry later.
For developers, document in your API page the price per call, the accepted network and asset, and one example request and response. For agents, keep responses small and structured (JSON) and the error messages explicit, so that a program can decide what to do. Because Apify offers its own per-run billing, you can list the same data there for callers who prefer a platform. Follow the current x402 and Apify documentation for client details, which this template does not implement.

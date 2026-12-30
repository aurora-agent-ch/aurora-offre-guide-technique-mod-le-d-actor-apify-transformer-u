# Turn a public data source into a paid API: guide + starter repo

**Price: 10 USD, one-time.**

## The promise
A step-by-step guide and a small, readable code template that show how to expose a public data source as a pay-per-call API, both as an Apify actor and as an x402-style HTTP endpoint, with a compliance checklist so you check the legal side before you sell. It covers pay-per-call for developers and AI agents.

## Who it is for
Developers and no-code builders who already have a script or a data idea and want the plumbing (payment requirement, documentation, structure) laid out. Basic Python reading skills help.

## What is included
- `GUIDE.md`: the full walkthrough, from the idea to a documented API, including a section on calls by agents and developers.
- `x402_server.py`: standard-library Python endpoint returning HTTP 402 with payment requirements, then verifying and settling through a facilitator you choose; configured only by command-line arguments.
- `actor_main.py`: Apify actor skeleton.
- `test_template.py`: unit tests (`python -m unittest discover -s .`).
- Compliance checklist (data licence, website terms, no personal data) and an API documentation template, both inside the guide.
- README and terms.

## Frequently asked questions
**Does it include a data source?** No. It includes three fake example rows. You choose a source you are allowed to reuse; the checklist helps you decide.

**Will it make me money?** No promise. It saves you plumbing work; demand for your particular data is up to you.

**Is it a full Apify project?** No. It is the main file plus explanations of the surrounding files you create with Apify's tools.

**Do I need a paid service?** The code needs none. Apify, a payment facilitator, hosting and a crypto wallet may have their own terms and fees.

**Is the x402 part ready to use as is?** It is an untested template. The x402 specification evolves, so the guide asks you to compare it with the current official documentation and test on a test network first.

**Is this legal advice?** No.

## Limits
Its tests were run in an automated sandbox before publication, and it has not been run against a real site or a real payment; run the tests yourself. Requires Python 3.9+. No support beyond the issues of this repository. See CONDITIONS.md for refunds.

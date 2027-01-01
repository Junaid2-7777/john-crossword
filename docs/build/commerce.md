# Clues from deals and products

[The writer](../../creator/commerce.py) extracts a relationship within one sentence. It binds the subject to the action, number, unit and qualifier. A target stays a target, an announced plan stays a proposal and a service recovery describes what the affected customer said. Details from other transactions in the same article cannot fill an empty field.

Financial rules skip disputed, revised or unverified figures. Title case is lowered only for ordinary words found in lower case in the report, so some capitalisation can survive. The usual [answer and evidence checks](news.md) then require a supported term, a source span and a clue clear of its own answer. When the same clue would describe two different answers in one story, neither is offered.

## Examples from the complete practice dates

The editor retained 19 wordings from this writer across 11–20 December 2026. These examples adapt credited AllIndia.news text under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The dates matter. The first Atomberg clue reports an offer size and the second reports demand at the close.

| December | Clue | Answer and article |
| --- | --- | --- |
| 11 | Recipient of ₹50 crore in a Series A round led by Elevation Capital | [ZFUNDS](https://allindia.news/news/zfunds-raises-50-cr-in-series-a-led-by-elevation-capital/) |
| 12 | Name before Technologies on the Rs 1,329.57 crore IPO | [ATOMBERG](https://allindia.news/news/atomberg-ipo-gets-strong-retail-bids-oyo-opens-slow/) |
| 16 | IPO issuer with about 132 times subscription | [ATOMBERG](https://allindia.news/news/atomberg-and-oyo-ipos-close-with-132-times-and-1-89-times/) |
| 16 | Microsoft cloud service in IndiGo's outage update | [AZURE](https://allindia.news/news/indigo-flights-return-to-normal-after-azure-outage-cancelled-hundreds/) |
| 16 | Group proposing home and away jerseys and 2008 retro kits for IPL 2027 (abbr.) | [BCCI](https://allindia.news/news/bcci-proposes-home-and-away-jerseys-and-2008-retro-kits-for-ipl/) |
| 16 | Name before Ventures on a second fund targeting ₹1,000 crore | [GROWTHCAP](https://allindia.news/news/growthcap-ventures-starts-1-000-crore-fund-for-deep-tech-ai/) |
| 18 | Before AMC on a private credit fund closed at more than ₹1,800 crore (abbr.) | [HDFC](https://allindia.news/news/hdfc-amc-closes-first-private-credit-fund-at-over-1-800-crore/) |

[Tests](../../tests/test_commerce.py) include misleading secondary subjects, conditional announcements, a denial, omitted qualifiers, incomplete names, a government partner, a trial and a brand. These targeted rules will miss other common ways to express the same events. They validate what the publisher reported and do not independently verify the underlying transaction.

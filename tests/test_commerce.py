"""A company, transaction and amount must stay attached to the same event."""

import unittest

from creator import commerce


def _drafts(word, sentence, *, title=None, topic="current_affairs", kind="name"):
    article = {"body": sentence, "title": title or "Markets and services", "topic": topic}
    drafts = commerce.propose(article, {"answer": word.upper(), "kind": kind})
    for draft in drafts:
        if not any(draft["evidence"] in article[k] for k in ("title", "body")):
            raise AssertionError("Evidence outside the article")
    return [d["clue"] for d in drafts]


class CommerceTests(unittest.TestCase):
    def test_issuer_and_qualifier_come_from_the_same_offer(self):
        text = (
            "Aster Technologies' IPO closed with about 31 times subscription, while Lune's shares fell."
        )
        self.assertEqual(_drafts("Aster", text), ["IPO issuer with about 31 times subscription"])
        self.assertFalse(_drafts("Lune", text))
        self.assertFalse(_drafts("Aster", text + " Sources differ on the subscription figures."))
        self.assertFalse(_drafts("Aster", text.replace("about", "reportedly")))
        self.assertFalse(_drafts("Aster", text.replace("subscription", "as many bids as last year")))

    def test_a_fund_target_is_not_a_fund_close(self):
        text = "Cedar Ventures opened its second growth fund with a target corpus of $50 million."
        self.assertEqual(
            _drafts("Cedar", text),
            ["Name before Ventures on a second growth fund targeting $50 million"],
        )
        self.assertFalse(_drafts("Cedar", text.replace("target ", "")))
        closed = "Cloud AMC closed its first private debt fund at over $20 million."
        self.assertFalse(_drafts("Cloud", closed))
        self.assertIn(
            "closed at over $20 million", _drafts("Cloud", closed.replace("private debt", "debt"))[0]
        )
        self.assertFalse(_drafts("Cloud", closed.replace("closed", "aims to close")))

    def test_subsidiary_and_venture_round(self):
        text = "Cobalt has raised $5 million in a pre-Series A round led by Littoral VC."
        self.assertEqual(
            _drafts("Cobalt", text),
            ["Recipient of $5 million in a pre-Series A round led by Littoral VC"],
        )
        self.assertFalse(_drafts("Cobalt", text.replace("has raised", "could raise")))
        self.assertFalse(
            _drafts("Cobalt", text.replace("Littoral VC.", "Littoral and two other firms."))
        )
        text = "Mistral India Ltd opened its ₹10 crore initial public offering on Friday."
        self.assertEqual(_drafts("Mistral", text), ["Name before India on the ₹10 crore IPO"])

    def test_an_outage_blames_neither_party(self):
        text = "Avion reported its flights were back to normal after a NewCo Cirrus cloud outage."
        self.assertEqual(
            _drafts("Avion", text), ["Company reporting normal flights after a NewCo Cirrus outage"]
        )
        self.assertEqual(_drafts("Cirrus", text), ["NewCo cloud service in Avion's outage update"])
        self.assertFalse(_drafts("Cirrus", text.replace("were", "were not")))
        self.assertFalse(_drafts("Avion", text, topic="entertainment"))

    def test_a_proposal_does_not_become_an_approval(self):
        text = "DCC proposes bonus points for City League 2028"
        self.assertEqual(
            _drafts("DCC", text, title=text, topic="sports", kind="abbreviation"),
            ["Group proposing bonus points for City League 2028 (abbr.)"],
        )
        self.assertFalse(_drafts("DCC", text, title=text.replace("proposes", "approves")))
        self.assertFalse(_drafts("DCC", text, title=text + " after talks"))
        self.assertFalse(_drafts("DCC", text, title=text + "?"))

    def test_state_and_partner_must_both_be_explicit(self):
        text = "Assam signed an MoU with the Union Bank for road construction."
        self.assertEqual(
            _drafts("Assam", text), ["State signing an MoU with the Union Bank for road construction"]
        )
        self.assertFalse(_drafts("Cedar", text.replace("Assam", "Cedar")))

    def test_pilot_and_brand_are_distinct(self):
        text = "Nexus launched a trial version of Civic Map on the City Services portal."
        self.assertEqual(
            _drafts("Nexus", text), ["Group piloting Civic Map on the City Services portal"]
        )
        brand = "Stereo has introduced SONO, a new audio brand, with four Bell speakers."
        self.assertEqual(
            _drafts("SONO", brand, kind="abbreviation"),
            ["Stereo's audio brand launched with four Bell speakers (in caps)"],
        )
        self.assertFalse(_drafts("SONO", brand.replace("introduced", "not introduced")))


if __name__ == "__main__":
    unittest.main()

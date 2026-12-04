import unittest

from findings.code import parse_section
from findings.text import formulas, mask_quotes, names, olrc_href, scope_words, section_id, subsection_before

NS = 'xmlns="http://xml.house.gov/schemas/uslm/1.0"'
XML = f'''<section {NS} identifier="/us/usc/t42/s2000e–2"><num value="2000e–2">§ 2000e–2.</num><heading> Unlawful employment practices</heading>
<subsection identifier="/us/usc/t42/s2000e–2/a"><num value="a">(a)</num><heading> Employer practices</heading><content>It shall be...</content></subsection>
<subsection identifier="/us/usc/t42/s2000e–2/k"><num value="k">(k)</num><heading> Burden of proof</heading><content>...</content></subsection>
<sourceCredit>(<ref href="/us/pl/88/352/s703">Pub. L. 88–352, title VII, § 703</ref>, July 2, 1964, <ref href="/us/stat/78/255">78 Stat. 255</ref>; <ref href="/us/pl/92/261/s8/a">Pub. L. 92–261, § 8(a)</ref>; <ref href="/us/pl/102/166/s105/a">Pub. L. 102–166, title I, §§ 105(a)</ref>.)</sourceCredit>
<notes><note topic="amendments" id="n1"><heading>Amendments</heading>
<p>1991—Subsec. (k). <ref href="/us/pl/102/166/s105/a">Pub. L. 102–166, § 105(a)</ref>, added subsec. (k).</p>
<p>1972—Subsec. (a)(2). <ref href="/us/pl/92/261/s8/a">Pub. L. 92–261, § 8(a)</ref>, inserted “or applicants for employment” after “his employees”.</p>
</note>
<note topic="miscellaneous" id="n2"><heading>Findings</heading><p><ref href="/us/pl/111/2/s2">Pub. L. 111–2, § 2</ref>, provided that: <quotedContent origin="/us/pl/111/2/s2">“Congress finds the following: …”</quotedContent></p></note>
</notes></section>'''


class TextTests(unittest.TestCase):
    def test_olrc_href(self):
        self.assertEqual(olrc_href("/us/pl/102/166/tI/s105/b"), "/us/pl/102/166/s105/b")
        self.assertEqual(olrc_href("/us/pl/117/103/dW/tXIII/s1314"), "/us/pl/117/103/dW/s1314")
        self.assertEqual(section_id("/us/pl/102/166/tI/s105/b"), "/us/pl/102/166/tI/s105")

    def test_formulas_skip_quotations(self):
        t = "SEC. 4. Section 2 is amended by adding “The Congress finds that the sky is blue.”"
        self.assertEqual(formulas(t), [])
        self.assertEqual(formulas("SEC. 2. FINDINGS. The Congress finds that— (1) x")[0][0], "findings")
        self.assertEqual(formulas("The purposes of this Act are— (1) to provide")[0][0], "purposes")
        self.assertEqual(formulas("For purposes of this title, the term")[:1], [])
        self.assertEqual(formulas("(b) No statements other than the memorandum shall be considered legislative history of")[0][0],
                         "legislative-history")

    def test_scope_and_names(self):
        self.assertEqual(scope_words("Nothing in this Act is intended to; “this title”"), ["act"])
        n = names("the broad application of title IX of the Education Amendments of 1972 and title VI of the Civil Rights Act of 1964")
        self.assertIn("IX", n)
        self.assertIn("VI", n)
        self.assertNotIn("act", n)
        self.assertEqual(names("amend the Civil Rights Act of 1964")["act"], "Civil Rights Act of 1964")

    def test_subsection_before(self):
        t = "SEC. 105. BURDEN. (a) Section 703 is amended “(k) ...”. (b) No statements other than"
        self.assertEqual(subsection_before(t, t.index("No statements")), "b")
        t = "(a) The term. (b) The term “employer” means, under subsection (a) of section 716, persons: Provided, That it shall be the policy"
        self.assertEqual(subsection_before(t, t.index("it shall")), "b")

    def test_mask(self):
        self.assertEqual(len(mask_quotes("a “b” c")), len("a “b” c"))


class CodeTests(unittest.TestCase):
    def test_parse_section(self):
        cs = parse_section({"identifier": "/us/usc/t42/s2000e–2", "num": "§ 2000e–2.",
                            "heading": "Unlawful employment practices", "source_credit": "(Pub. L. 88–352 …)", "xml": XML})
        self.assertEqual([p.identifier for p in cs.passages],
                         ["/us/usc/t42/s2000e–2", "/us/usc/t42/s2000e–2/a", "/us/usc/t42/s2000e–2/k"])
        self.assertEqual(cs.enacted_by, "/us/pl/88/352/s703")
        self.assertEqual(cs.amendments[0].subsecs, ["k"])
        self.assertTrue(cs.amendments[0].adds)
        self.assertEqual(cs.amendments[1].subsecs, ["a"])
        self.assertEqual(cs.notes[0].origins, ["/us/pl/111/2/s2"])


if __name__ == "__main__":
    unittest.main()


class StrayPeriodTest(unittest.TestCase):
    def test_s706(self):
        self.assertEqual(olrc_href("/us/pl/88/352/tVII/s.706"), "/us/pl/88/352/s706")

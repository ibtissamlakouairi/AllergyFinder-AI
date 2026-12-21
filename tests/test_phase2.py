import unittest
from unittest.mock import patch
import pymupdf
from services.http_client import Document, MenuFetchError, public_url, MenuClient
from services.menu_search import menu_links
from services.menu_extractor import extract_html, extract_pdf, extract_manual
from services.menu_scraper import collect_menu, demo_menu, manual_menu
from services.restaurants import demo_restaurants
from ai.preprocessing import clean_records, normalize
from ai.allergen_detection import AllergenDetector
from ai.recommendation import analyze_restaurants
from ai.evaluation import evaluate

PROFILE = {"allergens":["Lait","Arachides","Œufs"],"custom_allergens":"kiwi"}
HTML_MENU = '''<!doctype html><html><body>
<script type="application/ld+json">{"@type":"Menu","hasMenuSection":[{"@type":"MenuSection","hasMenuItem":[
{"@type":"MenuItem","name":"Pizza","description":"Tomate, mozzarella et basilic"},
{"@type":"MenuItem","name":"Sorbet","description":"Citron et sucre. Peut contenir des traces de lait."}]}]}</script>
</body></html>'''


class FakeClient:
    def __init__(self, pages):
        self.pages=pages
        self.urls=[]
    def fetch(self,url):
        self.urls.append(url)
        if url not in self.pages:
            raise MenuFetchError("Source non disponible")
        return self.pages[url]


class ExtractionTests(unittest.TestCase):
    def test_discovery(self):
        html='<a href="/menu.pdf">Notre carte</a><a href="/booking">Réservation</a><a href="/about">Contact</a>'
        self.assertEqual(menu_links(html,"https://example.com"),["https://example.com/menu.pdf"])

    def test_structured(self):
        rows=extract_html(HTML_MENU,"https://example.com/menu")
        self.assertEqual(len(rows),2)
        self.assertEqual(rows[0]["plat"],"Pizza")
        self.assertEqual(rows[0]["record_type"],"dish")

    def test_unstructured(self):
        html='<html><body><nav>Menu navigation</nav><main><p>Salade, tomate, vinaigrette</p></main></body></html>'
        self.assertEqual(extract_html(html,"https://example.com"),[])
        rows=extract_html(html,"https://example.com/menu",True)
        self.assertEqual(rows[0]["record_type"],"excerpt")
        self.assertNotIn("navigation",rows[0]["description"])

    def test_pdf(self):
        with pymupdf.open() as pdf:
            page=pdf.new_page()
            page.insert_text((40,40),"Pizza mozzarella et tomate")
            body=pdf.tobytes()
        rows=extract_pdf(body,"https://example.com/menu.pdf")
        self.assertIn("mozzarella",rows[0]["description"])
        self.assertEqual(rows[0]["page"],1)
        self.assertEqual(rows[0]["record_type"],"excerpt")

    def test_pdf_no_text(self):
        with pymupdf.open() as pdf:
            pdf.new_page()
            body=pdf.tobytes()
        self.assertEqual(extract_pdf(body,"https://example.com/menu.pdf"),[])

    def test_manual(self):
        rows=extract_manual("Pizza | Tomate, mozzarella\nNote du chef")
        self.assertEqual([r["record_type"] for r in rows],["dish","excerpt"])

    def test_public_url_reject_private(self):
        for url in ["http://127.0.0.1","http://[::1]","file:///etc/passwd",
                    "http://user:pass@example.com","http://example.com:8080"]:
            with self.assertRaises(MenuFetchError):
                public_url(url)

    def test_robots_forbidden(self):
        client=MenuClient()
        robots=Document("https://example.com/robots.txt",b"User-agent: *\nDisallow: /menu","text/plain")
        with patch.object(client,"_download",return_value=(200,robots)):
            with self.assertRaises(MenuFetchError):
                client._check_robots("https://example.com/menu")

    def test_website_to_menu(self):
        r={"id":"n/1","source":"openstreetmap","website":"https://example.com","menu_url":None}
        pages={"https://example.com":Document("https://example.com",b'<html><a href="/carte">Carte</a></html>',"text/html"),
            "https://example.com/carte":Document("https://example.com/carte",HTML_MENU.encode(),"text/html")}
        client=FakeClient(pages)
        result=collect_menu(r,client=client)
        self.assertEqual(result["state"],"available")
        self.assertEqual(len(result["records"]),2)
        self.assertEqual(client.urls,["https://example.com","https://example.com/carte"])

    def test_missing_real_menu_no_fake(self):
        result=collect_menu({"id":"demo-1","source":"openstreetmap"},client=FakeClient({}))
        self.assertEqual(result["state"],"unavailable")
        self.assertEqual(result["records"],[])
        with self.assertRaises(ValueError):
            demo_menu({"id":"demo-1","source":"openstreetmap"})


class NLPTests(unittest.TestCase):
    def setUp(self):
        self.detector=AllergenDetector(PROFILE)

    def test_normalize(self):
        self.assertEqual(normalize("ŒUFS et SÉSAME"),"oeufs et sesame")

    def test_deduplication(self):
        row={"plat":"Pizza","description":"Tomate et mozzarella","source_kind":"demo","record_type":"dish"}
        self.assertEqual(len(clean_records([row,row])),1)

    def test_known_and_custom(self):
        findings=self.detector.detect("Mozzarella, Œufs, cacahuètes et kiwi")
        self.assertEqual({f["allergene"] for f in findings if f["profil"]},
            {"Lait","Œufs","Arachides","Autre : kiwi"})

    def test_trace_and_absence_claim(self):
        findings=self.detector.detect("Peut contenir des traces de lait. Sans arachides.")
        self.assertTrue(any(f["allergene"]=="Lait" and f["contexte"]=="trace" for f in findings))
        self.assertTrue(any(f["allergene"]=="Arachides" and f["contexte"]=="absence_claim" for f in findings))

    def test_plant_milk_ambiguous(self):
        findings=self.detector.detect("lait de coco et beurre de cacao")
        self.assertTrue(findings)
        self.assertTrue(all(f["contexte"] == "ambiguous" for f in findings if f["allergene"]=="Lait"))

    def test_no_mention_is_not_safe(self):
        row={"plat":"Salade","description":"Tomates, huile et persil","record_type":"dish"}
        result=self.detector.analyze(row)
        self.assertEqual(result["status"],"not_mentioned")
        row["description"]="sauce maison"
        self.assertEqual(self.detector.analyze(row)["status"],"insufficient")

    def test_named_ingredient_without_description(self):
        result=self.detector.analyze({"plat":"Pizza mozzarella","description":"","record_type":"dish"})
        self.assertEqual(result["status"],"mention_detected")

    def test_excerpt_no_profile(self):
        row={"plat":"Extrait PDF 1","description":"Tomates, riz, persil","record_type":"excerpt"}
        self.assertEqual(self.detector.analyze(row)["status"],"insufficient")
        self.assertEqual(AllergenDetector({}).analyze(row)["status"],"no_profile")

    def test_nonmatching_substring(self):
        detector=AllergenDetector({"custom_allergens":"ail"})
        self.assertFalse(any(f["profil"] for f in detector.detect("détail")))

    def test_ranking_and_profile_change(self):
        rows=demo_restaurants(34,-6,1500)
        sources={r["id"]:demo_menu(r) for r in rows[:3]}
        analyzed=analyze_restaurants(rows,sources,PROFILE,1500)
        self.assertEqual(sum(r["analysis_status"]=="analyzed" for r in analyzed),3)
        self.assertTrue(all(r["recommendation_score"] is None for r in analyzed[3:]))
        self.assertTrue(all(0<=r["recommendation_score"]<=100 for r in analyzed[:3]))
        self.assertTrue(any(r["counts"]["mention_detected"]>0 for r in analyzed[:3]))
        empty=analyze_restaurants(rows,sources,{},1500)
        self.assertTrue(all(r["counts"]["mention_detected"]==0 for r in empty))

    def test_evaluation(self):
        report=evaluate([{"text":"mozarella et lait","expected":["Lait"]}])
        self.assertEqual(report["tp"],1)
        self.assertEqual(report["f1"],1.0)
        report=evaluate([{"text":"Tomate","expected":["Lait"]}])
        self.assertEqual(report["fn"],1)
        self.assertEqual(report["f1"],0.0)

    def test_unavailable(self):
        rows=demo_restaurants(34,-6,1500)
        result=analyze_restaurants(rows,{rows[0]["id"]:manual_menu("")},PROFILE,1500)
        first=next(r for r in result if r["id"]==rows[0]["id"])
        self.assertEqual(first["analysis_status"],"unavailable")
        self.assertIsNone(first["recommendation_score"])


if __name__ == "__main__":
    unittest.main()

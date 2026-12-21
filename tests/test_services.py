import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from services.geolocation import validate_coordinates, distance_km
from services.restaurants import create_query, parse_overpass, demo_restaurants, safe_url, search_nearby, RestaurantSearchError
from database.db import save_profile, load_profile, delete_profile
from services.carte import make_map


class GeoTests(unittest.TestCase):
    def test_coordinates(self):
        self.assertEqual(validate_coordinates("34","-6"), (34.0,-6.0))
        for invalid in [(91,0),(0,181),(float("nan"),0)]:
            with self.assertRaises(ValueError):
                validate_coordinates(*invalid)

    def test_haversine(self):
        self.assertEqual(distance_km(0,0,0,0),0)
        self.assertAlmostEqual(distance_km(0,0,0,1),111.195,places=2)


class RestaurantTests(unittest.TestCase):
    def test_query(self):
        self.assertIn('nwr["amenity"="restaurant"](around:1500,34.0000000,-6.0000000)',create_query(34,-6,1500))
        with self.assertRaises(ValueError):
            create_query(34,-6,99999)

    def test_parse(self):
        raw = {"elements":[
            {"type":"node","id":1,"lat":34.002,"lon":-6,"tags":{"name":"B","website":"https://example.com"}},
            {"type":"way","id":2,"center":{"lat":34.001,"lon":-6},"tags":{"name":"A","menu":"https://example.com/menu"}},
            {"type":"node","id":1,"lat":34.002,"lon":-6},
            {"type":"node","id":3},
            {"type":"node","id":4,"lat":36,"lon":-6}
        ]}
        rows=parse_overpass(raw,34,-6,1500)
        self.assertEqual([r["name"] for r in rows],["A","B"])
        self.assertEqual(rows[0]["menu_url"],"https://example.com/menu")
        self.assertIsNone(rows[0]["recommendation_score"])
        self.assertEqual(rows[0]["analysis_status"],"not_analyzed")

    def test_url(self):
        self.assertIsNone(safe_url("javascript:alert(1)"))
        self.assertIsNone(safe_url("https://username:password@example.com"))
        self.assertEqual(safe_url("www.example.com"),"https://www.example.com")

    def test_demo(self):
        rows=demo_restaurants(34,-6,1500)
        self.assertEqual(len(rows),5)
        self.assertTrue(all(r["source"]=="demo" and r["distance_km"]<=1.5 for r in rows))
        self.assertEqual([r["distance_km"] for r in rows],sorted(r["distance_km"] for r in rows))

    def test_api_mock(self):
        import requests
        with patch("requests.get") as get, patch("requests.post") as post:
            get.return_value.status_code = 200
            get.return_value.json.return_value={"elements":[]}
            post.return_value.status_code = 200
            post.return_value.json.return_value={"elements":[]}
            self.assertEqual(search_nearby(34,-6,1500),[])
        with patch("requests.get",side_effect=requests.Timeout), patch("requests.post",side_effect=requests.Timeout):
            with self.assertRaises(RestaurantSearchError):
                search_nearby(34,-6,1500)

    def test_incomplete_api(self):
        with patch("requests.get") as get, patch("requests.post") as post:
            get.return_value.status_code = 200
            get.return_value.json.return_value={"elements":[],"remark":"timeout"}
            post.return_value.status_code = 200
            post.return_value.json.return_value={"elements":[],"remark":"timeout"}
            with self.assertRaises(RestaurantSearchError):
                search_nearby(34,-6,1500)

    def test_map(self):
        data=demo_restaurants(34,-6,1500)
        html=make_map(34,-6,data,1500).get_root().render()
        self.assertIn("FICTIF", html)
        self.assertIn("Menu non analys",html)


class ProfileTests(unittest.TestCase):
    def test_save_load_delete(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/"test.sqlite3"
            self.assertEqual(load_profile(path),{"allergens":[],"custom_allergens":""})
            save_profile(["Lait","Œufs"],"Kiwi",path)
            self.assertEqual(load_profile(path),{"allergens":["Lait","Œufs"],"custom_allergens":"Kiwi"})
            save_profile(["Soja"],"",path)
            self.assertEqual(load_profile(path)["allergens"],["Soja"])
            delete_profile(path)
            self.assertEqual(load_profile(path)["allergens"],[])


if __name__ == "__main__":
    unittest.main()

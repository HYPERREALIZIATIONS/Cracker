"""Tests for Steam API parsing (network calls are mocked)."""

from __future__ import annotations

import unittest
from steam_helper import steam_api


STORESEARCH = {
    "items": [
        {"id": 10, "name": "Counter-Strike"},
        {"id": 20, "name": "Counter-Strike: Source"},
    ]
}

APPDETAILS = {
    "10": {
        "success": True,
        "data": {
            "name": "Counter-Strike",
            "type": "game",
            "is_free": False,
            "developers": ["Valve"],
            "publishers": ["Valve"],
            "genres": [{"id": 1, "description": "Action"}],
            "platforms": {"windows": True, "mac": False, "linux": True},
            "dlc": [100, 101],
        },
    }
}


class TestSteamApi(unittest.TestCase):
    def test_search_appid(self):
        orig = steam_api._get_json
        steam_api._get_json = lambda url: STORESEARCH
        try:
            results = steam_api.search_appid("counter")
        finally:
            steam_api._get_json = orig
        self.assertEqual(len(results), 2)
        self.assertEqual(results[0]["appid"], 10)
        self.assertEqual(results[0]["name"], "Counter-Strike")

    def test_get_appdetails(self):
        orig = steam_api._get_json
        steam_api._get_json = lambda url: APPDETAILS
        try:
            data = steam_api.get_appdetails(10)
        finally:
            steam_api._get_json = orig
        self.assertIsNotNone(data)
        self.assertEqual(data["name"], "Counter-Strike")

    def test_lookup_appid_resolves_dlc_names(self):
        orig = steam_api.get_appdetails

        def fake(appid, cc="US", l="english"):
            if appid == 10:
                return APPDETAILS["10"]["data"]
            return {"name": f"DLC {appid}"}

        steam_api.get_appdetails = fake
        try:
            summary = steam_api.lookup_appid(10, max_dlc_names=25)
        finally:
            steam_api.get_appdetails = orig
        self.assertEqual(summary["appid"], 10)
        self.assertEqual(len(summary["dlc"]), 2)
        self.assertEqual(summary["dlc_details"][0]["name"], "DLC 100")
        self.assertEqual(summary["genres"], ["Action"])
        self.assertTrue(summary["platforms"]["windows"])
        self.assertFalse(summary["platforms"]["mac"])

    def test_lookup_appid_respects_dlc_cap(self):
        details = dict(APPDETAILS["10"]["data"])
        details["dlc"] = list(range(200, 250))
        orig = steam_api.get_appdetails
        steam_api.get_appdetails = lambda appid, cc="US", l="english": details if appid == 10 else {"name": "x"}
        try:
            summary = steam_api.lookup_appid(10, max_dlc_names=3)
        finally:
            steam_api.get_appdetails = orig
        self.assertEqual(len(summary["dlc_details"]), 3)
        self.assertEqual(len(summary["dlc"]), 50)


if __name__ == "__main__":
    unittest.main()

"""Offline regression checks for the bundle builder and lookup."""
import copy
import io
import json
import unittest
from contextlib import redirect_stdout, redirect_stderr
from types import SimpleNamespace

from build_spec import build
from lookup_endpoint import cmd_show, load_spec


class MarketTests(unittest.TestCase):
    def test_enrichment_preserves_bundle_and_placement_tags(self):
        doc = {
            "openapi": "3.0.3", "servers": [{"url": "https://api.partner.market.yandex.ru"}],
            "paths": {"/orders": {
                "parameters": [{"name": "id", "in": "query"}],
                "post": {"tags": ["orders", "fbs", "trai"], "summary": "Orders"},
                "get": {"tags": ["orders"], "deprecated": True},
            }},
        }
        original = copy.deepcopy(doc)
        index = build(doc, "a" * 40)
        self.assertEqual(index, build(doc, "a" * 40))
        self.assertEqual(index.count("deprecated"), 1)
        self.assertEqual(doc["paths"]["/orders"]["post"].pop("x-ym-section"),
                         {"tag": "orders", "models": ["fbs", "trai"]})
        doc["paths"]["/orders"]["get"].pop("x-ym-section")
        doc.pop("x-source")
        self.assertEqual(doc, original)

    def test_unbundled_path_is_not_silently_skipped(self):
        doc = {"openapi": "3.0.3", "servers": [{"url": "https://api.partner.market.yandex.ru"}],
               "paths": {"/orders": {"$ref": "orders.yaml"}}}
        with self.assertRaises(ValueError):
            build(doc, "a" * 40)

    def test_current_stocks_method_inherits_security_and_rejects_wrong_verb(self):
        doc = load_spec()
        path = "/v4/businesses/{businessId}/offers/stocks/update"
        args = SimpleNamespace(path=path, method="POST")
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(cmd_show(doc, args), 0)
        op = json.loads(out.getvalue())["operations"]["POST"]
        self.assertFalse(op["deprecated"])
        self.assertEqual(op["security"], doc["paths"][path]["post"].get("security", doc["security"]))
        self.assertIn("offers", op["requestBody"]["content"]["application/json"]["schema"]["required"])
        args.method = "put"
        with redirect_stderr(io.StringIO()), redirect_stdout(io.StringIO()) as out:
            self.assertEqual(cmd_show(doc, args), 2)
        self.assertFalse(out.getvalue())


if __name__ == "__main__":
    unittest.main()

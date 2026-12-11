from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from x4good.seed import seed_x4good_database
from x4good.web_server import create_x4good_server, load_dotenv_file


class TestX4GoodPythonWebServer(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        load_dotenv_file(os.path.join(PROJECT_ROOT, ".env"))
        cls.tmp_dir = tempfile.TemporaryDirectory()
        cls.static_dir = os.path.join(cls.tmp_dir.name, "dist")
        os.makedirs(cls.static_dir, exist_ok=True)
        with open(os.path.join(cls.static_dir, "index.html"), "w", encoding="utf-8") as fh:
            fh.write("<!doctype html><html><body><div id='root'>X4Good Neo4j</div></body></html>")

        cls.server, cls.db = create_x4good_server(
            host="127.0.0.1",
            port=0,
            static_dir=cls.static_dir,
        )
        cls.port = cls.server.server_address[1]
        cls.base_url = f"http://127.0.0.1:{cls.port}"
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls) -> None:
        seed_x4good_database(cls.db)
        cls.server.shutdown()
        cls.server.server_close()
        cls.db.close()
        cls.tmp_dir.cleanup()

    def setUp(self) -> None:
        seed_x4good_database(self.db)

    def _get(self, path: str) -> tuple[int, str, str]:
        req = urllib.request.Request(f"{self.base_url}{path}", method="GET")
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                return resp.status, resp.headers.get("Content-Type", ""), resp.read().decode("utf-8")
        except urllib.error.HTTPError as exc:
            return exc.code, exc.headers.get("Content-Type", ""), exc.read().decode("utf-8")

    def _post_json(self, path: str, payload: dict) -> tuple[int, dict]:
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            f"{self.base_url}{path}",
            data=data,
            method="POST",
            headers={"Content-Type": "application/json"},
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read().decode("utf-8"))

    def test_health_and_static_index(self) -> None:
        status, ctype, body = self._get("/api/health")
        self.assertEqual(status, 200)
        self.assertIn("application/json", ctype)
        data = json.loads(body)
        self.assertEqual(data["runtime"], "python+neo4j")
        self.assertIn("Neo4j", data["engine"])
        self.assertGreater(data["nodes"], 0)
        self.assertGreater(data["edges"], 0)

        idx_status, idx_ctype, idx_body = self._get("/")
        self.assertEqual(idx_status, 200)
        self.assertIn("text/html", idx_ctype)
        self.assertIn("X4Good", idx_body)

    def test_path_traversal_is_blocked(self) -> None:
        status, _, body = self._get("/%2e%2e/.env")
        self.assertIn(status, (403, 404))
        self.assertNotIn("NEO4J_PASSWORD", body)

    def test_graph_cypher_recommendations_communities_and_export_api(self) -> None:
        g_status, _, g_body = self._get("/api/graph?viewerId=u1")
        self.assertEqual(g_status, 200)
        snap = json.loads(g_body)
        self.assertEqual(snap["schema"]["database_engine"], "Neo4j")
        self.assertGreater(len(snap["nodes"]), 0)
        self.assertGreater(len(snap["edges"]), 0)

        status, res = self._post_json(
            "/api/cypher",
            {
                "query": 'MATCH (u:User {id: "u1"})-[:FOLLOWS]->(:User)-[:LIKED]->(p:Post) WHERE NOT (u)-[:LIKED]->(p) RETURN DISTINCT p.id AS pid',
                "viewerId": "u1",
                "enforcePrivacy": True,
            },
        )
        self.assertEqual(status, 200)
        self.assertGreater(res["row_count"], 0)
        self.assertEqual(res["stats"]["engine"], "Neo4j")

        rec_status, _, rec_body = self._get("/api/recommendations/u1")
        self.assertEqual(rec_status, 200)
        rec = json.loads(rec_body)
        self.assertGreater(len(rec["content"]["items"]), 0)
        self.assertGreater(len(rec["friends"]["items"]), 0)
        self.assertGreater(len(rec["communities"]["items"]), 0)

        disc_status, _, disc_body = self._get("/api/communities/discover")
        self.assertEqual(disc_status, 200)
        disc = json.loads(disc_body)
        self.assertGreater(len(disc["clusters"]), 0)

        exp_status, _, exp_body = self._get("/api/export/cypher")
        self.assertEqual(exp_status, 200)
        self.assertIn("CREATE CONSTRAINT user_id_unique", exp_body)

    def test_ai_validation_rejects_empty_question(self) -> None:
        status, data = self._post_json("/api/ai/nl-to-cypher", {"question": "", "viewerId": "u1"})
        self.assertEqual(status, 400)
        self.assertIn("error", data)

    def test_ai_retries_and_falls_back_on_503(self) -> None:
        import io
        from unittest.mock import patch
        from x4good import ai_service

        called_urls = []

        class FakeResp:
            def __init__(self, body: str) -> None:
                self._body = body.encode("utf-8")

            def read(self) -> bytes:
                return self._body

            def __enter__(self) -> "FakeResp":
                return self

            def __exit__(self, *args: object) -> None:
                return None

        def fake_urlopen(req: urllib.request.Request, timeout: int = 30) -> FakeResp:
            called_urls.append(req.full_url)
            if "gemini-4-hydrogen" in req.full_url:
                raise urllib.error.HTTPError(
                    req.full_url,
                    503,
                    "Service Unavailable",
                    {},
                    io.BytesIO(b'{"error": {"message": "high demand"}}'),
                )
            return FakeResp(
                json.dumps(
                    {
                        "candidates": [
                            {
                                "content": {
                                    "parts": [
                                        {
                                            "text": json.dumps(
                                                {
                                                    "cypher": "MATCH (u:User) RETURN u.name",
                                                    "explanation": "Lista usuários.",
                                                }
                                            )
                                        }
                                    ]
                                }
                            }
                        ]
                    }
                )
            )

        with patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}), patch.object(
            ai_service.time, "sleep", return_value=None
        ), patch.object(urllib.request, "urlopen", side_effect=fake_urlopen):
            res = ai_service._call_gemini_json(
                "teste",
                "inst",
                {"type": "OBJECT", "properties": {"cypher": {"type": "STRING"}}},
            )
            self.assertEqual(res["cypher"], "MATCH (u:User) RETURN u.name")
            self.assertTrue(any("gemini-3.1-flash-lite" in u for u in called_urls))

    def test_ai_falls_back_on_read_timeout(self) -> None:
        from unittest.mock import patch
        from x4good import ai_service

        called_urls = []

        class FakeResp:
            def __init__(self, body: str) -> None:
                self._body = body.encode("utf-8")

            def read(self) -> bytes:
                return self._body

            def __enter__(self) -> "FakeResp":
                return self

            def __exit__(self, *args: object) -> None:
                return None

        def fake_urlopen(req: urllib.request.Request, timeout: int = 25) -> FakeResp:
            called_urls.append(req.full_url)
            if "gemini-4-hydrogen" in req.full_url:
                raise TimeoutError("The read operation timed out")
            return FakeResp(
                json.dumps(
                    {
                        "candidates": [
                            {
                                "content": {
                                    "parts": [
                                        {
                                            "text": json.dumps(
                                                {
                                                    "cypher": "MATCH (u:User) RETURN u.name",
                                                    "explanation": "Fallback após timeout.",
                                                }
                                            )
                                        }
                                    ]
                                }
                            }
                        ]
                    }
                )
            )

        with patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}), patch.object(
            ai_service.time, "sleep", return_value=None
        ), patch.object(urllib.request, "urlopen", side_effect=fake_urlopen):
            res = ai_service._call_gemini_json(
                "teste",
                "inst",
                {"type": "OBJECT", "properties": {"cypher": {"type": "STRING"}}},
            )
            self.assertEqual(res["cypher"], "MATCH (u:User) RETURN u.name")
            self.assertEqual(len(called_urls), 2)
            self.assertIn("gemini-4-hydrogen", called_urls[0])
            self.assertIn("gemini-3.1-flash-lite", called_urls[1])

    def test_ai_schema_context_includes_exact_node_properties_and_patterns(self) -> None:
        from x4good import ai_service

        snapshot = self.db.export_snapshot(viewer_id="u1")
        ctx = ai_service._build_schema_context(snapshot)
        self.assertIn(":Location", ctx)
        self.assertIn("city", ctx)
        self.assertIn("São Paulo", ctx)
        self.assertIn("(:User)-[:LOCATED_IN]->(:Location)", ctx)
        self.assertIn("(:Post)-[:HAS_TOPIC]->(:Topic)", ctx)

    def test_ai_falls_back_on_429_quota_per_model(self) -> None:
        import io
        from unittest.mock import patch
        from x4good import ai_service

        called_urls = []

        class FakeResp:
            def __init__(self, body: str) -> None:
                self._body = body.encode("utf-8")

            def read(self) -> bytes:
                return self._body

            def __enter__(self) -> "FakeResp":
                return self

            def __exit__(self, *args: object) -> None:
                return None

        def fake_urlopen(req: urllib.request.Request, timeout: int = 25) -> FakeResp:
            called_urls.append(req.full_url)
            if "gemini-4-hydrogen" in req.full_url:
                raise urllib.error.HTTPError(
                    req.full_url,
                    429,
                    "Too Many Requests",
                    {},
                    io.BytesIO(b'{"error": {"message": "Quota exceeded for model gemini-4-hydrogen"}}'),
                )
            return FakeResp(
                json.dumps(
                    {
                        "candidates": [
                            {
                                "content": {
                                    "parts": [
                                        {
                                            "text": json.dumps(
                                                {
                                                    "cypher": "MATCH (u:User) RETURN u.name",
                                                    "explanation": "Fallback após 429.",
                                                }
                                            )
                                        }
                                    ]
                                }
                            }
                        ]
                    }
                )
            )

        with patch.dict(os.environ, {"GEMINI_API_KEY": "test-key"}), patch.object(
            ai_service.time, "sleep", return_value=None
        ), patch.object(urllib.request, "urlopen", side_effect=fake_urlopen):
            res = ai_service._call_gemini_json(
                "teste",
                "inst",
                {"type": "OBJECT", "properties": {"cypher": {"type": "STRING"}}},
            )
            self.assertEqual(res["cypher"], "MATCH (u:User) RETURN u.name")
            self.assertEqual(len(called_urls), 2)
            self.assertIn("gemini-4-hydrogen", called_urls[0])
            self.assertIn("gemini-3.1-flash-lite", called_urls[1])


if __name__ == "__main__":
    unittest.main()

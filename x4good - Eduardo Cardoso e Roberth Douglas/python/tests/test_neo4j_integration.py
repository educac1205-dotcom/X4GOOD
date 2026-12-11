from __future__ import annotations

import os
import sys
import unittest

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from x4good.graph_db import CORE_NODE_TYPES, Neo4jGraphDB
from x4good.recommendations import get_recommendations_for_user
from x4good.seed import seed_x4good_database
from x4good.web_server import load_dotenv_file


class TestX4GoodNeo4jIntegration(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        load_dotenv_file(os.path.join(PROJECT_ROOT, ".env"))
        cls.db = Neo4jGraphDB()

    @classmethod
    def tearDownClass(cls) -> None:
        seed_x4good_database(cls.db)
        cls.db.close()

    def setUp(self) -> None:
        seed_x4good_database(self.db)

    def test_all_11_core_node_types_constraints_and_indexes_exist(self) -> None:
        summary = self.db.get_schema_summary()
        self.assertEqual(summary["database_engine"], "Neo4j")
        for item in CORE_NODE_TYPES:
            lbl = item["label"]
            self.assertGreater(
                summary["label_counts"].get(lbl, 0),
                0,
                f"Esperado nós semeados para o tipo central {lbl}",
            )
            self.assertIn(f"{lbl.lower()}_id_unique", summary["constraints"])
        self.assertIn("user_name_index", summary["indexes"])

        # Valida consulta direta SHOW CONSTRAINTS no Neo4j
        res = self.db.execute_cypher("SHOW CONSTRAINTS YIELD name RETURN name")
        constraint_names = {r["name"] for r in res["rows"]}
        self.assertIn("user_id_unique", constraint_names)
        self.assertIn("post_id_unique", constraint_names)

    def test_dynamic_node_type_without_schema_redesign_and_auto_id(self) -> None:
        res = self.db.execute_cypher(
            'CREATE (a:DigitalAsset {name: "Certificado Open Science", asset_type: "NFT_Academico", created_at: datetime()}) RETURN a'
        )
        self.assertEqual(res["stats"]["nodes_created"], 1)
        node = res["rows"][0]["a"]
        self.assertEqual(node["label"], "DigitalAsset")
        self.assertTrue(node["id"].startswith("dig_"))

        # Verifica que o nó pode ser encontrado e removido pelo id auto-atribuído
        del_res = self.db.execute_cypher(
            "MATCH (a:DigitalAsset {id: $id}) DETACH DELETE a",
            params={"id": node["id"]},
        )
        self.assertEqual(del_res["stats"]["items_deleted"], 1)

    def test_pdf_exact_content_recommendation_cypher(self) -> None:
        # Consulta exata da página 3 do PDF (usando :LIKED como alias compatível com :LIKES)
        res = self.db.execute_cypher(
            'MATCH (u:User {id: "u1"})-[:FOLLOWS]->(:User)-[:LIKED]->(p:Post) '
            "WHERE NOT (u)-[:LIKED]->(p) AND NOT (u)-[:POSTED]->(p) "
            "RETURN DISTINCT p.id AS pid, p.title AS title"
        )
        pids = {r["pid"] for r in res["rows"]}
        self.assertTrue({"p3", "p5", "p6"}.issubset(pids))
        self.assertNotIn("p2", pids)
        self.assertNotIn("p1", pids)

    def test_temporal_and_contextual_edge_creation(self) -> None:
        res = self.db.execute_cypher(
            'MATCH (u:User {id: "u1"}), (p:Post {id: "p5"}) '
            'CREATE (u)-[r:LIKES {timestamp: datetime(), reaction: "love"}]->(p) '
            "RETURN r"
        )
        self.assertEqual(res["stats"]["edges_created"], 1)
        edge = res["rows"][0]["r"]
        self.assertEqual(edge["type"], "LIKES")
        self.assertEqual(edge["source"], "u1")
        self.assertEqual(edge["target"], "p5")
        self.assertEqual(edge["properties"]["reaction"], "love")
        self.assertTrue(edge["properties"]["timestamp"].endswith("Z"))

    def test_profile_update_set_remove_and_relationship_delete(self) -> None:
        res = self.db.execute_cypher(
            'MATCH (u:User {id: "u1"}) '
            'SET u.bio = "Nova bio atualizada", u.privacy = "friends", u.temp_tag = "teste" '
            "RETURN u.bio AS bio, u.privacy AS privacy, u.temp_tag AS temp_tag"
        )
        self.assertEqual(res["rows"][0]["bio"], "Nova bio atualizada")
        self.assertEqual(res["rows"][0]["privacy"], "friends")
        self.assertEqual(res["rows"][0]["temp_tag"], "teste")

        rem = self.db.execute_cypher(
            'MATCH (u:User {id: "u1"}) REMOVE u.temp_tag RETURN u.temp_tag AS temp_tag'
        )
        self.assertIsNone(rem["rows"][0]["temp_tag"])

        del_res = self.db.execute_cypher(
            'MATCH (u:User {id: "u1"})-[r:FOLLOWS]->(b:User {id: "u4"}) DELETE r'
        )
        self.assertEqual(del_res["stats"]["items_deleted"], 1)

    def test_neo4j_slides_clauses_optional_match_exists_with_merge_and_varlen_path(self) -> None:
        res_opt = self.db.execute_cypher(
            "MATCH (u:User) "
            "WHERE NOT EXISTS { MATCH (u)-[:BLOCKED]->(:User) } "
            "OPTIONAL MATCH (u)-[:MEMBER_OF]->(c:Community) "
            "WITH u, collect(c.name) AS comunidades "
            "RETURN u.id AS uid, comunidades ORDER BY uid ASC"
        )
        uids = {r["uid"] for r in res_opt["rows"]}
        self.assertNotIn("u1", uids)  # u1 bloqueou u8
        self.assertIn("u7", uids)     # u7 sem comunidades ainda aparece via OPTIONAL MATCH

        res_path = self.db.execute_cypher(
            "MATCH path = (u:User {id: 'u1'})-[:FOLLOWS*1..3]->(b:User) "
            "RETURN path, b.id AS bid, length(path) AS hops"
        )
        bids = {r["bid"] for r in res_path["rows"]}
        self.assertTrue({"u2", "u5", "u6"}.issubset(bids))
        self.assertGreater(len(res_path["subgraph"]["nodes"]), 0)
        self.assertGreater(len(res_path["subgraph"]["edges"]), 0)

        m1 = self.db.execute_cypher(
            'MATCH (a:User {id: "u1"}), (b:User {id: "u5"}) '
            'MERGE (a)-[r:SIMILAR_TO {basis: "jaccard_test"}]->(b) '
            "ON CREATE SET r.score = 0.85, r.timestamp = datetime() "
            "RETURN r"
        )
        self.assertEqual(m1["stats"]["edges_created"], 1)
        m2 = self.db.execute_cypher(
            'MATCH (a:User {id: "u1"}), (b:User {id: "u5"}) '
            'MERGE (a)-[r:SIMILAR_TO {basis: "jaccard_test"}]->(b) '
            "ON CREATE SET r.score = 0.85, r.timestamp = datetime() "
            "RETURN r"
        )
        self.assertEqual(m2["stats"]["edges_created"], 0)

    def test_unique_constraint_rejects_duplicate_id(self) -> None:
        with self.assertRaises(ValueError):
            self.db.execute_cypher('CREATE (u:User {id: "u1", name: "Duplicado"}) RETURN u')

    def test_privacy_enforced_queries_and_rollback_preserves_data(self) -> None:
        nodes_before, edges_before = self.db.count_nodes_and_edges()

        res_u1 = self.db.execute_cypher(
            "MATCH (p:Post) RETURN p.id AS pid",
            viewer_id="u1",
            enforce_privacy=True,
        )
        pids_u1 = {r["pid"] for r in res_u1["rows"]}
        self.assertNotIn("p8", pids_u1)
        self.assertNotIn("p7", pids_u1)
        self.assertIn("p4", pids_u1)

        # u3 não é amigo de u4 -> não deve ver p4 nem o comentário cm4 sobre p4
        res_u3_posts = self.db.execute_cypher(
            "MATCH (p:Post) RETURN p.id AS pid",
            viewer_id="u3",
            enforce_privacy=True,
        )
        self.assertNotIn("p4", {r["pid"] for r in res_u3_posts["rows"]})

        res_u3_comments = self.db.execute_cypher(
            "MATCH (c:Comment) RETURN c.id AS cid",
            viewer_id="u3",
            enforce_privacy=True,
        )
        self.assertNotIn("cm4", {r["cid"] for r in res_u3_comments["rows"]})

        # u1 vê cm4 pois é amigo de u4 e autor de cm4
        res_u1_comments = self.db.execute_cypher(
            "MATCH (c:Comment) RETURN c.id AS cid",
            viewer_id="u1",
            enforce_privacy=True,
        )
        self.assertIn("cm4", {r["cid"] for r in res_u1_comments["rows"]})

        # Confirma que rollback da transação de privacidade preservou 100% dos nós e arestas no Neo4j
        nodes_after, edges_after = self.db.count_nodes_and_edges()
        self.assertEqual((nodes_before, edges_before), (nodes_after, edges_after))

        # Travessia variável não deve atravessar intermediário bloqueado u8 para alcançar u7
        self.db.create_edge("u1", "u8", "FOLLOWS", {"source": "test"})
        self.db.create_edge("u8", "u7", "FOLLOWS", {"source": "test"})
        res_varlen = self.db.execute_cypher(
            "MATCH (u:User {id: 'u1'})-[:FOLLOWS*1..2]->(t:User) RETURN DISTINCT t.id AS tid",
            viewer_id="u1",
            enforce_privacy=True,
        )
        tids = {r["tid"] for r in res_varlen["rows"]}
        self.assertNotIn("u8", tids)
        self.assertNotIn("u7", tids)

    def test_recommendations_all_three_channels_and_exclusions(self) -> None:
        self.db.create_node("User", {"id": "u_friend_only", "name": "Amigo Existente"})
        self.db.create_node("User", {"id": "u_muted_cand", "name": "Usuário Silenciado"})
        self.db.create_edge("u1", "u_friend_only", "FRIEND_OF", {})
        self.db.create_edge("u2", "u_friend_only", "FOLLOWS", {})
        self.db.create_edge("u1", "u_muted_cand", "MUTED", {"reason": "test"})
        self.db.create_edge("u2", "u_muted_cand", "FOLLOWS", {})

        recs = get_recommendations_for_user(self.db, "u1")
        self.assertGreater(len(recs["friends"]["items"]), 0)
        self.assertGreater(len(recs["communities"]["items"]), 0)
        self.assertGreater(len(recs["content"]["items"]), 0)

        rec_friend_ids = {item["user"]["id"] for item in recs["friends"]["items"]}
        self.assertNotIn("u_friend_only", rec_friend_ids)
        self.assertNotIn("u_muted_cand", rec_friend_ids)

    def test_community_discovery_and_cypher_export(self) -> None:
        disc = self.db.discover_communities()
        self.assertGreater(len(disc["clusters"]), 0)
        self.assertGreater(len(disc["similar_pairs"]), 0)

        # Bloqueia u3 e u5 e verifica exclusão nos pares similares
        self.db.create_edge("u3", "u5", "BLOCKED", {"reason": "test"})
        disc_blocked = self.db.discover_communities()
        pairs = {(p["source_id"], p["target_id"]) for p in disc_blocked["similar_pairs"]}
        self.assertNotIn(("u3", "u5"), pairs)
        self.assertNotIn(("u5", "u3"), pairs)

        script = self.db.export_cypher_script()
        self.assertIn("CREATE CONSTRAINT user_id_unique IF NOT EXISTS", script)
        self.assertIn("CREATE INDEX user_name_index IF NOT EXISTS", script)
        self.assertIn("CREATE (:User", script)
        self.assertIn("-[:FOLLOWS", script)
        self.assertIn("-[:LIKES", script)


if __name__ == "__main__":
    unittest.main()

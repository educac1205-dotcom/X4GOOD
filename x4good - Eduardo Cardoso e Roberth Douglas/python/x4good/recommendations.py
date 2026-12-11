from __future__ import annotations

from typing import Any, Dict, List

from .graph_db import Neo4jGraphDB


def get_recommendations_for_user(db: Neo4jGraphDB, user_id: str) -> Dict[str, Any]:
    if not db.user_exists(user_id):
        raise KeyError(f"Usuário '{user_id}' não encontrado.")

    friends_cypher = (
        "MATCH (u:User {id: $uid})-[:FOLLOWS]->(f:User)-[:FOLLOWS]->(cand:User)\n"
        "WHERE cand.id <> $uid\n"
        "  AND NOT EXISTS { MATCH (u)-[:FOLLOWS]->(cand) }\n"
        "  AND NOT EXISTS { MATCH (u)-[:FRIEND_OF]-(cand) }\n"
        "  AND NOT EXISTS { MATCH (u)-[:BLOCKED]-(cand) }\n"
        "  AND NOT EXISTS { MATCH (u)-[:MUTED]->(cand) }\n"
        "  AND NOT EXISTS { MATCH (u)-[:BLOCKED]-(f) }\n"
        "RETURN cand, COUNT(DISTINCT f) AS conexoes_em_comum\n"
        "ORDER BY conexoes_em_comum DESC\n"
        "LIMIT 6"
    )
    friends_res = db.execute_cypher(friends_cypher, params={"uid": user_id})

    communities_cypher = (
        "MATCH (u:User {id: $uid})-[:FOLLOWS]->(f:User)-[:MEMBER_OF]->(c:Community)\n"
        "WHERE NOT EXISTS { MATCH (u)-[:MEMBER_OF]->(c) }\n"
        "  AND NOT EXISTS { MATCH (u)-[:BLOCKED]-(f) }\n"
        "RETURN c, COUNT(DISTINCT f) AS colegas_membros\n"
        "ORDER BY colegas_membros DESC\n"
        "LIMIT 6"
    )
    comm_res = db.execute_cypher(communities_cypher, params={"uid": user_id})

    content_display_cypher = (
        "MATCH (u:User {id: $uid})-[:FOLLOWS]->(f:User)-[:LIKES]->(p:Post)\n"
        "WHERE NOT EXISTS { MATCH (u)-[:LIKES]->(p) }\n"
        "  AND NOT EXISTS { MATCH (u)-[:POSTED]->(p) }\n"
        "  AND NOT EXISTS { MATCH (u)-[:BLOCKED]-(f) }\n"
        "RETURN p, COUNT(DISTINCT f) AS curtidas_de_seguidos\n"
        "ORDER BY curtidas_de_seguidos DESC\n"
        "LIMIT 6"
    )
    content_exec_cypher = (
        "MATCH (u:User {id: $uid})-[:FOLLOWS]->(f:User)-[:LIKES]->(p:Post)\n"
        "WHERE NOT EXISTS { MATCH (u)-[:LIKES]->(p) }\n"
        "  AND NOT EXISTS { MATCH (u)-[:POSTED]->(p) }\n"
        "  AND NOT EXISTS { MATCH (u)-[:BLOCKED]-(f) }\n"
        "OPTIONAL MATCH (author:User)-[:POSTED]->(p)\n"
        "WITH u, p, author, COUNT(DISTINCT f) AS curtidas_de_seguidos\n"
        "WHERE author IS NULL OR author.id = $uid OR (\n"
        "  NOT EXISTS { MATCH (u)-[:BLOCKED]-(author) }\n"
        "  AND NOT EXISTS { MATCH (u)-[:MUTED]->(author) }\n"
        "  AND toLower(CASE WHEN p.visibility IS NOT NULL AND p.visibility <> '' THEN p.visibility ELSE coalesce(author.privacy, 'public') END) <> 'private'\n"
        "  AND (\n"
        "    toLower(CASE WHEN p.visibility IS NOT NULL AND p.visibility <> '' THEN p.visibility ELSE coalesce(author.privacy, 'public') END) <> 'friends'\n"
        "    OR EXISTS { MATCH (u)-[:FRIEND_OF]-(author) }\n"
        "  )\n"
        ")\n"
        "OPTIONAL MATCH (p)-[:HAS_TOPIC]->(t:Topic)\n"
        "RETURN p, author, COLLECT(DISTINCT t.name) AS topics, curtidas_de_seguidos\n"
        "ORDER BY curtidas_de_seguidos DESC\n"
        "LIMIT 6"
    )
    content_res = db.execute_cypher(content_exec_cypher, params={"uid": user_id})

    enriched_posts: List[Dict[str, Any]] = []
    for row in content_res["rows"]:
        post_node = row.get("p")
        if not isinstance(post_node, dict):
            continue
        author_node = row.get("author") if isinstance(row.get("author"), dict) else None
        topics = [str(t) for t in (row.get("topics") or []) if t]
        enriched_posts.append(
            {
                "post": post_node,
                "author": author_node,
                "topics": topics,
                "score": row.get("curtidas_de_seguidos", 1),
            }
        )

    return {
        "user_id": user_id,
        "friends": {
            "cypher": friends_cypher.replace("$uid", f'"{user_id}"'),
            "items": [
                {"user": r["cand"], "mutual_count": r["conexoes_em_comum"]}
                for r in friends_res["rows"]
                if isinstance(r.get("cand"), dict)
            ],
        },
        "communities": {
            "cypher": communities_cypher.replace("$uid", f'"{user_id}"'),
            "items": [
                {"community": r["c"], "peer_count": r["colegas_membros"]}
                for r in comm_res["rows"]
                if isinstance(r.get("c"), dict)
            ],
        },
        "content": {
            "cypher": content_display_cypher.replace("$uid", f'"{user_id}"'),
            "items": enriched_posts,
        },
    }

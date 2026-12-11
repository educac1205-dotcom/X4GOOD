from __future__ import annotations

import hashlib
import json
import logging
import os
import re
import time
import uuid
from collections import Counter, defaultdict
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set, Tuple

from neo4j import Driver, GraphDatabase
from neo4j.exceptions import AuthError, ClientError, Neo4jError, ServiceUnavailable
from neo4j.graph import Node, Path, Relationship
from neo4j.time import Date, DateTime, Duration, Time

CORE_NODE_TYPES: List[Dict[str, str]] = [
    {"label": "User", "pt": "Usuário", "description": "Usuário da plataforma"},
    {"label": "Post", "pt": "Publicação", "description": "Conteúdo publicado"},
    {"label": "Comment", "pt": "Comentário", "description": "Comentários de usuários"},
    {"label": "Community", "pt": "Comunidade", "description": "Grupos de usuários"},
    {"label": "Topic", "pt": "Tópico", "description": "Categoria de assunto"},
    {"label": "Hashtag", "pt": "Hashtag", "description": "Marcador de conteúdo"},
    {"label": "Event", "pt": "Evento", "description": "Evento on-line ou virtual"},
    {"label": "Device", "pt": "Dispositivo", "description": "Dispositivo do usuário"},
    {"label": "Location", "pt": "Localização", "description": "Localização geográfica"},
    {"label": "Media", "pt": "Mídia", "description": "Imagens, vídeos e conteúdos multimídia"},
    {"label": "Advertisement", "pt": "Anúncio", "description": "Conteúdo patrocinado"},
]

CORE_LABEL_SET: Set[str] = {item["label"] for item in CORE_NODE_TYPES}

CORE_RELATIONSHIP_TYPES: List[Dict[str, str]] = [
    {"type": "FOLLOWS", "description": "Um usuário segue outro usuário"},
    {"type": "FRIEND_OF", "description": "Amizade mútua entre usuários"},
    {"type": "LIKES", "description": "Um usuário curte um conteúdo"},
    {"type": "SHARES", "description": "Um usuário compartilha um conteúdo"},
    {"type": "COMMENTS_ON", "description": "Um usuário comenta em um conteúdo"},
    {"type": "POSTED", "description": "Um usuário cria um conteúdo"},
    {"type": "MEMBER_OF", "description": "Participação em uma comunidade"},
    {"type": "TAGGED_IN", "description": "Usuário marcado em um conteúdo"},
    {"type": "BLOCKED", "description": "Um usuário bloqueia outro usuário"},
    {"type": "MUTED", "description": "Um usuário silencia outro usuário"},
    {"type": "VIEWED", "description": "Um usuário visualizou um conteúdo"},
    {"type": "RECOMMENDED", "description": "Relacionamento de recomendação"},
    {"type": "SIMILAR_TO", "description": "Relacionamento de similaridade"},
    {"type": "HAS_TOPIC", "description": "Associação de publicação a tópico"},
    {"type": "USES_DEVICE", "description": "Dispositivo utilizado pelo usuário"},
    {"type": "LOCATED_IN", "description": "Localização geográfica do usuário"},
    {"type": "HAS_HASHTAG", "description": "Hashtag associada a publicação"},
    {"type": "HAS_MEDIA", "description": "Mídia anexada a publicação"},
    {"type": "ATTENDS", "description": "Participação de usuário em evento"},
    {"type": "PROMOTES", "description": "Anúncio associado a tópico"},
]

SCHEMA_INDEX_SPECS: List[Tuple[str, str, str]] = [
    ("user_name_index", "User", "name"),
    ("user_handle_index", "User", "handle"),
    ("post_title_index", "Post", "title"),
    ("topic_name_index", "Topic", "name"),
    ("community_name_index", "Community", "name"),
    ("hashtag_tag_index", "Hashtag", "tag"),
    ("location_city_index", "Location", "city"),
    ("event_title_index", "Event", "title"),
]

IDENTIFIER_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,48}$")
DIRECT_EXEC_RE = re.compile(
    r"^(?:SHOW|EXPLAIN|PROFILE|CREATE\s+(?:CONSTRAINT|INDEX|FULLTEXT|RANGE|TEXT|POINT|LOOKUP)|"
    r"DROP\s+(?:CONSTRAINT|INDEX))\b",
    re.IGNORECASE,
)


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def validate_identifier(name: str, kind: str = "identificador") -> str:
    cleaned = name.strip()
    if not IDENTIFIER_RE.match(cleaned):
        raise ValueError(
            f"{kind} inválido '{name}': use apenas letras, números e underscore, começando por letra."
        )
    return cleaned


def compute_shard(node_id: str, num_shards: int = 8) -> str:
    digest = int(hashlib.sha256(node_id.encode("utf-8")).hexdigest()[:8], 16)
    return f"shard-{(digest % num_shards) + 1:02d}"


def _serialize_temporal(val: Any) -> str:
    if isinstance(val, DateTime):
        try:
            native = val.to_native()
            if native.tzinfo is not None:
                return native.astimezone(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
            return native.replace(microsecond=0).isoformat() + "Z"
        except Exception:
            iso = val.iso_format()
            return re.sub(r"\.\d+(?=[+-Z])", "", iso).replace("+00:00", "Z")
    if isinstance(val, (Date, Time)):
        return val.iso_format()
    if isinstance(val, Duration):
        return str(val)
    return str(val)


def _serialize_scalar(val: Any) -> Any:
    if val is None or isinstance(val, (bool, int, float, str)):
        return val
    if isinstance(val, (DateTime, Date, Time, Duration)):
        return _serialize_temporal(val)
    if isinstance(val, (list, tuple)):
        return [_serialize_scalar(item) for item in val]
    if isinstance(val, dict):
        return {str(k): _serialize_scalar(v) for k, v in val.items()}
    return str(val)


def _pick_primary_label(labels: Any) -> str:
    label_list = sorted(str(lbl) for lbl in labels) if labels else []
    for lbl in label_list:
        if lbl in CORE_LABEL_SET:
            return lbl
    return label_list[0] if label_list else "Entity"


def _strip_comments_and_semicolon(query: str) -> str:
    lines: List[str] = []
    for line in query.splitlines():
        in_quote: Optional[str] = None
        out: List[str] = []
        i = 0
        while i < len(line):
            ch = line[i]
            if in_quote:
                out.append(ch)
                if ch == "\\" and i + 1 < len(line):
                    i += 1
                    out.append(line[i])
                elif ch == in_quote:
                    in_quote = None
            else:
                if ch in ("'", '"', "`"):
                    in_quote = ch
                    out.append(ch)
                elif ch == "/" and i + 1 < len(line) and line[i + 1] == "/":
                    break
                else:
                    out.append(ch)
            i += 1
        lines.append("".join(out))
    return "\n".join(lines).strip().rstrip(";").strip()


def _expand_pdf_liked_alias(query: str) -> str:
    out: List[str] = []
    in_quote: Optional[str] = None
    i = 0
    n = len(query)
    while i < n:
        ch = query[i]
        if in_quote:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                i += 1
                out.append(query[i])
            elif ch == in_quote:
                in_quote = None
            i += 1
            continue
        if ch in ("'", '"', "`"):
            in_quote = ch
            out.append(ch)
            i += 1
            continue
        if query[i : i + 6] == ":LIKED" and (i + 6 == n or not (query[i + 6].isalnum() or query[i + 6] == "_")):
            out.append(":LIKES|LIKED")
            i += 6
            continue
        out.append(ch)
        i += 1
    return "".join(out)


def _collect_graph_elements(val: Any, rel_endpoint_eids: Set[str]) -> None:
    if isinstance(val, Relationship):
        if val.start_node is not None:
            rel_endpoint_eids.add(val.start_node.element_id)
        if val.end_node is not None:
            rel_endpoint_eids.add(val.end_node.element_id)
    elif isinstance(val, Path):
        for rel in val.relationships:
            _collect_graph_elements(rel, rel_endpoint_eids)
    elif isinstance(val, (list, tuple)):
        for item in val:
            _collect_graph_elements(item, rel_endpoint_eids)
    elif isinstance(val, dict):
        for item in val.values():
            _collect_graph_elements(item, rel_endpoint_eids)


def _node_to_dict(
    node: Node,
    assigned_ids: Optional[Dict[str, Tuple[str, str]]] = None,
) -> Dict[str, Any]:
    props = {str(k): _serialize_scalar(v) for k, v in dict(node).items()}
    eid = node.element_id
    if assigned_ids and eid in assigned_ids:
        nid, assigned_created = assigned_ids[eid]
        props.setdefault("id", nid)
        props.setdefault("created_at", assigned_created)
    nid = str(props.get("id") or eid)
    props["id"] = nid
    created_at = str(props.get("created_at") or utc_now_iso())
    props.setdefault("created_at", created_at)
    labels = sorted(str(lbl) for lbl in node.labels)
    primary_label = _pick_primary_label(labels)
    return {
        "id": nid,
        "label": primary_label,
        "labels": labels,
        "properties": props,
        "shard_key": compute_shard(nid),
        "created_at": created_at,
    }


def _record_node_from_fields(
    eid: str,
    labels: List[str],
    raw_props: Dict[str, Any],
) -> Dict[str, Any]:
    props = {str(k): _serialize_scalar(v) for k, v in (raw_props or {}).items()}
    nid = str(props.get("id") or eid)
    props["id"] = nid
    created_at = str(props.get("created_at") or utc_now_iso())
    props.setdefault("created_at", created_at)
    sorted_labels = sorted(str(lbl) for lbl in (labels or []))
    return {
        "id": nid,
        "label": _pick_primary_label(sorted_labels),
        "labels": sorted_labels,
        "properties": props,
        "shard_key": compute_shard(nid),
        "created_at": created_at,
    }


def _serialize_cypher_value(
    val: Any,
    endpoint_nodes: Dict[str, Dict[str, Any]],
    assigned_ids: Dict[str, Tuple[str, str]],
    subgraph_nodes: Dict[str, Dict[str, Any]],
    subgraph_edges: Dict[str, Dict[str, Any]],
) -> Any:
    if isinstance(val, Node):
        nd = _node_to_dict(val, assigned_ids=assigned_ids)
        subgraph_nodes[nd["id"]] = nd
        return nd

    if isinstance(val, Relationship):
        start_eid = val.start_node.element_id if val.start_node is not None else ""
        end_eid = val.end_node.element_id if val.end_node is not None else ""
        src_node = endpoint_nodes.get(start_eid)
        tgt_node = endpoint_nodes.get(end_eid)
        src_id = src_node["id"] if src_node else start_eid
        tgt_id = tgt_node["id"] if tgt_node else end_eid
        if src_node:
            subgraph_nodes[src_node["id"]] = src_node
        if tgt_node:
            subgraph_nodes[tgt_node["id"]] = tgt_node

        props = {str(k): _serialize_scalar(v) for k, v in dict(val).items()}
        rel_id = str(props.get("id") or val.element_id)
        created_at = str(props.get("timestamp") or props.get("created_at") or utc_now_iso())
        edge_dict = {
            "id": rel_id,
            "source": src_id,
            "target": tgt_id,
            "type": val.type,
            "properties": props,
            "created_at": created_at,
        }
        subgraph_edges[rel_id] = edge_dict
        return edge_dict

    if isinstance(val, Path):
        p_nodes = [
            _serialize_cypher_value(n, endpoint_nodes, assigned_ids, subgraph_nodes, subgraph_edges)
            for n in val.nodes
        ]
        p_rels = [
            _serialize_cypher_value(r, endpoint_nodes, assigned_ids, subgraph_nodes, subgraph_edges)
            for r in val.relationships
        ]
        return {"nodes": p_nodes, "relationships": p_rels, "length": len(p_rels)}

    if isinstance(val, (list, tuple)):
        return [
            _serialize_cypher_value(item, endpoint_nodes, assigned_ids, subgraph_nodes, subgraph_edges)
            for item in val
        ]

    if isinstance(val, dict):
        return {
            str(k): _serialize_cypher_value(v, endpoint_nodes, assigned_ids, subgraph_nodes, subgraph_edges)
            for k, v in val.items()
        }

    return _serialize_scalar(val)


def _format_cypher_map(props: Dict[str, Any]) -> str:
    parts = []
    for k, v in props.items():
        if not IDENTIFIER_RE.match(str(k)):
            continue
        if (
            k in ("timestamp", "created_at", "updated_at")
            and isinstance(v, str)
            and re.match(r"^\d{4}-\d{2}-\d{2}T", v)
        ):
            parts.append(f"{k}: datetime({json.dumps(v, ensure_ascii=False)})")
        else:
            parts.append(f"{k}: {json.dumps(v, ensure_ascii=False)}")
    return "{" + ", ".join(parts) + "}"


def _normalize_neo4j_uri(raw_uri: str) -> str:
    uri = raw_uri.strip()
    if "://" in uri:
        scheme, rest = uri.split("://", 1)
        if not scheme:
            default_scheme = "neo4j+s" if "databases.neo4j.io" in rest else "bolt"
            return f"{default_scheme}://{rest}"
        return uri
    if uri.startswith("//"):
        rest = uri[2:]
        default_scheme = "neo4j+s" if "databases.neo4j.io" in rest else "bolt"
        return f"{default_scheme}://{rest}"
    default_scheme = "neo4j+s" if "databases.neo4j.io" in uri else "bolt"
    return f"{default_scheme}://{uri}"


class Neo4jGraphDB:

    def __init__(
        self,
        uri: Optional[str] = None,
        user: Optional[str] = None,
        password: Optional[str] = None,
        database: Optional[str] = None,
    ) -> None:
        raw_uri = (uri or os.environ.get("NEO4J_URI") or "bolt://localhost:7687").strip()
        self.uri = _normalize_neo4j_uri(raw_uri)
        self.user = (
            user
            or os.environ.get("NEO4J_USER")
            or os.environ.get("NEO4J_USERNAME")
            or "neo4j"
        ).strip()
        self.password = password if password is not None else os.environ.get("NEO4J_PASSWORD", "x4good123")

        if database is not None:
            self.database: Optional[str] = database.strip() or None
        elif uri is not None:
            self.database = None
        else:
            env_db = (os.environ.get("NEO4J_DATABASE") or "").strip()
            self.database = env_db or None

        logging.getLogger("neo4j.notifications").setLevel(logging.ERROR)

        self.driver: Driver = GraphDatabase.driver(self.uri, auth=(self.user, self.password))
        try:
            self.driver.verify_connectivity()
        except AuthError as exc:
            self.driver.close()
            raise RuntimeError(
                f"Falha de autenticação no Neo4j ({self.uri}) com usuário '{self.user}'. "
                "Verifique NEO4J_USER/NEO4J_USERNAME e NEO4J_PASSWORD."
            ) from exc
        except (ServiceUnavailable, OSError, Neo4jError) as exc:
            self.driver.close()
            raise RuntimeError(
                f"Não foi possível conectar ao servidor Neo4j em '{self.uri}'. "
                "Certifique-se de que o Neo4j está em execução (ou verifique NEO4J_URI). "
                f"Detalhe: {exc}"
            ) from exc

        if self.database is not None:
            try:
                with self.driver.session(database=self.database) as session:
                    session.run("RETURN 1").consume()
            except ClientError as exc:
                if exc.code == "Neo.ClientError.Database.DatabaseNotFound" and database is None:
                    self.database = None
                else:
                    self.driver.close()
                    raise RuntimeError(
                        f"Banco '{self.database}' não encontrado no servidor Neo4j ({self.uri}). "
                        "Deixe NEO4J_DATABASE vazio para usar o banco padrão do servidor."
                    ) from exc

        self.ensure_constraints_and_indexes()

    def close(self) -> None:
        self.driver.close()

    def ensure_constraints_and_indexes(self) -> None:
        """Cria constraints UNIQUE (Slide 285) e índices (Slide 297) no Neo4j."""
        with self.driver.session(database=self.database) as session:
            for item in CORE_NODE_TYPES:
                lbl = item["label"]
                cname = f"{lbl.lower()}_id_unique"
                session.run(
                    f"CREATE CONSTRAINT {cname} IF NOT EXISTS "
                    f"FOR (n:{lbl}) REQUIRE n.id IS UNIQUE"
                ).consume()

            for idx_name, lbl, prop in SCHEMA_INDEX_SPECS:
                session.run(
                    f"CREATE INDEX {idx_name} IF NOT EXISTS "
                    f"FOR (n:{lbl}) ON (n.{prop})"
                ).consume()

    def count_nodes_and_edges(self) -> Tuple[int, int]:
        with self.driver.session(database=self.database) as session:
            n_rec = session.run("MATCH (n) RETURN count(n) AS total").single()
            e_rec = session.run("MATCH ()-[r]->() RETURN count(r) AS total").single()
            return (
                int(n_rec["total"]) if n_rec else 0,
                int(e_rec["total"]) if e_rec else 0,
            )

    def clear(self) -> None:
        """Remove todos os nós e relacionamentos em uma transação explícita (Slide 305)."""
        with self.driver.session(database=self.database) as session:
            tx = session.begin_transaction()
            try:
                tx.run("MATCH (n) DETACH DELETE n").consume()
                tx.commit()
            except Exception:
                tx.rollback()
                raise

    def user_exists(self, user_id: str) -> bool:
        with self.driver.session(database=self.database) as session:
            rec = session.run(
                "MATCH (u:User {id: $uid}) RETURN count(u) > 0 AS found",
                uid=user_id,
            ).single()
            return bool(rec and rec["found"])

    def create_node(
        self,
        label: str,
        properties: Optional[Dict[str, Any]] = None,
        node_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        clean_label = validate_identifier(label, "Tipo de nó")
        props = dict(properties or {})
        nid = str(node_id or props.get("id") or f"{clean_label.lower()[:3]}_{uuid.uuid4().hex[:8]}")
        props["id"] = nid
        props.setdefault("created_at", utc_now_iso())

        with self.driver.session(database=self.database) as session:
            tx = session.begin_transaction()
            try:
                rec = tx.run(
                    f"MERGE (n:{clean_label} {{id: $id}}) SET n = $props RETURN n",
                    id=nid,
                    props=props,
                ).single()
                tx.commit()
            except Exception:
                tx.rollback()
                raise
            return _node_to_dict(rec["n"])

    def create_edge(
        self,
        source_id: str,
        target_id: str,
        rel_type: str,
        properties: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        clean_type = validate_identifier(rel_type, "Tipo de relacionamento")
        if clean_type == "LIKED":
            clean_type = "LIKES"
        props = dict(properties or {})
        props.setdefault("timestamp", utc_now_iso())

        with self.driver.session(database=self.database) as session:
            tx = session.begin_transaction()
            try:
                rec = tx.run(
                    f"MATCH (a {{id: $src}}), (b {{id: $tgt}}) "
                    f"CREATE (a)-[r:{clean_type}]->(b) "
                    f"SET r = $props "
                    f"RETURN elementId(r) AS rid, a.id AS src, b.id AS tgt, type(r) AS rtype, properties(r) AS rprops",
                    src=source_id,
                    tgt=target_id,
                    props=props,
                ).single()
                if rec is None:
                    raise KeyError(f"Nós '{source_id}' ou '{target_id}' não encontrados no Neo4j.")
                tx.commit()
            except Exception:
                tx.rollback()
                raise
            rprops = {str(k): _serialize_scalar(v) for k, v in dict(rec["rprops"]).items()}
            return {
                "id": str(rprops.get("id") or rec["rid"]),
                "source": str(rec["src"]),
                "target": str(rec["tgt"]),
                "type": str(rec["rtype"]),
                "properties": rprops,
                "created_at": str(rprops.get("timestamp") or utc_now_iso()),
            }

    def get_privacy_context(self, viewer_id: Optional[str]) -> Dict[str, Set[str]]:
        if not viewer_id:
            return {"blocked": set(), "muted": set(), "friends": set(), "following": set()}
        with self.driver.session(database=self.database) as session:
            rec = session.run(
                """
                MATCH (u:User {id: $uid})
                OPTIONAL MATCH (u)-[:BLOCKED]-(b:User)
                OPTIONAL MATCH (u)-[:MUTED]->(m:User)
                OPTIONAL MATCH (u)-[:FRIEND_OF]-(f:User)
                OPTIONAL MATCH (u)-[:FOLLOWS]->(fl:User)
                RETURN collect(DISTINCT b.id) AS blocked,
                       collect(DISTINCT m.id) AS muted,
                       collect(DISTINCT f.id) AS friends,
                       collect(DISTINCT fl.id) AS following
                """,
                uid=viewer_id,
            ).single()
            if not rec:
                return {"blocked": set(), "muted": set(), "friends": set(), "following": set()}
            return {
                "blocked": {x for x in rec["blocked"] if x is not None},
                "muted": {x for x in rec["muted"] if x is not None},
                "friends": {x for x in rec["friends"] if x is not None},
                "following": {x for x in rec["following"] if x is not None},
            }

    def _get_hidden_node_ids(self, session: Any, viewer_id: str) -> List[str]:
        """Identifica via Cypher nativo todos os nós ocultos para `viewer_id` segundo regras de privacidade."""
        rec = session.run(
            """
            MATCH (viewer:User {id: $viewer_id})
            OPTIONAL MATCH (viewer)-[:BLOCKED]-(blockedUser:User)
            OPTIONAL MATCH (viewer)-[:MUTED]->(mutedUser:User)
            OPTIONAL MATCH (viewer)-[:FRIEND_OF]-(friendUser:User)
            WITH viewer,
                 collect(DISTINCT blockedUser.id) AS blockedIds,
                 collect(DISTINCT mutedUser.id) AS mutedIds,
                 collect(DISTINCT friendUser.id) AS friendIds
            MATCH (n)
            WHERE (n:User AND n.id <> $viewer_id AND n.id IN blockedIds)
               OR (n:Post AND EXISTS {
                    MATCH (a:User)-[:POSTED]->(n)
                    WHERE a.id <> $viewer_id AND (
                        a.id IN blockedIds
                        OR a.id IN mutedIds
                        OR toLower(CASE WHEN n.visibility IS NOT NULL AND n.visibility <> '' THEN n.visibility ELSE coalesce(a.privacy, 'public') END) = 'private'
                        OR (
                            toLower(CASE WHEN n.visibility IS NOT NULL AND n.visibility <> '' THEN n.visibility ELSE coalesce(a.privacy, 'public') END) = 'friends'
                            AND NOT a.id IN friendIds
                        )
                    )
                  })
               OR (n:Comment AND (
                    EXISTS {
                        MATCH (a:User)-[:POSTED]->(n)
                        WHERE a.id <> $viewer_id AND (
                            a.id IN blockedIds
                            OR a.id IN mutedIds
                            OR toLower(CASE WHEN n.visibility IS NOT NULL AND n.visibility <> '' THEN n.visibility ELSE coalesce(a.privacy, 'public') END) = 'private'
                            OR (
                                toLower(CASE WHEN n.visibility IS NOT NULL AND n.visibility <> '' THEN n.visibility ELSE coalesce(a.privacy, 'public') END) = 'friends'
                                AND NOT a.id IN friendIds
                            )
                        )
                    }
                    OR EXISTS {
                        MATCH (n)-[:COMMENTS_ON]->(p:Post)<-[:POSTED]-(pa:User)
                        WHERE pa.id <> $viewer_id AND (
                            pa.id IN blockedIds
                            OR pa.id IN mutedIds
                            OR toLower(CASE WHEN p.visibility IS NOT NULL AND p.visibility <> '' THEN p.visibility ELSE coalesce(pa.privacy, 'public') END) = 'private'
                            OR (
                                toLower(CASE WHEN p.visibility IS NOT NULL AND p.visibility <> '' THEN p.visibility ELSE coalesce(pa.privacy, 'public') END) = 'friends'
                                AND NOT pa.id IN friendIds
                            )
                        )
                    }
                  ))
            RETURN collect(DISTINCT n.id) AS hidden_ids
            """,
            viewer_id=viewer_id,
        ).single()
        if not rec:
            return []
        return [str(nid) for nid in rec["hidden_ids"] if nid is not None]

    def _resolve_endpoints(self, runner: Any, eids: Set[str]) -> Dict[str, Dict[str, Any]]:
        if not eids:
            return {}
        resolved: Dict[str, Dict[str, Any]] = {}
        res = runner.run(
            "MATCH (n) WHERE elementId(n) IN $eids "
            "RETURN elementId(n) AS eid, labels(n) AS labels, properties(n) AS props",
            eids=list(eids),
        )
        for rec in res:
            eid = str(rec["eid"])
            resolved[eid] = _record_node_from_fields(eid, list(rec["labels"]), dict(rec["props"]))
        return resolved

    def execute_cypher(
        self,
        query: str,
        params: Optional[Dict[str, Any]] = None,
        viewer_id: Optional[str] = None,
        enforce_privacy: bool = False,
    ) -> Dict[str, Any]:
        """Executa uma consulta Cypher nativa diretamente no servidor Neo4j."""
        started = time.perf_counter()
        clean_q = _strip_comments_and_semicolon(query)
        if not clean_q:
            raise ValueError("A consulta Cypher não pode estar vazia.")
        params = dict(params or {})

        try:
            with self.driver.session(database=self.database) as session:
                is_direct = bool(DIRECT_EXEC_RE.match(clean_q))
                query_type = "s" if is_direct else "r"
                effective_query = clean_q

                if not is_direct:
                    explain_summary = session.run(f"EXPLAIN {clean_q}", params).consume()
                    query_type = str(explain_summary.query_type or "r")
                    if query_type == "r":
                        effective_query = _expand_pdf_liked_alias(clean_q)

                assigned_ids: Dict[str, Tuple[str, str]] = {}
                endpoint_nodes: Dict[str, Dict[str, Any]] = {}
                privacy_applied = False

                if is_direct:
                    result = session.run(effective_query, params)
                    keys = list(result.keys())
                    records = list(result)
                    summary = result.consume()
                    rel_eids: Set[str] = set()
                    for rec in records:
                        for k in keys:
                            _collect_graph_elements(rec[k], rel_eids)
                    endpoint_nodes = self._resolve_endpoints(session, rel_eids)

                elif query_type == "r" and enforce_privacy and viewer_id:
                    hidden_ids = self._get_hidden_node_ids(session, viewer_id)
                    privacy_applied = True
                    tx = session.begin_transaction()
                    try:
                        if hidden_ids:
                            tx.run(
                                "MATCH (n) WHERE n.id IN $hidden_ids DETACH DELETE n",
                                hidden_ids=hidden_ids,
                            ).consume()
                        result = tx.run(effective_query, params)
                        keys = list(result.keys())
                        records = list(result)
                        summary = result.consume()
                        rel_eids = set()
                        for rec in records:
                            for k in keys:
                                _collect_graph_elements(rec[k], rel_eids)
                        endpoint_nodes = self._resolve_endpoints(tx, rel_eids)
                    finally:
                        tx.rollback()

                else:
                    tx = session.begin_transaction()
                    try:
                        result = tx.run(effective_query, params)
                        keys = list(result.keys())
                        records = list(result)
                        summary = result.consume()

                        if summary.counters.nodes_created > 0:
                            id_res = tx.run(
                                """
                                MATCH (n)
                                WHERE n.id IS NULL
                                SET n.id = toLower(substring(coalesce(labels(n)[0], 'nod'), 0, 3)) + '_' + substring(randomUUID(), 0, 8),
                                    n.created_at = coalesce(n.created_at, datetime())
                                RETURN elementId(n) AS eid, n.id AS nid, n.created_at AS created_at
                                """
                            )
                            for irec in id_res:
                                assigned_ids[str(irec["eid"])] = (
                                    str(irec["nid"]),
                                    _serialize_scalar(irec["created_at"]),
                                )

                        rel_eids = set()
                        for rec in records:
                            for k in keys:
                                _collect_graph_elements(rec[k], rel_eids)
                        endpoint_nodes = self._resolve_endpoints(tx, rel_eids)
                        tx.commit()
                    except Exception:
                        tx.rollback()
                        raise

                subgraph_nodes: Dict[str, Dict[str, Any]] = {}
                subgraph_edges: Dict[str, Dict[str, Any]] = {}
                rows: List[Dict[str, Any]] = []

                for rec in records:
                    row: Dict[str, Any] = {}
                    for k in keys:
                        row[k] = _serialize_cypher_value(
                            rec[k],
                            endpoint_nodes=endpoint_nodes,
                            assigned_ids=assigned_ids,
                            subgraph_nodes=subgraph_nodes,
                            subgraph_edges=subgraph_edges,
                        )
                    rows.append(row)

                counters = summary.counters
                elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
                return {
                    "query": query.strip(),
                    "columns": keys,
                    "rows": rows,
                    "row_count": len(rows),
                    "subgraph": {
                        "nodes": list(subgraph_nodes.values()),
                        "edges": list(subgraph_edges.values()),
                    },
                    "stats": {
                        "nodes_created": counters.nodes_created,
                        "edges_created": counters.relationships_created,
                        "properties_updated": counters.properties_set,
                        "items_deleted": counters.nodes_deleted + counters.relationships_deleted,
                        "labels_added": counters.labels_added,
                        "constraints_added": counters.constraints_added,
                        "indexes_added": counters.indexes_added,
                        "execution_ms": elapsed_ms,
                        "privacy_enforced": bool(privacy_applied),
                        "engine": "Neo4j",
                    },
                }

        except ClientError as exc:
            raise ValueError(f"Erro Cypher (Neo4j): {exc.message}") from exc
        except (ServiceUnavailable, AuthError) as exc:
            raise RuntimeError(f"Erro de conexão com o Neo4j ({self.uri}): {exc}") from exc
        except Neo4jError as exc:
            raise RuntimeError(f"Erro no Neo4j: {exc.message or exc}") from exc

    execute = execute_cypher

    def discover_communities(self) -> Dict[str, Any]:
        """Executa Label Propagation determinístico + Similaridade de Jaccard sobre o grafo Neo4j."""
        with self.driver.session(database=self.database) as session:
            users_map: Dict[str, Dict[str, Any]] = {}
            for rec in session.run(
                "MATCH (u:User) RETURN u.id AS id, u.name AS name, u.handle AS handle ORDER BY u.id"
            ):
                if rec["id"] is None:
                    continue
                uid = str(rec["id"])
                users_map[uid] = {
                    "id": uid,
                    "name": str(rec["name"] or uid),
                    "handle": str(rec["handle"] or ""),
                }

            user_ids = sorted(users_map.keys())
            if not user_ids:
                return {
                    "algorithm": "Label Propagation + Jaccard Similarity (Neo4j)",
                    "clusters": [],
                    "similar_pairs": [],
                }

            adj: Dict[str, Counter] = {uid: Counter() for uid in user_ids}
            user_communities: Dict[str, Set[str]] = {uid: set() for uid in user_ids}
            user_topics: Dict[str, Set[str]] = {uid: set() for uid in user_ids}
            entity_names: Dict[str, str] = {}
            blocked_pairs: Set[Tuple[str, str]] = set()

            for rec in session.run(
                "MATCH (a:User)-[r:BLOCKED|FRIEND_OF|FOLLOWS]->(b:User) "
                "RETURN a.id AS s, b.id AS t, type(r) AS rtype"
            ):
                s, t, rtype = str(rec["s"]), str(rec["t"]), str(rec["rtype"])
                if s not in adj or t not in adj:
                    continue
                if rtype == "BLOCKED":
                    blocked_pairs.add((min(s, t), max(s, t)))
                elif rtype == "FRIEND_OF":
                    adj[s][t] += 3
                    adj[t][s] += 3
                elif rtype == "FOLLOWS":
                    adj[s][t] += 2
                    adj[t][s] += 1

            for rec in session.run(
                "MATCH (u:User)-[:MEMBER_OF]->(c:Community) "
                "RETURN u.id AS uid, c.id AS cid, coalesce(c.name, c.id) AS cname"
            ):
                uid, cid = str(rec["uid"]), str(rec["cid"])
                if uid in user_communities:
                    user_communities[uid].add(cid)
                    entity_names[cid] = str(rec["cname"])

            for rec in session.run(
                "MATCH (u:User)-[:LIKES|POSTED|SHARES]->(:Post)-[:HAS_TOPIC]->(t:Topic) "
                "RETURN DISTINCT u.id AS uid, t.id AS tid, coalesce(t.name, t.id) AS tname"
            ):
                uid, tid = str(rec["uid"]), str(rec["tid"])
                if uid in user_topics:
                    user_topics[uid].add(tid)
                    entity_names[tid] = str(rec["tname"])

        for b1, b2 in blocked_pairs:
            adj[b1].pop(b2, None)
            adj[b2].pop(b1, None)

        for i, u1 in enumerate(user_ids):
            for u2 in user_ids[i + 1 :]:
                if (u1, u2) in blocked_pairs:
                    continue
                shared_comm = user_communities[u1] & user_communities[u2]
                if shared_comm:
                    adj[u1][u2] += len(shared_comm) * 2
                    adj[u2][u1] += len(shared_comm) * 2

        labels = {uid: idx for idx, uid in enumerate(user_ids)}
        for _ in range(15):
            changed = False
            for uid in user_ids:
                if not adj[uid]:
                    continue
                scores: Counter = Counter()
                for nbr, w in adj[uid].items():
                    scores[labels[nbr]] += w
                best_label = sorted(scores.items(), key=lambda x: (-x[1], x[0]))[0][0]
                if labels[uid] != best_label:
                    labels[uid] = best_label
                    changed = True
            if not changed:
                break

        grouped: Dict[int, List[str]] = defaultdict(list)
        for uid, lbl in labels.items():
            grouped[lbl].append(uid)

        clusters = []
        for idx, (_, members) in enumerate(
            sorted(grouped.items(), key=lambda item: (-len(item[1]), item[0])), start=1
        ):
            topic_counts: Counter = Counter()
            comm_counts: Counter = Counter()
            for m in members:
                for tid in user_topics[m]:
                    topic_counts[entity_names.get(tid, tid)] += 1
                for cid in user_communities[m]:
                    comm_counts[entity_names.get(cid, cid)] += 1

            top_topics = [name for name, _ in topic_counts.most_common(3)]
            top_comms = [name for name, _ in comm_counts.most_common(2)]
            internal_edges = 0
            for m in members:
                for nbr in adj[m]:
                    if nbr in members:
                        internal_edges += 1
            internal_edges //= 2
            max_possible = max(1, len(members) * (len(members) - 1) // 2)
            density = round(min(1.0, internal_edges / max_possible), 2) if len(members) > 1 else 1.0

            clusters.append(
                {
                    "cluster_id": f"cluster_{idx}",
                    "name": top_comms[0] if top_comms else (top_topics[0] if top_topics else f"Núcleo Social {idx}"),
                    "size": len(members),
                    "density": density,
                    "top_topics": top_topics,
                    "members": [users_map[uid] for uid in members],
                }
            )

        similar_pairs = []
        for i, u1 in enumerate(user_ids):
            set1 = user_communities[u1] | user_topics[u1]
            for u2 in user_ids[i + 1 :]:
                if (u1, u2) in blocked_pairs:
                    continue
                set2 = user_communities[u2] | user_topics[u2]
                union = set1 | set2
                if not union:
                    continue
                score = round(len(set1 & set2) / len(union), 2)
                if score >= 0.35:
                    shared_names = [entity_names.get(sid, sid) for sid in sorted(set1 & set2)]
                    similar_pairs.append(
                        {
                            "source_id": u1,
                            "source_name": users_map[u1]["name"],
                            "target_id": u2,
                            "target_name": users_map[u2]["name"],
                            "similarity": score,
                            "shared_interests": shared_names[:4],
                        }
                    )
        similar_pairs.sort(key=lambda x: -x["similarity"])

        return {
            "algorithm": "Label Propagation + Jaccard Similarity (Neo4j)",
            "clusters": clusters,
            "similar_pairs": similar_pairs[:10],
        }

    def _fetch_all_nodes_and_edges(self) -> Tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
        nodes: List[Dict[str, Any]] = []
        edges: List[Dict[str, Any]] = []
        with self.driver.session(database=self.database) as session:
            for rec in session.run(
                "MATCH (n) RETURN elementId(n) AS eid, labels(n) AS labels, properties(n) AS props"
            ):
                nodes.append(_record_node_from_fields(str(rec["eid"]), list(rec["labels"]), dict(rec["props"])))

            for rec in session.run(
                """
                MATCH (a)-[r]->(b)
                RETURN elementId(r) AS rid,
                       coalesce(a.id, elementId(a)) AS src,
                       coalesce(b.id, elementId(b)) AS tgt,
                       type(r) AS rtype,
                       properties(r) AS rprops
                """
            ):
                props = {str(k): _serialize_scalar(v) for k, v in dict(rec["rprops"]).items()}
                rid = str(props.get("id") or rec["rid"])
                edges.append(
                    {
                        "id": rid,
                        "source": str(rec["src"]),
                        "target": str(rec["tgt"]),
                        "type": str(rec["rtype"]),
                        "properties": props,
                        "created_at": str(props.get("timestamp") or props.get("created_at") or utc_now_iso()),
                    }
                )
        return nodes, edges

    def _build_schema_summary(
        self,
        nodes: List[Dict[str, Any]],
        edges: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        label_counts: Counter = Counter()
        shard_counts: Counter = Counter()
        for n in nodes:
            label_counts[n["label"]] += 1
            shard_counts[n["shard_key"]] += 1
        custom_labels = sorted(lbl for lbl in label_counts if lbl not in CORE_LABEL_SET)
        rel_counts = Counter(e["type"] for e in edges)

        constraints: List[str] = []
        indexes: List[str] = []
        try:
            with self.driver.session(database=self.database) as session:
                for rec in session.run("SHOW CONSTRAINTS YIELD name RETURN name"):
                    if rec["name"]:
                        constraints.append(str(rec["name"]))
                for rec in session.run("SHOW INDEXES YIELD name, type WHERE type <> 'LOOKUP' RETURN name"):
                    if rec["name"]:
                        indexes.append(str(rec["name"]))
        except Neo4jError:
            pass

        return {
            "total_nodes": len(nodes),
            "total_edges": len(edges),
            "core_node_types": CORE_NODE_TYPES,
            "core_relationship_types": CORE_RELATIONSHIP_TYPES,
            "label_counts": dict(label_counts),
            "custom_labels": custom_labels,
            "relationship_counts": dict(rel_counts),
            "shard_distribution": dict(sorted(shard_counts.items())),
            "constraints": sorted(constraints),
            "indexes": sorted(indexes),
            "database_engine": "Neo4j",
            "neo4j_uri": self.uri,
        }

    def get_schema_summary(self) -> Dict[str, Any]:
        nodes, edges = self._fetch_all_nodes_and_edges()
        return self._build_schema_summary(nodes, edges)

    def export_snapshot(self, viewer_id: Optional[str] = None) -> Dict[str, Any]:
        nodes, edges = self._fetch_all_nodes_and_edges()
        privacy_ctx = self.get_privacy_context(viewer_id) if viewer_id else None
        return {
            "nodes": nodes,
            "edges": edges,
            "schema": self._build_schema_summary(nodes, edges),
            "privacy_context": (
                {k: sorted(list(v)) for k, v in privacy_ctx.items()} if privacy_ctx else None
            ),
        }

    def export_cypher_script(self) -> str:
        """Gera script Cypher completo (constraints, índices, nós e relacionamentos) a partir do Neo4j."""
        nodes, edges = self._fetch_all_nodes_and_edges()
        node_by_id = {n["id"]: n for n in nodes}

        lines = [
            "// =====================================================================",
            "// X4Good — Exportação Completa do Banco de Dados em Grafo (Neo4j Cypher)",
            f"// Gerado em: {utc_now_iso()}",
            "// =====================================================================",
            "",
            "// 1. Constraints de Unicidade (Slide 285)",
        ]
        for item in CORE_NODE_TYPES:
            lbl = item["label"]
            lines.append(
                f"CREATE CONSTRAINT {lbl.lower()}_id_unique IF NOT EXISTS FOR (n:{lbl}) REQUIRE n.id IS UNIQUE;"
            )
        lines.append("")
        lines.append("// 2. Índices de Busca (Slide 297)")
        for idx_name, lbl, prop in SCHEMA_INDEX_SPECS:
            lines.append(f"CREATE INDEX {idx_name} IF NOT EXISTS FOR (n:{lbl}) ON (n.{prop});")

        lines.append("")
        lines.append("// 3. Criação dos Nós")
        for node in sorted(nodes, key=lambda n: (n["label"], n["id"])):
            props_str = _format_cypher_map(node["properties"])
            lines.append(f"CREATE (:{node['label']} {props_str});")

        lines.append("")
        lines.append("// 4. Criação dos Relacionamentos Direcionados (propriedades temporais e contextuais)")
        for edge in sorted(edges, key=lambda e: (e["type"], e["source"], e["target"])):
            src = node_by_id.get(edge["source"])
            tgt = node_by_id.get(edge["target"])
            if not src or not tgt:
                continue
            props_str = _format_cypher_map(edge["properties"])
            lines.append(
                f"MATCH (a:{src['label']} {{id: {json.dumps(src['id'], ensure_ascii=False)}}}), "
                f"(b:{tgt['label']} {{id: {json.dumps(tgt['id'], ensure_ascii=False)}}}) "
                f"CREATE (a)-[:{edge['type']} {props_str}]->(b);"
            )
        return "\n".join(lines) + "\n"

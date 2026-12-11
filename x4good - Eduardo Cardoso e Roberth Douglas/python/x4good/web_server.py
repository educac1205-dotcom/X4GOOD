from __future__ import annotations

import json
import mimetypes
import os
import re
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any, Dict, Optional, Tuple
from urllib.parse import parse_qs, unquote, urlparse

from .ai_service import analyze_graph_structure, translate_nl_to_cypher
from .graph_db import Neo4jGraphDB
from .recommendations import get_recommendations_for_user
from .seed import seed_x4good_database

USER_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
MAX_BODY_BYTES = 1_048_576


def load_dotenv_file(dotenv_path: str) -> None:
    """Carregador mínimo de arquivo .env (não sobrescreve variáveis de ambiente já definidas no SO)."""
    if not os.path.isfile(dotenv_path):
        return
    try:
        with open(dotenv_path, "r", encoding="utf-8") as fh:
            for raw_line in fh:
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, val = line.split("=", 1)
                key = key.strip()
                val = val.strip().strip('"').strip("'")
                if key and key not in os.environ:
                    os.environ[key] = val
    except OSError:
        return


def create_x4good_server(
    host: str = "0.0.0.0",
    port: int = 3000,
    neo4j_uri: Optional[str] = None,
    neo4j_user: Optional[str] = None,
    neo4j_password: Optional[str] = None,
    neo4j_database: Optional[str] = None,
    static_dir: Optional[str] = None,
    db: Optional[Neo4jGraphDB] = None,
) -> Tuple[ThreadingHTTPServer, Neo4jGraphDB]:
    """Cria e configura a instância ThreadingHTTPServer da X4Good conectada ao Neo4j."""
    project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    load_dotenv_file(os.path.join(project_root, ".env"))

    bundled_static = os.path.join(os.path.dirname(__file__), "static")
    dist_static = os.path.join(project_root, "dist")
    default_static = bundled_static if os.path.isdir(bundled_static) else dist_static
    resolved_static = os.path.realpath(static_dir or default_static)

    graph_db = db or Neo4jGraphDB(
        uri=neo4j_uri,
        user=neo4j_user,
        password=neo4j_password,
        database=neo4j_database,
    )
    node_count, _ = graph_db.count_nodes_and_edges()
    if node_count == 0:
        seed_x4good_database(graph_db)

    class X4GoodWebHandler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.0"

        def log_message(self, format: str, *args: Any) -> None:
            return

        def _send_bytes(
            self,
            status: int,
            body: bytes,
            content_type: str,
            extra_headers: Optional[Dict[str, str]] = None,
        ) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Connection", "close")
            if extra_headers:
                for k, v in extra_headers.items():
                    self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def _send_json(self, status: int, payload: Dict[str, Any]) -> None:
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            self._send_bytes(status, body, "application/json; charset=utf-8")

        def _read_json_body(self) -> Dict[str, Any]:
            raw_len = self.headers.get("Content-Length", "0")
            try:
                length = int(raw_len)
            except ValueError as exc:
                raise ValueError("Cabeçalho Content-Length inválido.") from exc
            if length < 0 or length > MAX_BODY_BYTES:
                raise ValueError("Corpo da requisição excede o limite de 1 MB.")
            if length == 0:
                return {}
            raw = self.rfile.read(length).decode("utf-8")
            data = json.loads(raw) if raw.strip() else {}
            if not isinstance(data, dict):
                raise ValueError("JSON inválido: esperado objeto.")
            return data

        def _serve_static(self, req_path: str) -> None:
            decoded = unquote(req_path)
            if "\x00" in decoded:
                self._send_json(400, {"error": "Caminho inválido."})
                return

            rel = decoded.lstrip("/")
            if not rel:
                rel = "index.html"

            candidate = os.path.realpath(os.path.join(resolved_static, rel))
            static_prefix = resolved_static + os.sep
            if candidate != resolved_static and not candidate.startswith(static_prefix):
                self._send_json(403, {"error": "Acesso negado."})
                return

            if os.path.isfile(candidate):
                target = candidate
            else:
                if "." in os.path.basename(rel):
                    self._send_json(404, {"error": "Arquivo não encontrado."})
                    return
                index_file = os.path.realpath(os.path.join(resolved_static, "index.html"))
                if not index_file.startswith(static_prefix) or not os.path.isfile(index_file):
                    self._send_bytes(
                        503,
                        b"Build da interface nao encontrado em python/x4good/static/.",
                        "text/plain; charset=utf-8",
                    )
                    return
                target = index_file

            mime, _ = mimetypes.guess_type(target)
            content_type = mime or "application/octet-stream"
            if content_type.startswith("text/") or content_type in (
                "application/javascript",
                "application/json",
                "image/svg+xml",
            ):
                content_type = f"{content_type}; charset=utf-8"

            with open(target, "rb") as fh:
                content = fh.read()

            cache_header = (
                "public, max-age=31536000, immutable"
                if "/assets/" in req_path
                else "no-cache"
            )
            self._send_bytes(200, content, content_type, {"Cache-Control": cache_header})

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            raw_path = parsed.path or "/"
            path = raw_path.rstrip("/") or "/"
            qs = parse_qs(parsed.query)

            api_path = path[4:] if path.startswith("/api/") else ("" if path == "/api" else None)

            if api_path is None:
                self._serve_static(raw_path)
                return

            try:
                if api_path == "/health":
                    nodes_total, edges_total = graph_db.count_nodes_and_edges()
                    self._send_json(
                        200,
                        {
                            "status": "ok",
                            "engine": "Neo4j (Driver Oficial Python)",
                            "runtime": "python+neo4j",
                            "neo4j_uri": graph_db.uri,
                            "neo4j_database": graph_db.database or "(default)",
                            "nodes": nodes_total,
                            "edges": edges_total,
                        },
                    )
                    return

                if api_path == "/graph":
                    viewer_id = qs.get("viewerId", [None])[0]
                    if viewer_id is not None:
                        viewer_id = viewer_id.strip() or None
                    self._send_json(200, graph_db.export_snapshot(viewer_id=viewer_id))
                    return

                if api_path.startswith("/recommendations/"):
                    user_id = api_path.split("/recommendations/", 1)[1].strip()
                    if not USER_ID_RE.match(user_id):
                        self._send_json(400, {"error": "Identificador de usuário inválido."})
                        return
                    data = get_recommendations_for_user(graph_db, user_id)
                    self._send_json(200, data)
                    return

                if api_path == "/communities/discover":
                    self._send_json(200, graph_db.discover_communities())
                    return

                if api_path == "/export/cypher":
                    script = graph_db.export_cypher_script().encode("utf-8")
                    self._send_bytes(
                        200,
                        script,
                        "text/plain; charset=utf-8",
                        {
                            "Content-Disposition": 'attachment; filename="x4good_neo4j_export.cypher"',
                        },
                    )
                    return

                self._send_json(404, {"error": f"Rota de API não encontrada: {path}"})
            except KeyError as exc:
                self._send_json(404, {"error": str(exc)})
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
            except Exception as exc:
                self._send_json(500, {"error": f"Erro interno no servidor Python/Neo4j: {exc}"})

        def do_POST(self) -> None:
            parsed = urlparse(self.path)
            path = (parsed.path or "/").rstrip("/") or "/"
            api_path = path[4:] if path.startswith("/api/") else None

            if api_path is None:
                self._send_json(404, {"error": f"Rota não encontrada: {path}"})
                return

            try:
                body = self._read_json_body()

                if api_path == "/cypher":
                    query = body.get("query")
                    if not isinstance(query, str) or not query.strip():
                        self._send_json(400, {"error": "Informe uma consulta Cypher válida."})
                        return
                    if len(query) > 8000:
                        self._send_json(400, {"error": "Consulta Cypher excede o tamanho máximo permitido."})
                        return
                    params = body.get("params") if isinstance(body.get("params"), dict) else {}
                    viewer_id = body.get("viewerId") if isinstance(body.get("viewerId"), str) else None
                    enforce_privacy = bool(body.get("enforcePrivacy", False))
                    result = graph_db.execute_cypher(
                        query,
                        params=params,
                        viewer_id=viewer_id,
                        enforce_privacy=enforce_privacy,
                    )
                    self._send_json(200, result)
                    return

                if api_path == "/reset":
                    seed_x4good_database(graph_db)
                    self._send_json(200, {"status": "reset", "schema": graph_db.get_schema_summary()})
                    return

                if api_path == "/ai/nl-to-cypher":
                    question = str(body.get("question") or "").strip()
                    viewer_id = str(body.get("viewerId") or "u1").strip()
                    if not question or len(question) > 600:
                        self._send_json(
                            400,
                            {"error": "Descreva sua pergunta em português (até 600 caracteres)."},
                        )
                        return
                    snapshot = graph_db.export_snapshot(viewer_id=viewer_id)
                    result = translate_nl_to_cypher(question, viewer_id, snapshot)
                    self._send_json(200, result)
                    return

                if api_path == "/ai/analyze":
                    focus = str(body.get("focus") or "geral").strip()[:300]
                    viewer_id = str(body.get("viewerId") or "u1").strip()
                    snapshot = graph_db.export_snapshot(viewer_id=viewer_id)
                    discovery = graph_db.discover_communities()
                    result = analyze_graph_structure(focus, snapshot, discovery)
                    self._send_json(200, result)
                    return

                self._send_json(404, {"error": f"Rota de API não encontrada: {path}"})
            except KeyError as exc:
                self._send_json(404, {"error": str(exc)})
            except ValueError as exc:
                self._send_json(400, {"error": str(exc)})
            except RuntimeError as exc:
                self._send_json(500, {"error": str(exc)})
            except Exception as exc:
                self._send_json(500, {"error": f"Erro ao processar requisição: {exc}"})

    server = ThreadingHTTPServer((host, port), X4GoodWebHandler)
    return server, graph_db


def run_server(
    host: str = "0.0.0.0",
    port: Optional[int] = None,
    open_browser: bool = False,
    reset_db: bool = False,
    neo4j_uri: Optional[str] = None,
    neo4j_user: Optional[str] = None,
    neo4j_password: Optional[str] = None,
    neo4j_database: Optional[str] = None,
) -> None:
    import threading
    import webbrowser

    target_port = port if port is not None else int(os.environ.get("PORT", "3000"))
    server, graph_db = create_x4good_server(
        host=host,
        port=target_port,
        neo4j_uri=neo4j_uri,
        neo4j_user=neo4j_user,
        neo4j_password=neo4j_password,
        neo4j_database=neo4j_database,
    )
    if reset_db:
        seed_x4good_database(graph_db)

    local_url = f"http://localhost:{target_port}"
    print(f"X4Good (Python + Neo4j) iniciado em {local_url}", flush=True)
    print(f"Conectado ao Neo4j em {graph_db.uri} (database: {graph_db.database or 'default'})", flush=True)
    if "localhost" in graph_db.uri or "127.0.0.1" in graph_db.uri:
        print("Neo4j Browser disponível em http://localhost:7474", flush=True)
    print("Pressione Ctrl+C para encerrar o servidor.", flush=True)

    if open_browser:
        threading.Timer(0.6, lambda: webbrowser.open(local_url)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServidor X4Good encerrado.", flush=True)
    finally:
        server.server_close()
        graph_db.close()

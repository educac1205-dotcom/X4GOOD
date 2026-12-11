from __future__ import annotations

import argparse
import os
import sys

ROOT_DIR = os.path.dirname(os.path.abspath(__file__))
PY_PKG_DIR = os.path.join(ROOT_DIR, "python")
if PY_PKG_DIR not in sys.path:
    sys.path.insert(0, PY_PKG_DIR)

from x4good.web_server import run_server


def main() -> None:
    parser = argparse.ArgumentParser(
        description="X4Good — Plataforma Social em Banco de Dados em Grafo (Python + Neo4j)"
    )
    parser.add_argument(
        "--host",
        default=os.environ.get("HOST", "0.0.0.0"),
        help="Endereço de escuta HTTP (padrão: 0.0.0.0)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=int(os.environ.get("PORT", "3000")),
        help="Porta HTTP (padrão: 3000)",
    )
    parser.add_argument(
        "--open",
        action="store_true",
        help="Abre automaticamente o navegador em http://localhost:<porta>",
    )
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Restaura os dados iniciais do grafo no Neo4j antes de iniciar o servidor",
    )
    parser.add_argument(
        "--neo4j-uri",
        default=None,
        help="URI Bolt/Neo4j (ex.: bolt://localhost:7687 ou neo4j+s://xxxx.databases.neo4j.io)",
    )
    parser.add_argument(
        "--neo4j-user",
        default=None,
        help="Usuário do Neo4j (padrão: NEO4J_USER ou 'neo4j')",
    )
    parser.add_argument(
        "--neo4j-password",
        default=None,
        help="Senha do Neo4j (padrão: NEO4J_PASSWORD ou 'x4good123')",
    )
    parser.add_argument(
        "--neo4j-database",
        default=None,
        help="Nome do banco no Neo4j (padrão: NEO4J_DATABASE ou 'neo4j')",
    )
    args = parser.parse_args()
    run_server(
        host=args.host,
        port=args.port,
        open_browser=args.open,
        reset_db=args.reset,
        neo4j_uri=args.neo4j_uri,
        neo4j_user=args.neo4j_user,
        neo4j_password=args.neo4j_password,
        neo4j_database=args.neo4j_database,
    )


if __name__ == "__main__":
    main()

from __future__ import annotations

import http.client
import json
import os
import socket
import time
import urllib.error
import urllib.request
from typing import Any, Dict, List

DEFAULT_PRIMARY_MODEL = "gemini-4-hydrogen"
DEFAULT_FALLBACK_MODELS: List[str] = [
    "gemini-3.1-flash-lite",
    "gemini-3.5-flash",
    "gemini-flash-lite-latest",
    "gemini-2.5-flash-lite",
]
PRIMARY_GEMINI_MODEL = os.environ.get("GEMINI_MODEL", DEFAULT_PRIMARY_MODEL).strip() or DEFAULT_PRIMARY_MODEL
FALLBACK_GEMINI_MODELS: List[str] = [
    m for m in [PRIMARY_GEMINI_MODEL, *DEFAULT_FALLBACK_MODELS] if m
]

GEMINI_MODELS: List[str] = list(dict.fromkeys(FALLBACK_GEMINI_MODELS))
TRANSIENT_HTTP_CODES = {500, 502, 503, 504}
DEFAULT_TIMEOUT_SECONDS = 25


def _get_models() -> List[str]:
    primary = (os.environ.get("GEMINI_MODEL") or DEFAULT_PRIMARY_MODEL).strip() or DEFAULT_PRIMARY_MODEL
    return list(dict.fromkeys([primary, *DEFAULT_FALLBACK_MODELS]))


def _get_timeout_seconds() -> int:
    raw = (os.environ.get("GEMINI_TIMEOUT_SECONDS") or "").strip()
    if raw:
        try:
            return max(5, int(raw))
        except ValueError:
            pass
    return DEFAULT_TIMEOUT_SECONDS


def _endpoint_for_model(model: str) -> str:
    return f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


def _get_api_key() -> str:
    api_key = (os.environ.get("GEMINI_API_KEY") or "").strip()
    if not api_key or api_key == "MY_GEMINI_API_KEY":
        raise RuntimeError(
            "Chave GEMINI_API_KEY não configurada no servidor. Configure-a em Settings > Secrets para usar as análises de IA."
        )
    return api_key


def _extract_http_error_detail(exc: urllib.error.HTTPError) -> str:
    try:
        err_body = exc.read().decode("utf-8")
        parsed_err = json.loads(err_body)
        return str(parsed_err.get("error", {}).get("message") or err_body)
    except Exception:
        return str(exc)


def _call_gemini_json(
    prompt: str,
    system_instruction: str,
    response_schema: Dict[str, Any],
) -> Dict[str, Any]:
    api_key = _get_api_key()

    payload = {
        "systemInstruction": {
            "parts": [{"text": system_instruction}],
        },
        "contents": [
            {
                "role": "user",
                "parts": [{"text": prompt}],
            }
        ],
        "generationConfig": {
            "responseMimeType": "application/json",
            "responseSchema": response_schema,
        },
    }
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8")

    last_error: RuntimeError | None = None
    models = _get_models()
    timeout_seconds = _get_timeout_seconds()

    for model_idx, model in enumerate(models):
        max_attempts = 2
        for attempt in range(max_attempts):
            req = urllib.request.Request(
                _endpoint_for_model(model),
                data=data,
                method="POST",
                headers={
                    "Content-Type": "application/json; charset=utf-8",
                    "x-goog-api-key": api_key,
                    "User-Agent": "aistudio-build",
                },
            )
            started_at = time.monotonic()
            try:
                with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:
                    raw = resp.read().decode("utf-8")
                body = json.loads(raw)
                candidates = body.get("candidates") or []
                if not candidates:
                    raise RuntimeError("A API Gemini retornou resposta vazia.")
                parts = candidates[0].get("content", {}).get("parts") or []
                text = "".join(
                    str(p.get("text", "")) for p in parts if isinstance(p, dict)
                ).strip()
                if not text:
                    raise RuntimeError("A API Gemini não retornou conteúdo textual JSON.")
                return json.loads(text)
            except urllib.error.HTTPError as exc:
                detail = _extract_http_error_detail(exc)
                if exc.code in (400, 403):
                    raise RuntimeError(
                        f"Falha de autenticação ou permissão na API Gemini ({exc.code}): verifique a chave em Settings > Secrets. Detalhe: {detail}"
                    ) from exc
                if exc.code == 429:
                    last_error = RuntimeError(
                        f"Limite de cota atingido na API Gemini (429) para {model}. Detalhe: {detail}"
                    )

                    if model_idx + 1 < len(models):
                        break
                    raise last_error from exc
                if exc.code == 404 and model_idx + 1 < len(models):
                    last_error = RuntimeError(
                        f"Modelo Gemini indisponível ({model}): {detail}"
                    )
                    break
                if exc.code in TRANSIENT_HTTP_CODES:
                    last_error = RuntimeError(
                        f"Serviço Gemini temporariamente sobrecarregado ({exc.code}). Tente novamente em alguns segundos. Detalhe: {detail}"
                    )
                    elapsed = time.monotonic() - started_at
                    
                    if attempt + 1 < max_attempts and elapsed < 8.0:
                        time.sleep(0.8 * (2 ** attempt))
                        continue
                    
                    break
                raise RuntimeError(f"Erro da API Gemini ({exc.code}): {detail}") from exc
            except (TimeoutError, socket.timeout):
                last_error = RuntimeError(
                    f"Tempo limite excedido ({timeout_seconds}s) ao aguardar resposta da API Gemini ({model}). Tente novamente em alguns segundos."
                )
                
                break
            except (urllib.error.URLError, http.client.HTTPException, OSError) as exc:
                reason = getattr(exc, "reason", exc)
                if isinstance(reason, (TimeoutError, socket.timeout)):
                    last_error = RuntimeError(
                        f"Tempo limite excedido ({timeout_seconds}s) ao aguardar resposta da API Gemini ({model}). Tente novamente em alguns segundos."
                    )
                    break
                last_error = RuntimeError(f"Erro de conexão com a API Gemini: {reason}")
                if attempt + 1 < max_attempts:
                    time.sleep(0.8 * (2 ** attempt))
                    continue
                break

    if last_error is not None:
        raise last_error
    raise RuntimeError("Não foi possível obter resposta da API Gemini.")


def _build_schema_context(snapshot: Dict[str, Any]) -> str:
    """Builds an exact schema description (node properties, edge patterns, and sample entities)."""
    nodes = snapshot.get("nodes", [])
    edges = snapshot.get("edges", [])
    node_label_by_id = {n["id"]: n.get("label", "Entity") for n in nodes if "id" in n}

    label_props: Dict[str, List[str]] = {}
    for n in nodes:
        lbl = str(n.get("label") or "")
        if not lbl:
            continue
        props = label_props.setdefault(lbl, [])
        for k in (n.get("properties") or {}).keys():
            if k not in props:
                props.append(k)

    edge_patterns: Dict[str, set[str]] = {}
    edge_props: Dict[str, List[str]] = {}
    for e in edges:
        rtype = str(e.get("type") or "")
        if not rtype:
            continue
        src_lbl = node_label_by_id.get(e.get("source"), "Entity")
        tgt_lbl = node_label_by_id.get(e.get("target"), "Entity")
        edge_patterns.setdefault(rtype, set()).add(f"(:{src_lbl})-[:{rtype}]->(:{tgt_lbl})")
        eprops = edge_props.setdefault(rtype, [])
        for k in (e.get("properties") or {}).keys():
            if k not in eprops:
                eprops.append(k)

    node_lines = [
        f"  - :{lbl} {{{', '.join(props)}}}"
        for lbl, props in sorted(label_props.items())
    ]
    edge_lines = []
    for rtype in sorted(edge_patterns.keys()):
        pats = ", ".join(sorted(edge_patterns[rtype]))
        props = ", ".join(edge_props.get(rtype, []))
        edge_lines.append(f"  - {pats} (props: {props})" if props else f"  - {pats}")

    sample_users = [
        f"{n['id']}: {n['properties'].get('name', n['id'])} ({n['properties'].get('handle', '')})"
        for n in nodes
        if n.get("label") == "User"
    ][:8]
    sample_locations = sorted(
        {
            str(n.get("properties", {}).get("city", ""))
            for n in nodes
            if n.get("label") == "Location" and n.get("properties", {}).get("city")
        }
    )
    sample_topics = sorted(
        {
            str(n.get("properties", {}).get("name", ""))
            for n in nodes
            if n.get("label") == "Topic" and n.get("properties", {}).get("name")
        }
    )
    sample_communities = sorted(
        {
            str(n.get("properties", {}).get("name", ""))
            for n in nodes
            if n.get("label") == "Community" and n.get("properties", {}).get("name")
        }
    )

    parts = [
        "Nós e propriedades EXATAS disponíveis (use SOMENTE estes nomes de propriedade):",
        *node_lines,
        "Relacionamentos direcionados disponíveis:",
        *edge_lines,
    ]
    if sample_users:
        parts.append(f"Usuários existentes: {'; '.join(sample_users)}")
    if sample_locations:
        parts.append(f"Cidades em Location.city: {', '.join(sample_locations)}")
    if sample_topics:
        parts.append(f"Tópicos em Topic.name: {', '.join(sample_topics)}")
    if sample_communities:
        parts.append(f"Comunidades em Community.name: {', '.join(sample_communities)}")
    return "\n".join(parts)


CYPHER_ENGINE_RULES = (
    "- Regras do Neo4j 5 Cypher (X4Good):\n"
    "  * Gere consultas Cypher 100% válidas para Neo4j 5 (suporta MATCH, OPTIONAL MATCH, WHERE, WHERE NOT EXISTS { ... }, WITH, "
    "CREATE, MERGE, SET, REMOVE, DELETE, DETACH DELETE, RETURN, DISTINCT, AS, COUNT(), COLLECT(), SUM(), AVG(), ORDER BY, LIMIT, "
    "caminhos de tamanho variável [:REL*1..5], labels(), type(), toLower(), toUpper(), datetime()).\n"
    "  * Prefira o tipo de relacionamento :LIKES (conforme Seção 2.2 do esquema) e evite cláusulas deprecated do Neo4j 3/4.\n"
    "  * Use SEMPRE os nomes exatos de propriedades do esquema (por exemplo, Location usa l.city e l.state, NUNCA l.name; Post usa p.title e p.content; Hashtag usa h.tag; Device usa d.model; Event usa e.title; Comment usa c.text).\n"
)


def translate_nl_to_cypher(
    question: str,
    viewer_id: str,
    snapshot: Dict[str, Any],
) -> Dict[str, Any]:
    schema_context = _build_schema_context(snapshot)

    system_instruction = (
        "Você é um especialista em banco de dados em grafo e Cypher para a plataforma social X4Good.\n"
        "Converta a pergunta do usuário em uma consulta Cypher válida, executável e concisa usando exclusivamente os rótulos, relacionamentos e propriedades exatas do esquema atual:\n"
        f"{schema_context}\n"
        f"{CYPHER_ENGINE_RULES}"
        'Retorne sempre um JSON com os campos "cypher" (apenas a consulta executável sem markdown) '
        'e "explanation" (explicação curta em português do que a consulta faz).'
    )

    schema = {
        "type": "OBJECT",
        "properties": {
            "cypher": {"type": "STRING", "description": "Consulta Cypher executável"},
            "explanation": {"type": "STRING", "description": "Explicação clara em português"},
        },
        "required": ["cypher", "explanation"],
    }

    return _call_gemini_json(
        prompt=f"Usuário ativo: {viewer_id}\nPergunta: {question}",
        system_instruction=system_instruction,
        response_schema=schema,
    )


def analyze_graph_structure(
    focus: str,
    snapshot: Dict[str, Any],
    discovery: Dict[str, Any],
) -> Dict[str, Any]:
    schema_context = _build_schema_context(snapshot)
    compact_summary = {
        "total_nodes": snapshot.get("schema", {}).get("total_nodes"),
        "total_edges": snapshot.get("schema", {}).get("total_edges"),
        "label_counts": snapshot.get("schema", {}).get("label_counts"),
        "custom_labels": snapshot.get("schema", {}).get("custom_labels"),
        "relationship_counts": snapshot.get("schema", {}).get("relationship_counts"),
        "clusters": discovery.get("clusters", []),
        "similar_pairs": discovery.get("similar_pairs", []),
        "privacy_context": snapshot.get("privacy_context"),
    }

    system_instruction = (
        "Você é um analista de redes complexas e bancos de dados em grafo para a plataforma X4Good.\n"
        "Com base exclusivamente nos dados reais do grafo fornecidos, produza uma análise concisa em português "
        "cobrindo estrutura social, descoberta de comunidades, oportunidades de recomendação e postura de privacidade.\n"
        f"Esquema real do grafo para gerar suggested_cypher executável:\n{schema_context}\n"
        f"{CYPHER_ENGINE_RULES}"
        'Retorne JSON com "summary" (parágrafo objetivo), "insights" (lista de 3 a 4 achados concretos baseados nos números reais) '
        'e "suggested_cypher" (uma consulta Cypher válida e executável no Neo4j 5 para investigar o achado principal).'
    )

    schema = {
        "type": "OBJECT",
        "properties": {
            "summary": {"type": "STRING"},
            "insights": {"type": "ARRAY", "items": {"type": "STRING"}},
            "suggested_cypher": {"type": "STRING"},
        },
        "required": ["summary", "insights", "suggested_cypher"],
    }

    return _call_gemini_json(
        prompt=f"Foco da análise: {focus}\nResumo estrutural do grafo X4Good:\n{json.dumps(compact_summary, ensure_ascii=False)}",
        system_instruction=system_instruction,
        response_schema=schema,
    )

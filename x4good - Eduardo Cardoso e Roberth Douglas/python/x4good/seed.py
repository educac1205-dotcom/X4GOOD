from __future__ import annotations

from typing import Any, Dict, List, Tuple

from .graph_db import Neo4jGraphDB


def seed_x4good_database(db: Neo4jGraphDB) -> None:
    """Limpa e repopula o banco Neo4j X4Good em transação explícita ACID."""
    db.ensure_constraints_and_indexes()

    users = [
        {
            "id": "u1",
            "name": "Ana Clara Silva",
            "handle": "@anaclara",
            "bio": "Pesquisadora em bancos de dados em grafo e sistemas distribuídos para impacto social.",
            "role": "Engenheira de Dados",
            "privacy": "public",
            "created_at": "2026-01-10T09:00:00Z",
        },
        {
            "id": "u2",
            "name": "Bruno Mendes",
            "handle": "@bmendes",
            "bio": "Arquiteto Python & IA responsável. Apaixonado por redes complexas e comunidades abertas.",
            "role": "Cientista de IA",
            "privacy": "public",
            "created_at": "2026-01-12T11:30:00Z",
        },
        {
            "id": "u3",
            "name": "Carla Oliveira",
            "handle": "@carla.oliv",
            "bio": "Coordenadora de projetos de sustentabilidade urbana e dados cívicos em Curitiba.",
            "role": "Urbanista de Dados",
            "privacy": "public",
            "created_at": "2026-01-14T14:20:00Z",
        },
        {
            "id": "u4",
            "name": "Diego Ferreira",
            "handle": "@diego_dev",
            "bio": "Desenvolvedor full-stack e entusiasta de Neo4j, Cypher e privacidade digital.",
            "role": "Dev Backend",
            "privacy": "friends",
            "created_at": "2026-01-16T08:45:00Z",
        },
        {
            "id": "u5",
            "name": "Elena Rocha",
            "handle": "@elenarocha",
            "bio": "Professora de Engenharia de Software e sistemas de recomendação personalizados.",
            "role": "Docente / Pesquisadora",
            "privacy": "public",
            "created_at": "2026-01-18T16:10:00Z",
        },
        {
            "id": "u6",
            "name": "Felipe Costa",
            "handle": "@felipecosta",
            "bio": "Especialista em segurança da informação e governança de dados em redes sociais.",
            "role": "Analista de Segurança",
            "privacy": "public",
            "created_at": "2026-01-20T10:05:00Z",
        },
        {
            "id": "u7",
            "name": "Gabriela Martins",
            "handle": "@gabimartins",
            "bio": "Criadora de conteúdo educacional sobre tecnologia aberta e acessibilidade.",
            "role": "Educadora Digital",
            "privacy": "private",
            "created_at": "2026-01-22T19:00:00Z",
        },
        {
            "id": "u8",
            "name": "Henrique Lima",
            "handle": "@hlima_bot",
            "bio": "Divulgação comercial automatizada de campanhas promocionais.",
            "role": "Promotor",
            "privacy": "public",
            "created_at": "2026-01-25T07:15:00Z",
        },
    ]

    topics = [
        {"id": "t1", "name": "Banco de Dados em Grafo", "description": "Modelagem de nós, arestas e travessias Cypher", "created_at": "2026-01-10T09:00:00Z"},
        {"id": "t2", "name": "Inteligência Artificial", "description": "Recomendações inteligentes e análises orientadas por IA", "created_at": "2026-01-10T09:00:00Z"},
        {"id": "t3", "name": "Sustentabilidade", "description": "Projetos de impacto ambiental e cidades inteligentes", "created_at": "2026-01-10T09:00:00Z"},
        {"id": "t4", "name": "Privacidade Digital", "description": "Consultas com respeito à privacidade, bloqueios e LGPD", "created_at": "2026-01-10T09:00:00Z"},
        {"id": "t5", "name": "Educação Aberta", "description": "Comunidades acadêmicas e compartilhamento de conhecimento", "created_at": "2026-01-10T09:00:00Z"},
    ]

    hashtags = [
        {"id": "h1", "tag": "#X4Good", "created_at": "2026-01-10T09:00:00Z"},
        {"id": "h2", "tag": "#Grafos", "created_at": "2026-01-10T09:00:00Z"},
        {"id": "h3", "tag": "#Cypher", "created_at": "2026-01-10T09:00:00Z"},
        {"id": "h4", "tag": "#IAEtica", "created_at": "2026-01-10T09:00:00Z"},
        {"id": "h5", "tag": "#Sustentabilidade", "created_at": "2026-01-10T09:00:00Z"},
        {"id": "h6", "tag": "#Privacidade", "created_at": "2026-01-10T09:00:00Z"},
    ]

    communities = [
        {
            "id": "c1",
            "name": "Grafos & Dados BR",
            "description": "Comunidade brasileira dedicada a bancos de dados em grafo, Neo4j e Python.",
            "category": "Tecnologia",
            "created_at": "2026-01-11T10:00:00Z",
        },
        {
            "id": "c2",
            "name": "IA para o Bem",
            "description": "Pesquisadores e estudantes construindo ferramentas de IA éticas e abertas.",
            "category": "Inteligência Artificial",
            "created_at": "2026-01-13T12:00:00Z",
        },
        {
            "id": "c3",
            "name": "Cidades Sustentáveis",
            "description": "Dados abertos e mobilização social para sustentabilidade urbana.",
            "category": "Impacto Social",
            "created_at": "2026-01-15T15:00:00Z",
        },
        {
            "id": "c4",
            "name": "Privacidade & Segurança",
            "description": "Boas práticas de governança, controle de acesso e proteção de dados.",
            "category": "Segurança",
            "created_at": "2026-01-17T09:30:00Z",
        },
    ]

    events = [
        {
            "id": "ev1",
            "title": "Simpósio X4Good: Grafos em Escala",
            "date": "2026-05-18T18:00:00Z",
            "mode": "On-line",
            "description": "Apresentação de arquiteturas distribuídas para redes sociais com bilhões de entidades.",
            "created_at": "2026-03-01T10:00:00Z",
        },
        {
            "id": "ev2",
            "title": "Workshop Prático de Cypher + Neo4j",
            "date": "2026-06-04T19:30:00Z",
            "mode": "Virtual",
            "description": "Hands-on de modelagem de grafos, consultas de recomendação e detecção de comunidades.",
            "created_at": "2026-03-05T10:00:00Z",
        },
        {
            "id": "ev3",
            "title": "Hackathon Impacto Social 2026",
            "date": "2026-07-12T13:00:00Z",
            "mode": "Híbrido",
            "description": "48 horas desenvolvendo soluções de IA e dados abertos para comunidades locais.",
            "created_at": "2026-03-10T10:00:00Z",
        },
    ]

    devices = [
        {"id": "d1", "model": "MacBook Pro M3", "os": "macOS 15", "device_type": "Desktop", "created_at": "2026-01-10T09:00:00Z"},
        {"id": "d2", "model": "Pixel 9 Pro", "os": "Android 16", "device_type": "Mobile", "created_at": "2026-01-10T09:00:00Z"},
        {"id": "d3", "model": "ThinkPad X1 Carbon", "os": "Ubuntu 24.04", "device_type": "Desktop", "created_at": "2026-01-10T09:00:00Z"},
        {"id": "d4", "model": "iPad Air M2", "os": "iPadOS 19", "device_type": "Tablet", "created_at": "2026-01-10T09:00:00Z"},
    ]

    locations = [
        {"id": "l1", "city": "São Paulo", "state": "SP", "country": "Brasil", "lat": -23.5505, "lng": -46.6333, "created_at": "2026-01-10T09:00:00Z"},
        {"id": "l2", "city": "Belo Horizonte", "state": "MG", "country": "Brasil", "lat": -19.9167, "lng": -43.9345, "created_at": "2026-01-10T09:00:00Z"},
        {"id": "l3", "city": "Curitiba", "state": "PR", "country": "Brasil", "lat": -25.4284, "lng": -49.2733, "created_at": "2026-01-10T09:00:00Z"},
        {"id": "l4", "city": "Recife", "state": "PE", "country": "Brasil", "lat": -8.0476, "lng": -34.8770, "created_at": "2026-01-10T09:00:00Z"},
    ]

    media_items = [
        {
            "id": "m1",
            "media_type": "Infográfico",
            "title": "Topologia de Travessia 2-Hop em Cypher",
            "duration_sec": 0,
            "format": "SVG/Diagrama",
            "created_at": "2026-04-02T14:15:00Z",
        },
        {
            "id": "m2",
            "media_type": "Vídeo",
            "title": "Demo: Detecção de Comunidades com Label Propagation",
            "duration_sec": 245,
            "format": "MP4 1080p",
            "created_at": "2026-04-07T18:30:00Z",
        },
        {
            "id": "m3",
            "media_type": "Imagem",
            "title": "Mapa de Hortas Urbanas Conectadas em Curitiba",
            "duration_sec": 0,
            "format": "PNG",
            "created_at": "2026-04-05T16:20:00Z",
        },
        {
            "id": "m4",
            "media_type": "Slide Deck",
            "title": "Privacidade por Design em Bancos de Dados em Grafo",
            "duration_sec": 0,
            "format": "PDF",
            "created_at": "2026-04-06T11:05:00Z",
        },
    ]

    ads = [
        {
            "id": "ad1",
            "campaign": "Bolsas de Pesquisa em Grafos 2026",
            "advertiser": "Instituto Dados Abertos",
            "budget_tier": "Acadêmico",
            "cta": "Inscrever projeto",
            "created_at": "2026-04-01T00:00:00Z",
        },
        {
            "id": "ad2",
            "campaign": "Nuvem Verde para Clusters Neo4j",
            "advertiser": "EcoCloud LatAm",
            "budget_tier": "Sustentável",
            "cta": "Conhecer planos",
            "created_at": "2026-04-01T00:00:00Z",
        },
    ]

    posts = [
        {
            "id": "p1",
            "title": "Por que grafos superam tabelas relacionais em redes sociais",
            "content": "Em consultas de 3 saltos (amigos de amigos que curtiram um tópico), bancos em grafo como o Neo4j mantêm latência constante sem JOINs explosivos. No X4Good modelamos 11 tipos de nós nativos e propriedades temporais em cada aresta.",
            "visibility": "public",
            "created_at": "2026-04-02T14:15:00Z",
        },
        {
            "id": "p2",
            "title": "Recomendações em tempo real usando travessias Cypher",
            "content": "Basta combinar FOLLOWS e LIKES com cláusulas WHERE NOT EXISTS no Neo4j para sugerir publicações relevantes sem precisar treinar modelos pesados a cada segundo. A transparência da consulta em Cypher facilita auditorias éticas.",
            "visibility": "public",
            "created_at": "2026-04-04T09:40:00Z",
        },
        {
            "id": "p3",
            "title": "Mapeando corredores verdes urbanos com dados colaborativos",
            "content": "Nossa comunidade em Curitiba conectou 42 pontos de coleta e hortas comunitárias em um grafo geográfico. Cada nó Location ajuda moradores a descobrirem iniciativas a menos de 2 km.",
            "visibility": "public",
            "created_at": "2026-04-05T16:20:00Z",
        },
        {
            "id": "p4",
            "title": "Privacidade em consultas de grafo: respeitando BLOCKED e MUTED",
            "content": "Publicação exclusiva para amigos: como garantir que travessias de recomendação nunca exponham conteúdo de usuários bloqueados ou silenciados mesmo em caminhos indiretos de 2 ou 3 saltos.",
            "visibility": "friends",
            "created_at": "2026-04-06T11:05:00Z",
        },
        {
            "id": "p5",
            "title": "Detecção de comunidades com Label Propagation + Neo4j",
            "content": "Aplicamos propagação de rótulos sobre relacionamentos FOLLOWS, FRIEND_OF e MEMBER_OF consultados no Neo4j para descobrir clusters orgânicos de interesse sem pré-definir o número de grupos.",
            "visibility": "public",
            "created_at": "2026-04-07T18:30:00Z",
        },
        {
            "id": "p6",
            "title": "Esquema extensível: adicionando novos tipos de nós sem migração",
            "content": "Uma das maiores vantagens do modelo Labeled Property Graph no Neo4j é incluir entidades como DigitalAsset, Podcast ou Badge diretamente via Cypher sem redesenhar o esquema existente.",
            "visibility": "public",
            "created_at": "2026-04-08T10:15:00Z",
        },
        {
            "id": "p7",
            "title": "Rascunho privado de pesquisa sobre acessibilidade educacional",
            "content": "Anotações internas sobre métricas de inclusão em plataformas digitais abertas (visível apenas para a autora).",
            "visibility": "private",
            "created_at": "2026-04-09T08:00:00Z",
        },
        {
            "id": "p8",
            "title": "Oferta relâmpago de seguidores automáticos",
            "content": "Conteúdo promocional de um usuário bloqueado por Ana Clara para demonstrar filtragem de privacidade.",
            "visibility": "public",
            "created_at": "2026-04-09T12:00:00Z",
        },
    ]

    comments = [
        {
            "id": "cm1",
            "text": "Excelente síntese! A ausência de JOINs custosos em 3 saltos é exatamente o que vimos na disciplina.",
            "created_at": "2026-04-02T15:00:00Z",
        },
        {
            "id": "cm2",
            "text": "Testei essa consulta Cypher no Neo4j com reação 'love' e o tempo de resposta foi instantâneo.",
            "created_at": "2026-04-04T11:10:00Z",
        },
        {
            "id": "cm3",
            "text": "Podemos replicar esse grafo geográfico em Belo Horizonte no próximo semestre!",
            "created_at": "2026-04-05T18:05:00Z",
        },
        {
            "id": "cm4",
            "text": "Muito importante filtrar BLOCKED nos dois sentidos antes de ranquear recomendações.",
            "created_at": "2026-04-06T12:30:00Z",
        },
        {
            "id": "cm5",
            "text": "Label Propagation combinado com Jaccard sobre tópicos gera agrupamentos super interpretáveis.",
            "created_at": "2026-04-07T19:45:00Z",
        },
        {
            "id": "cm6",
            "text": "Adorei a demonstração de extensibilidade de esquema sem migrações destrutivas no Neo4j.",
            "created_at": "2026-04-08T13:20:00Z",
        },
    ]

    node_batches: List[Tuple[str, List[Dict[str, Any]]]] = [
        ("User", users),
        ("Topic", topics),
        ("Hashtag", hashtags),
        ("Community", communities),
        ("Event", events),
        ("Device", devices),
        ("Location", locations),
        ("Media", media_items),
        ("Advertisement", ads),
        ("Post", posts),
        ("Comment", comments),
    ]

    edge_batches: List[Tuple[str, List[Tuple[str, str, Dict[str, Any]]]]] = [
        (
            "POSTED",
            [
                ("u1", "p1", {"timestamp": "2026-04-02T14:15:00Z", "device": "MacBook Pro M3"}),
                ("u2", "p2", {"timestamp": "2026-04-04T09:40:00Z", "device": "ThinkPad X1 Carbon"}),
                ("u3", "p3", {"timestamp": "2026-04-05T16:20:00Z", "device": "Pixel 9 Pro"}),
                ("u4", "p4", {"timestamp": "2026-04-06T11:05:00Z", "device": "ThinkPad X1 Carbon"}),
                ("u5", "p5", {"timestamp": "2026-04-07T18:30:00Z", "device": "MacBook Pro M3"}),
                ("u6", "p6", {"timestamp": "2026-04-08T10:15:00Z", "device": "iPad Air M2"}),
                ("u7", "p7", {"timestamp": "2026-04-09T08:00:00Z", "device": "Pixel 9 Pro"}),
                ("u8", "p8", {"timestamp": "2026-04-09T12:00:00Z", "device": "Pixel 9 Pro"}),
                ("u2", "cm1", {"timestamp": "2026-04-02T15:00:00Z"}),
                ("u1", "cm2", {"timestamp": "2026-04-04T11:10:00Z"}),
                ("u5", "cm3", {"timestamp": "2026-04-05T18:05:00Z"}),
                ("u1", "cm4", {"timestamp": "2026-04-06T12:30:00Z"}),
                ("u2", "cm5", {"timestamp": "2026-04-07T19:45:00Z"}),
                ("u3", "cm6", {"timestamp": "2026-04-08T13:20:00Z"}),
            ],
        ),
        (
            "COMMENTS_ON",
            [
                ("cm1", "p1", {"timestamp": "2026-04-02T15:00:00Z", "author_id": "u2"}),
                ("cm2", "p2", {"timestamp": "2026-04-04T11:10:00Z", "author_id": "u1"}),
                ("cm3", "p3", {"timestamp": "2026-04-05T18:05:00Z", "author_id": "u5"}),
                ("cm4", "p4", {"timestamp": "2026-04-06T12:30:00Z", "author_id": "u1"}),
                ("cm5", "p5", {"timestamp": "2026-04-07T19:45:00Z", "author_id": "u2"}),
                ("cm6", "p6", {"timestamp": "2026-04-08T13:20:00Z", "author_id": "u3"}),
                ("u2", "p1", {"timestamp": "2026-04-02T15:00:00Z", "comment_id": "cm1"}),
                ("u1", "p2", {"timestamp": "2026-04-04T11:10:00Z", "comment_id": "cm2"}),
                ("u5", "p3", {"timestamp": "2026-04-05T18:05:00Z", "comment_id": "cm3"}),
                ("u1", "p4", {"timestamp": "2026-04-06T12:30:00Z", "comment_id": "cm4"}),
                ("u2", "p5", {"timestamp": "2026-04-07T19:45:00Z", "comment_id": "cm5"}),
                ("u3", "p6", {"timestamp": "2026-04-08T13:20:00Z", "comment_id": "cm6"}),
            ],
        ),
        (
            "FOLLOWS",
            [
                ("u1", "u2", {"timestamp": "2026-01-15T10:00:00Z", "source": "search"}),
                ("u1", "u3", {"timestamp": "2026-01-16T14:30:00Z", "source": "community"}),
                ("u1", "u4", {"timestamp": "2026-01-18T09:15:00Z", "source": "event"}),
                ("u2", "u1", {"timestamp": "2026-01-15T10:20:00Z", "source": "follow_back"}),
                ("u2", "u5", {"timestamp": "2026-01-19T12:00:00Z", "source": "community"}),
                ("u2", "u6", {"timestamp": "2026-01-21T16:45:00Z", "source": "recommendation"}),
                ("u3", "u5", {"timestamp": "2026-01-22T11:10:00Z", "source": "event"}),
                ("u3", "u1", {"timestamp": "2026-01-23T08:00:00Z", "source": "follow_back"}),
                ("u4", "u2", {"timestamp": "2026-01-24T19:00:00Z", "source": "community"}),
                ("u4", "u6", {"timestamp": "2026-01-25T15:30:00Z", "source": "topic"}),
                ("u5", "u1", {"timestamp": "2026-01-26T10:00:00Z", "source": "search"}),
                ("u5", "u2", {"timestamp": "2026-01-26T10:05:00Z", "source": "community"}),
                ("u6", "u5", {"timestamp": "2026-01-27T17:20:00Z", "source": "event"}),
            ],
        ),
        (
            "FRIEND_OF",
            [
                ("u1", "u2", {"timestamp": "2026-01-20T12:00:00Z", "closeness": "high"}),
                ("u1", "u4", {"timestamp": "2026-01-21T13:00:00Z", "closeness": "high"}),
                ("u2", "u5", {"timestamp": "2026-01-24T14:00:00Z", "closeness": "medium"}),
                ("u3", "u5", {"timestamp": "2026-01-28T16:00:00Z", "closeness": "medium"}),
                ("u4", "u6", {"timestamp": "2026-02-01T09:00:00Z", "closeness": "medium"}),
            ],
        ),
        (
            "LIKES",
            [
                ("u1", "p2", {"timestamp": "2026-04-04T10:15:00Z", "reaction": "love"}),
                ("u1", "p4", {"timestamp": "2026-04-06T12:10:00Z", "reaction": "insightful"}),
                ("u2", "p1", {"timestamp": "2026-04-02T14:40:00Z", "reaction": "love"}),
                ("u2", "p5", {"timestamp": "2026-04-07T19:00:00Z", "reaction": "celebrate"}),
                ("u2", "p6", {"timestamp": "2026-04-08T11:00:00Z", "reaction": "insightful"}),
                ("u3", "p1", {"timestamp": "2026-04-02T16:00:00Z", "reaction": "like"}),
                ("u3", "p5", {"timestamp": "2026-04-07T20:15:00Z", "reaction": "love"}),
                ("u4", "p1", {"timestamp": "2026-04-03T08:30:00Z", "reaction": "like"}),
                ("u4", "p3", {"timestamp": "2026-04-05T17:10:00Z", "reaction": "love"}),
                ("u4", "p6", {"timestamp": "2026-04-08T11:30:00Z", "reaction": "insightful"}),
                ("u5", "p1", {"timestamp": "2026-04-03T11:00:00Z", "reaction": "love"}),
                ("u5", "p2", {"timestamp": "2026-04-04T13:00:00Z", "reaction": "insightful"}),
                ("u6", "p2", {"timestamp": "2026-04-04T15:20:00Z", "reaction": "like"}),
            ],
        ),
        (
            "SHARES",
            [
                ("u2", "p1", {"timestamp": "2026-04-02T15:30:00Z", "channel": "feed", "note": "Leitura obrigatória sobre grafos!"}),
                ("u1", "p3", {"timestamp": "2026-04-05T19:00:00Z", "channel": "community", "note": "Projeto incrível em Curitiba"}),
                ("u5", "p2", {"timestamp": "2026-04-04T14:10:00Z", "channel": "feed", "note": "Exemplo didático de Cypher"}),
            ],
        ),
        (
            "MEMBER_OF",
            [
                ("u1", "c1", {"timestamp": "2026-01-11T10:30:00Z", "role": "membro"}),
                ("u1", "c2", {"timestamp": "2026-01-13T12:45:00Z", "role": "moderadora"}),
                ("u2", "c1", {"timestamp": "2026-01-12T12:00:00Z", "role": "fundador"}),
                ("u2", "c2", {"timestamp": "2026-01-13T12:10:00Z", "role": "membro"}),
                ("u2", "c4", {"timestamp": "2026-01-18T09:00:00Z", "role": "membro"}),
                ("u3", "c3", {"timestamp": "2026-01-15T15:10:00Z", "role": "coordenadora"}),
                ("u3", "c2", {"timestamp": "2026-01-19T14:00:00Z", "role": "membro"}),
                ("u4", "c1", {"timestamp": "2026-01-16T10:00:00Z", "role": "membro"}),
                ("u4", "c4", {"timestamp": "2026-01-17T10:30:00Z", "role": "membro"}),
                ("u5", "c2", {"timestamp": "2026-01-18T17:00:00Z", "role": "mentora"}),
                ("u5", "c3", {"timestamp": "2026-01-20T18:00:00Z", "role": "membro"}),
                ("u6", "c4", {"timestamp": "2026-01-20T11:00:00Z", "role": "coordenador"}),
            ],
        ),
        (
            "TAGGED_IN",
            [
                ("u2", "p1", {"timestamp": "2026-04-02T14:15:00Z", "context": "coautor"}),
                ("u1", "p2", {"timestamp": "2026-04-04T09:40:00Z", "context": "menção"}),
                ("u5", "p3", {"timestamp": "2026-04-05T16:20:00Z", "context": "parceira"}),
                ("u6", "p4", {"timestamp": "2026-04-06T11:05:00Z", "context": "revisor"}),
            ],
        ),
        (
            "BLOCKED",
            [
                ("u1", "u8", {"timestamp": "2026-02-10T09:00:00Z", "reason": "spam_automatizado"}),
            ],
        ),
        (
            "MUTED",
            [
                ("u2", "u8", {"timestamp": "2026-02-12T10:30:00Z", "reason": "excesso_promocional"}),
            ],
        ),
        (
            "VIEWED",
            [
                ("u1", "p2", {"timestamp": "2026-04-04T10:12:00Z", "dwell_sec": 48}),
                ("u1", "p3", {"timestamp": "2026-04-05T18:55:00Z", "dwell_sec": 62}),
                ("u2", "p5", {"timestamp": "2026-04-07T18:50:00Z", "dwell_sec": 95}),
            ],
        ),
        (
            "RECOMMENDED",
            [
                ("u1", "p5", {"timestamp": "2026-04-08T08:00:00Z", "score": 0.92, "reason": "curtido_por_seguidos"}),
            ],
        ),
        (
            "SIMILAR_TO",
            [
                ("u1", "u5", {"timestamp": "2026-04-08T08:05:00Z", "score": 0.78, "basis": "topicos_e_comunidades"}),
                ("u2", "u4", {"timestamp": "2026-04-08T08:06:00Z", "score": 0.71, "basis": "grafos_e_privacidade"}),
            ],
        ),
        (
            "HAS_TOPIC",
            [
                ("p1", "t1", {"timestamp": "2026-04-02T14:15:00Z", "relevance": 0.98}),
                ("p2", "t2", {"timestamp": "2026-04-04T09:40:00Z", "relevance": 0.95}),
                ("p2", "t1", {"timestamp": "2026-04-04T09:40:00Z", "relevance": 0.90}),
                ("p3", "t3", {"timestamp": "2026-04-05T16:20:00Z", "relevance": 0.97}),
                ("p4", "t4", {"timestamp": "2026-04-06T11:05:00Z", "relevance": 0.96}),
                ("p5", "t2", {"timestamp": "2026-04-07T18:30:00Z", "relevance": 0.92}),
                ("p5", "t1", {"timestamp": "2026-04-07T18:30:00Z", "relevance": 0.88}),
                ("p6", "t1", {"timestamp": "2026-04-08T10:15:00Z", "relevance": 0.94}),
                ("p7", "t5", {"timestamp": "2026-04-09T08:00:00Z", "relevance": 0.90}),
            ],
        ),
        (
            "HAS_HASHTAG",
            [
                ("p1", "h1", {"timestamp": "2026-04-02T14:15:00Z"}),
                ("p1", "h2", {"timestamp": "2026-04-02T14:15:00Z"}),
                ("p2", "h3", {"timestamp": "2026-04-04T09:40:00Z"}),
                ("p2", "h4", {"timestamp": "2026-04-04T09:40:00Z"}),
                ("p3", "h5", {"timestamp": "2026-04-05T16:20:00Z"}),
                ("p4", "h6", {"timestamp": "2026-04-06T11:05:00Z"}),
                ("p5", "h2", {"timestamp": "2026-04-07T18:30:00Z"}),
                ("p6", "h1", {"timestamp": "2026-04-08T10:15:00Z"}),
            ],
        ),
        (
            "HAS_MEDIA",
            [
                ("p1", "m1", {"timestamp": "2026-04-02T14:15:00Z"}),
                ("p5", "m2", {"timestamp": "2026-04-07T18:30:00Z"}),
                ("p3", "m3", {"timestamp": "2026-04-05T16:20:00Z"}),
                ("p4", "m4", {"timestamp": "2026-04-06T11:05:00Z"}),
            ],
        ),
        (
            "USES_DEVICE",
            [
                ("u1", "d1", {"timestamp": "2026-04-01T08:00:00Z", "primary": True}),
                ("u2", "d3", {"timestamp": "2026-04-01T09:00:00Z", "primary": True}),
                ("u3", "d2", {"timestamp": "2026-04-01T10:00:00Z", "primary": True}),
                ("u4", "d3", {"timestamp": "2026-04-01T11:00:00Z", "primary": True}),
                ("u5", "d1", {"timestamp": "2026-04-01T12:00:00Z", "primary": True}),
                ("u6", "d4", {"timestamp": "2026-04-01T13:00:00Z", "primary": True}),
            ],
        ),
        (
            "LOCATED_IN",
            [
                ("u1", "l1", {"timestamp": "2026-01-10T09:00:00Z"}),
                ("u2", "l1", {"timestamp": "2026-01-12T11:30:00Z"}),
                ("u3", "l3", {"timestamp": "2026-01-14T14:20:00Z"}),
                ("u4", "l2", {"timestamp": "2026-01-16T08:45:00Z"}),
                ("u5", "l2", {"timestamp": "2026-01-18T16:10:00Z"}),
                ("u6", "l4", {"timestamp": "2026-01-20T10:05:00Z"}),
                ("u7", "l3", {"timestamp": "2026-01-22T19:00:00Z"}),
            ],
        ),
        (
            "ATTENDS",
            [
                ("u1", "ev1", {"timestamp": "2026-04-01T14:00:00Z", "rsvp": "confirmado"}),
                ("u2", "ev1", {"timestamp": "2026-04-01T14:10:00Z", "rsvp": "palestrante"}),
                ("u2", "ev2", {"timestamp": "2026-04-02T10:00:00Z", "rsvp": "instrutor"}),
                ("u3", "ev3", {"timestamp": "2026-04-03T11:00:00Z", "rsvp": "confirmado"}),
                ("u5", "ev2", {"timestamp": "2026-04-02T12:00:00Z", "rsvp": "confirmado"}),
            ],
        ),
        (
            "PROMOTES",
            [
                ("ad1", "t1", {"timestamp": "2026-04-01T00:00:00Z", "priority": "high"}),
                ("ad2", "t3", {"timestamp": "2026-04-01T00:00:00Z", "priority": "medium"}),
            ],
        ),
    ]

    with db.driver.session(database=db.database) as session:
        tx = session.begin_transaction()
        try:
            tx.run("MATCH (n) DETACH DELETE n").consume()

            for label, rows in node_batches:
                tx.run(
                    f"""
                    UNWIND $rows AS row
                    CREATE (n:{label})
                    SET n = row,
                        n.created_at = CASE WHEN row.created_at IS NOT NULL THEN datetime(row.created_at) ELSE datetime() END
                    """,
                    rows=rows,
                ).consume()

            for rel_type, items in edge_batches:
                edge_rows = [
                    {
                        "src": s,
                        "tgt": t,
                        "props": {k: v for k, v in props.items() if k != "timestamp"},
                        "ts": props.get("timestamp"),
                    }
                    for s, t, props in items
                ]
                tx.run(
                    f"""
                    UNWIND $edges AS e
                    MATCH (a {{id: e.src}}), (b {{id: e.tgt}})
                    CREATE (a)-[r:{rel_type}]->(b)
                    SET r = e.props,
                        r.timestamp = CASE WHEN e.ts IS NOT NULL THEN datetime(e.ts) ELSE datetime() END
                    """,
                    edges=edge_rows,
                ).consume()

            tx.commit()
        except Exception:
            tx.rollback()
            raise

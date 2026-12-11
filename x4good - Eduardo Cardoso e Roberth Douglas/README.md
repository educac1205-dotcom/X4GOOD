## Como Executar Localmente (Sua Máquina)

### 1. Instalar a dependência Python
```
pip install -r requirements.txt
```

### 2. Iniciar a plataforma X4Good
Em outro terminal:
```
python app.py --open --neo4j-uri "neo4j+ssc://41af623a.databases.neo4j.io"
```
Acesse `http://localhost:3000`. O banco será populado automaticamente na primeira execução (ou force a restauração com `python app.py --reset --open`).
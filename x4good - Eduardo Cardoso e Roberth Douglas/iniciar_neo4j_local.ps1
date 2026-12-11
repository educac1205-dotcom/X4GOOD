# Script auxiliar para iniciar o Neo4j Community 5.26.0 instalado localmente (Windows)
# Uso: .\iniciar_neo4j_local.ps1

$ErrorActionPreference = "Stop"

$candidatosNeo4j = @(
    $env:NEO4J_HOME,
    "$env:USERPROFILE\neo4j\neo4j-community-5.26.0",
    "C:\neo4j\neo4j-community-5.26.0"
) | Where-Object { $_ -and (Test-Path (Join-Path $_ "bin\neo4j.bat")) }

if (-not $candidatosNeo4j) {
    Write-Error "Neo4j Community não encontrado. Defina NEO4J_HOME ou extraia em $env:USERPROFILE\neo4j\neo4j-community-5.26.0."
}

$neo4jHome = $candidatosNeo4j[0]

# Garante JAVA_HOME apontando para um JDK 17/21 válido
if (-not $env:JAVA_HOME -or -not (Test-Path (Join-Path $env:JAVA_HOME "bin\java.exe"))) {
    $javaExe = (Get-Command java -ErrorAction SilentlyContinue).Source
    if ($javaExe) {
        $env:JAVA_HOME = Split-Path (Split-Path $javaExe -Parent) -Parent
    }
}

Write-Host "Iniciando Neo4j em: $neo4jHome" -ForegroundColor Cyan
Write-Host "JAVA_HOME: $env:JAVA_HOME" -ForegroundColor DarkGray
Write-Host "Bolt: bolt://localhost:7687 | Neo4j Browser: http://localhost:7474" -ForegroundColor Green
& (Join-Path $neo4jHome "bin\neo4j.bat") console

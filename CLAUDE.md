# Pitstop

Proyecto de portfolio para la candidatura a Asana (Software Engineer, Development Infrastructure, Reikiavik). Analiza el CI de GitHub Actions: dónde se va el tiempo, fallos intermitentes, simulación de cambios ("what if") y antes/después.

## Estructura

- collector/: Python 3.12, solo biblioteca estándar (tests con unittest). Cliente de la API de GitHub Actions, base SQLite con migraciones (PRAGMA user_version), recolector incremental, métricas (p50/p90 por workflow, trabajo y paso), fallos intermitentes, informe en texto y JSON, simulador what-if (reglas en TOML, archivos cambiados con git), grabador de fixtures
- Próximas fases: panel en React + TypeScript + Tailwind en GitHub Pages, recolección nocturna en GitHub Actions

## Comandos

- collector/: `python3 -m unittest`
- `python3 -m pitstop collect --repo OWNER/NAME --db pitstop.sqlite` (sin token: 60 peticiones por hora; GITHUB_TOKEN las sube)
- `python3 -m pitstop record --repo OWNER/NAME --runs 6 --out tests/fixtures/NOMBRE.json` (graba respuestas reales recortadas para los tests)
- `python3 -m pitstop report --repo OWNER/NAME --db pitstop.sqlite [--json report.json]`
- `python3 -m pitstop whatif --repo OWNER/NAME --db pitstop.sqlite --git CLON --scenario ../scenarios/X.toml` (solo ejecuciones push)

## Reglas

- La web y los textos públicos, en inglés; mis explicaciones, en español
- Datos reales solo de CI de repos públicos míos; nunca actor, autor de commits ni emails: el cliente se queda solo con los campos que usa
- Nunca credenciales en el código ni en el repo; el token solo por GITHUB_TOKEN
- Antes de dar algo por hecho: tests en verde
- Un cambio por commit, con mensaje claro; no subir bases de datos (*.sqlite)
- No usar el nombre data/ para carpetas

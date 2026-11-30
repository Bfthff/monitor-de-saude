# Changelog

Todas as mudanças notáveis deste projeto seguem o padrão **Semantic Versioning** (`MAJOR.MINOR.PATCH`).

## [v1.1.0] - 2026-11-30
### Adicionado
- **Módulo de Clima & Qualidade do Ar (Open-Meteo)** (`app/services/weather_service.py`, tabela `daily_weather`):
  - Coleta automática de temperatura (média, máx, mín, sensação térmica), umidade relativa, ponto de orvalho (*dew point*), vento, precipitação, pressão barométrica, índice UV e qualidade do ar (`PM2.5`, `PM10`, Ozônio `O3` e `US AQI`).
  - Cálculo do **Índice de Estresse Ambiental / Térmico (`0–100`)** ponderando ponto de orvalho, temperatura aparente, AQI, UV e vento/chuva.
  - Variação barométrica em 24h (`pressure_delta_24h`) e tendência `EWMA 7d` de estresse ambiental em `app/services/analytics.py`.
  - Cruzamento ambiental **Clima × Passos & Sono** (`build_environment_health_relation`).
- **Novos Endpoints REST** em `app/api.py` (versão `1.1.0`):
  - `POST /api/v1/weather/sync`
  - `POST /api/v1/weather`
  - `GET /api/v1/weather`
  - `GET /api/v1/weather/summary`
  - `GET /api/v1/analytics/environment-health`
  - `DELETE /api/v1/weather/{weather_date}`
- **Dashboard Streamlit** (`dashboard.py`): nova aba **🌤️ Clima & Qualidade do Ar** com sincronização em 1 clique para Florianópolis (ou coordenadas customizadas), gráficos de carga térmica, pressão/UV/AQI e dispersões ambientais.
- **Configuração**: adicionado `DEFAULT_LOCATION_NAME` em `.env.example` e `app/config.py`.
- **Testes**: adicionada suíte `tests/test_weather_pipeline.py` com mocks `httpx.MockTransport` e degradação graciosa de API.

## [v1.0.0] - 2026-11-17
### Adicionado
- Pipeline inicial com **SQLite / PostgreSQL (SQLAlchemy 2.0)**, **FastAPI** e **Streamlit**.
- **Módulo de Sono & Prontidão**: modelo `sleep_logs`, cálculo de eficiência e score de sono, dívida de sono 7d, `EWMA 7d/28d` e baselines de HRV/FC de repouso.
- **Módulo de Passos Diários**: modelo `daily_steps`, endpoints `/api/v1/steps` e `/api/v1/steps/quick`, `ACWR` de passos e cruzamento **Passos × Sono**.
- **Importadores Samsung Health / CSV / JSON** e lançador unificado `run.py`.

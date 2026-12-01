# Monitor de Saúde e Desempenho (v1.1.5)

Este projeto é uma pipeline local e modular em Python para coleta, modelagem temporal (EWMA 7d/28d, ACWR de passos, dívida de sono, baselines de HRV/FC de repouso e índice de estresse térmico/ambiental) e visualização integrada dos seus **Passos Diários Reais**, **Sono / Recuperação** e **Clima & Qualidade do Ar** via **Samsung Health / Health Connect / HC Webhook (Android)** e **Open-Meteo**. A ideia é poder visualizar melhor os dados que o app nativo não fornece, como pontuação de sono ao longo do tempo, média global e carga de passos, impacto do clima/pressão e correlações entre atividade diária e recuperação.

Projetado para rodar localmente com **SQLite** e migrar sem alterações de código para **PostgreSQL (Supabase / Neon)** apenas configurando `DATABASE_URL` no `.env`.

## Estrutura do Projeto

- `app/config.py`: Carregamento de variáveis de ambiente (`.env`), metas padrão (`SLEEP_TARGET_HOURS`, `STEPS_TARGET`) e localização padrão (`DEFAULT_LOCATION_NAME`, `DEFAULT_LAT`, `DEFAULT_LON`).
- `app/database.py`: Conexão SQLAlchemy 2.0 (SQLite local ou PostgreSQL via `DATABASE_URL`).
- `app/models.py`: Tabelas `daily_steps`, `sleep_logs`, `daily_weather` e `webhook_events` (auditoria dos envios automáticos do celular).
- `app/schemas.py`: Validação Pydantic flexível para passos (`StepsIn`, `StepsOut`, `StepsBatchIn`), sono (`SleepIn`, `SleepOut`, `SleepBatchIn`, `SleepStageItem`) e clima (`WeatherIn`, `WeatherOut`, `WeatherSyncRequest`).
- `app/services/steps_service.py`: Upsert diário de passos por `step_date`, importação em lote e consultas.
- `app/services/sleep_service.py`: Upsert diário de sono por `sleep_date` e cálculo automático de métricas derivadas.
- `app/services/hc_webhook_service.py`: Adaptador idempotente para payloads do app Android **HC Webhook** (passos por intervalo, sono com estágios, FC de repouso, distância e calorias).
- `app/services/weather_service.py`: Coleta automática na **Open-Meteo** (Previsão/Histórico + Qualidade do Ar horária) e cálculo do **Índice de Estresse Ambiental (0–100)**.
- `app/services/analytics.py`: Séries temporais com **EWMA 7d vs. 28d**, **ACWR de Passos**, dívida de sono acumulada 7d, baselines autonômicas ($\mu \pm 1\sigma$), Δ pressão barométrica 24h, índice de **Prontidão Diária** e cruzamentos **Passos × Sono** e **Clima × Saúde**.
- `app/services/importers.py`: Parsers para CSVs oficiais do Samsung Health (`com.samsung.shealth.step_daily_trend.*.csv`, `pedometer_day_summary`, `com.samsung.shealth.sleep.*.csv`), CSV genérico, JSON e geradores de 30 dias de exemplo.
- `app/api.py`: API HTTP / Webhook em **FastAPI** (`/api/v1/webhooks/hc-webhook`, `/api/v1/steps`, `/api/v1/sleep`, `/api/v1/weather/*` e `/api/v1/analytics/*`).
- `app/ui_theme.py` & `design_system_monitor_fit.md`: Design System *Performance Atlética Editorial & Telemetria Industrial ("You vs. You")* com suporte a Dark/Light mode, tipografia dedicada e componentes visuais (`HeroInsightCard`, `MetricCard`, `CorrelationMatrix`).
- `dashboard.py`: Painel interativo em **Streamlit** organizado em **Visão Geral**, **Telemetria** (`Passos`, `Sono`, `Clima`) e **Dados & Conexões**, com `QuickLogDrawer`, gráficos **Plotly** e monitor do **HC Webhook**.
- `run.py`: Lançador unificado que sobe a API FastAPI e o Dashboard Streamlit juntos.
- `tests/`: Testes automatizados com `pytest` (`test_sleep_pipeline.py`, `test_weather_pipeline.py` e `test_hc_webhook.py`).
- `CHANGELOG.md`: Histórico detalhado das releases (`v1.0.0` até `v1.1.5`).
- `render.yaml`: Blueprint pronto para deploy da API FastAPI no Render (tier gratuito).
- `.streamlit/secrets.toml.example`: Modelo de variáveis para o Streamlit Community Cloud.

## Como Executar Localmente

### 1. Instalar dependências

```powershell
pip install -r requirements.txt
```

*(Opcional)* Copie `.env.example` para `.env` caso queira definir `WEBHOOK_API_KEY`, `STEPS_TARGET`, `SLEEP_TARGET_HOURS` ou apontar `DATABASE_URL` para um PostgreSQL/Supabase.

### 2. Iniciar API + Dashboard com um comando (recomendado)

```powershell
python run.py
```

Depois acesse no navegador:
- **Dashboard (Streamlit):** `http://localhost:8501`
- **Documentação da API (Swagger):** `http://localhost:8000/docs`

### 3. Ou iniciar os serviços separadamente

Webhook HTTP (FastAPI):
```powershell
python -m uvicorn app.api:app --host 0.0.0.0 --port 8000 --reload
```

Dashboard (Streamlit):
```powershell
python -m streamlit run dashboard.py
```

### 4. Rodar os Testes Automatizados

```powershell
python -m pytest -v
```

## Endpoints Principais (Celular Android / Webhook)

- `POST /api/v1/webhooks/hc-webhook` — Receptor automático do app Android **HC Webhook** (passos cumulativos/intervalos, sono com estágios, FC de repouso, distância e calorias; aceita `X-API-Key` ou `?api_key=`).
- `GET /api/v1/webhooks/logs` — Auditoria dos últimos envios recebidos pelo webhook.
- `POST /api/v1/steps` — Recebe JSON de passos (ex: `{"steps": 9450}`) e atualiza a data correspondente.
- `POST /api/v1/steps/quick?steps=8500` — Envio rápido via query string para automações Android (MacroDroid / Tasker / HTTP Shortcuts).
- `GET /api/v1/steps/summary` — Resumo com EWMA 7d/28d e ACWR de passos.
- `GET /api/v1/analytics/steps-sleep` — Cruzamento estatístico entre Passos Diários e Sono.
- `POST /api/v1/sleep` — Recebe dados de sono e calcula eficiência/score derivados.
- `GET /api/v1/sleep/readiness` — Índice diário de prontidão e dívida de sono 7d.
- `POST /api/v1/weather/sync` — Sincroniza histórico recente + hoje de clima e qualidade do ar via Open-Meteo.
- `GET /api/v1/weather/summary` — Resumo ambiental com índice de estresse térmico e variação barométrica 24h.
- `GET /api/v1/analytics/environment-health` — Cruzamento entre clima/AQI/pressão, passos do dia e sono seguinte.

## Deploy 100% Gratuito na Nuvem (Supabase + Render + Streamlit Cloud)

1. **Banco de Dados (Supabase PostgreSQL):**
   - Crie um projeto gratuito em https://supabase.com/dashboard.
   - Em **Connect → Session Pooler**, copie a URI (`postgresql://postgres.xxx:SUA_SENHA@aws-0-...pooler.supabase.com:5432/postgres`).
2. **API / Webhook (Render):**
   - Em https://dashboard.render.com, clique em **New + → Blueprint**, conecte o repositório `Bfthff/monitor-de-saude` (o arquivo `render.yaml` já configura tudo).
   - Cole a URI do Supabase em `DATABASE_URL` quando solicitado.
   - Após o deploy, copie a URL gerada (ex: `https://monitor-de-saude-api.onrender.com`) e o valor de `WEBHOOK_API_KEY` em **Environment**.
   - *(Dica anti-hibernação opcional)*: crie um monitor gratuito em https://uptimerobot.com apontando para `https://SUA_API.onrender.com/health` a cada 10 minutos para manter a API sempre acordada para o HC Webhook.
3. **Dashboard (Streamlit Community Cloud):**
   - Em https://share.streamlit.io, clique em **New app**, selecione `Bfthff/monitor-de-saude`, branch `main` e arquivo `dashboard.py`.
   - Em **Advanced settings → Secrets**, cole o conteúdo de `.streamlit/secrets.toml.example` preenchido com `DATABASE_URL`, `PUBLIC_API_URL` e `WEBHOOK_API_KEY`.
   - Abra a aba **📲 Conectar Celular Android** do dashboard publicado e copie a URL pronta com `?api_key=...` para o app **HC Webhook**.

## Roadmap Evolutivo (Próximas Versões)

- **v1.2.0 — Check-in Diário (Estresse, Índice de Hooper & Tags)**:
  - Questionário rápido de 15s (fadiga, estresse mental, DOMS, álcool, cafeína e sintomas/lesões).
- **v1.3.0 — Exercícios Recentes (sRPE, TRIMP & Strava / Samsung Health)**:
  - Tabela de treinos, carga interna (sRPE/TRIMP), ACWR de treino e integração com Strava.
- **v1.4.0 — Alimentação, Hidratação & Biometria**:
  - Consumo hídrico (`ml`), macros/qualidade alimentar, horário da última refeição e peso/composição corporal.
- **v2.0.0 — Motor Preditivo Integrado**:
  - Modelagem combinada de prontidão, impacto térmico no pace e alertas precoces de fadiga ou queda de imunidade.

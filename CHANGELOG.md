# Changelog

Todas as mudanças notáveis deste projeto seguem o padrão **Semantic Versioning** (`MAJOR.MINOR.PATCH`).

## [v1.1.10] - 2026-12-01
### Modificado & Corrigido
- **Documentação Completa da Stack & Blindagem de Segredos (`.gitignore`, `.env.example`, `README.md`, `dashboard.py`)**:
  - Adicionada seção detalhada **Stack Utilizada** no `README.md` cobrindo todas as camadas em produção (Samsung Health / Health Connect / HC Webhook, Open-Meteo, FastAPI + Render, PostgreSQL Supabase + SQLite local, Pandas/NumPy, Streamlit Community Cloud + Plotly + Design System `v1.1.9`, UptimeRobot e pytest).
  - Reforçado `.gitignore` (`.env.*`, `!.env.example`, `*.pem`, `*.key`, `*.secret`) e atualizado `.env.example` para refletir Render / Supabase / Streamlit Cloud sem qualquer senha real.
  - Corrigido o snippet de URL exibido em **Dados & Conexões → HC Webhook** no `dashboard.py` para `/api/v1/webhooks/hc-webhook` (rota oficial de `app/api.py`).

## [v1.1.9] - 2026-12-01
### Corrigido
- **Hotfix de Injeção CSS CommonMark, Símbolo `°` e Tags Curtas (`app/ui_theme.py`, `dashboard.py`)**:
  - Corrigido vazamento do bloco `<style>` como texto na tela ao separar as tags `<link>` do Google Fonts em chamada independente e compactar todo o CSS sem linhas em branco (`build_design_system_style_block`), restaurando integralmente os grids `.ds-summary-strip`, `.ds-card` e `.ds-matrix-grid` bem como o gradiente de fundo.
  - Adicionado `°` em `_NOISE_PATTERN` de `clean_status_text` para preservar a formatação de temperatura (`23.4°C`) nas badges.
  - Adicionado `_compact_status_tag` para transformar rótulos extensos em tags curtas estilo Garmin (`ALTA`, `IDEAL`, `MODERADO`, `CONFORTÁVEL`, `SOBRECARGA`).

## [v1.1.8] - 2026-12-01
### Modificado
- **Tipografia Técnica, Gradiente de Fundo e Separação em 3 Páginas (`app/ui_theme.py`, `dashboard.py`)**:
  - Tipografia atualizada para **Barlow Condensed** (títulos e KPIs), **Barlow** (UI) e **IBM Plex Mono** (labels, badges e tabelas) carregada via `<link>` do Google Fonts e aplicada aos gráficos Plotly.
  - Adicionado gradiente radial multicamadas no fundo (`bg_gradient` para modos dark e light) e cartões translúcidos (`surface_glass` + `backdrop-filter: blur(10px)`).
  - Separação real em **3 páginas independentes** via `st.segmented_control` global (**Visão Geral**, **Telemetria**, **Dados & Conexões**), cada uma com cabeçalho próprio (`render_page_header`) e controles específicos.
  - Removidos todos os blocos de texto explicativo e notas automáticas com aparência de IA; substituído o hero textual por `render_summary_strip` com 4 indicadores numéricos diretos (`PRONTIDÃO`, `CARGA (ACWR)`, `AMBIENTE`, `CORRELAÇÃO (r)`).

## [v1.1.7] - 2026-12-01
### Modificado
- **Restauração das Cores Semânticas com Pontuações Objetivas (`app/ui_theme.py`, `dashboard.py`)**:
  - Restaurado o uso de verde (`positive`), âmbar (`warning`) e vermelho (`negative`) nas barras de pontuação, badges de status dos cards (`PASSOS`, `SONO`, `CLIMA`), pill do `HeroInsightCard` e células da `CorrelationMatrix` 6×6 (`+` verde / `-` vermelho).
  - Mantida integralmente a linguagem factual da `v1.1.6` no estilo Garmin (sem "You vs. You" ou "% vs. você").

## [v1.1.6] - 2026-12-01
### Modificado
- **Pontuações e Escalas Objetivas estilo Garmin (`app/ui_theme.py`, `dashboard.py`)**:
  - Removida toda a linguagem comparativa "You vs. You" e "% vs. você", bem como julgamentos semânticos (verde/vermelho) nos cards de KPI e na matriz de correlação.
  - `render_metric_card` redesenhado para exibir pontuações e escalas objetivas (ex.: `% da meta` + marcador da média 28d em Passos, score `/100 Prontidão` e score do sono em Sono, índice ambiental `/100` e média 7d em Clima) com badges numéricos neutros (`ACWR`, duração em horas, temperatura).
  - Matriz 6×6 e `HeroInsightCard` atualizados para expressar direção estatística neutra (`+` direta em azul climático / `-` inversa em roxo sono).

## [v1.1.5] - 2026-12-01
### Modificado
- **Design System *Performance Atlética Editorial & Telemetria Industrial ("You vs. You")* (`design_system_monitor_fit.md`, `app/ui_theme.py`, `dashboard.py`, `.streamlit/config.toml`)**:
  - Aplicados tokens oficiais de superfície e tipografia (`Barlow Condensed`, `Instrument Serif`, `Plus Jakarta Sans`, `JetBrains Mono`) com números tabulares obrigatórios (`tabular-nums lining-nums`) e alternância dinâmica **Dark (`#0B0D0F`) / Light (`#F4F2ED`)** no `ControlBar`.
  - Nova tela **Visão Geral** em Bento Grid: `HeroInsightCard` com aura radial sutil e estado de calibração (`n < 7`), 3 `MetricCard`s com raia comparativa *You vs. You* e sparklines com quebra em dias faltantes (`NaN`), gráfico `CorrelationChart` (`Temporal` / `Dispersão` com máximo de 2 séries simultâneas) e `CorrelationMatrix` 6×6 com diagonal `.pattern-hatch` e guarda `n < 7`.
  - Adicionado `QuickLogDrawer` (`@st.dialog`) acionado pelo botão `+ Registrar` e reindexação diária sem preenchimento de zeros nas séries temporais da aba **Telemetria**.

## [v1.1.4] - 2026-11-30
### Modificado
- **Redesign Dark Mode Minimalista (`app/ui_theme.py`, `.streamlit/config.toml`, `dashboard.py`)**:
  - Novo tema Dark Mode esportivo com tipografia **Inter**, números tabulares, cards customizados com status pills discretas e paleta unificada nos gráficos Plotly (`displayModeBar: false`, eixos limpos e hover escuro).
  - Reorganização do painel em 4 abas limpas (**Visão Geral**, **Atividade & Sono**, **Clima & Ambiente** e **Dados & Conexões**) com filtro global de período (`7`, `14`, `30`, `90` dias) na sidebar mantendo o cálculo de EWMA e baselines no histórico completo.

## [v1.1.3] - 2026-11-30
### Adicionado
- **Stack 100% Gratuita na Nuvem (Supabase + Render + Streamlit Community Cloud)**:
  - Adicionado `render.yaml` (Blueprint para deploy automático da API FastAPI no plano gratuito do Render).
  - Adicionado `.streamlit/secrets.toml.example` e suporte nativo a `st.secrets` em `app/config.py`.
  - Adicionado `sslmode="require"` automático para URLs do **Supabase** em `app/database.py` (`_build_engine_kwargs`).
  - Atualizado `.gitignore` para proteger `.streamlit/secrets.toml` e adicionado guia completo no `README.md`.

## [v1.1.2] - 2026-11-30
### Adicionado e Corrigido
- **Pronto para Nuvem 24/7 (Railway + PostgreSQL)**:
  - Adicionado `psycopg2-binary` em `requirements.txt` e `pool_pre_ping=True` para conexões PostgreSQL gerenciadas em `app/database.py`.
  - Novas variáveis de ambiente: `PUBLIC_API_URL` (exibida no Dashboard na nuvem) e `AUTO_WEATHER_SYNC_HOURS` (sincronização automática periódica do clima em background no `lifespan` da API).
  - `verify_api_key` agora aceita tanto o header `X-API-Key` quanto `?api_key=` na URL para facilitar a proteção do endpoint no **HC Webhook**.
- **Correção de Passos Cumulativos (`00:00:00 → agora`)**:
  - Leituras do HC Webhook ancoradas à meia-noite (`DAILY_CUMULATIVE`) passam a substituir a leitura anterior do mesmo dia em vez de somar em dobro a cada sincronização horária.

## [v1.1.1] - 2026-11-30
### Adicionado
- **Integração Automática com HC Webhook (Android / Health Connect)** (`app/services/hc_webhook_service.py`, tabela `webhook_events`):
  - Novo endpoint `POST /api/v1/webhooks/hc-webhook` capaz de receber payloads do app **HC Webhook** (suporte a chaves no topo e dentro de `data`, `snake_case` e `camelCase`, códigos inteiros e nomes de estágios do sono).
  - Deduplicação idempotente de intervalos de passos (sem contagem dupla em janelas repetidas ou resumos diários).
  - Extração de sono + estágios, distância, calorias e FC de repouso (explícita ou percentil 10 das amostras noturnas de `heart_rate`).
  - Auditoria em tempo real via `GET /api/v1/webhooks/logs` e painel de visualização na aba **📲 Conectar Celular Android** do `dashboard.py`.
- **Testes**: adicionada suíte `tests/test_hc_webhook.py`.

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

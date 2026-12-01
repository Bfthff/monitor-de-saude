# Design System Specification — Health Telemetry & Correlation Platform

> **Documento de referência para implementação (UI/UX & Frontend).**
> Siga rigorosamente os tokens, regras de contraste, restrições tipográficas e anatomias de componentes definidos abaixo. Não invente cores fora da paleta semântica/categórica nem adicione sombras pesadas ou gradientes sobre áreas de gráficos.

---

## 1. Direção Visual e Princípios

* **Conceito:** Performance Atlética Editorial & Telemetria Industrial (*"You vs. You"*).
* **Estética:** Superfícies foscas (*matte*), alto rigor informacional, espaço negativo intencional e contraste entre frieza analítica (dados/mono) e síntese humana (serifa itálica).
* **Tema:** **Dark Mode** como padrão (`data-theme="dark"`), com alternância completa para **Light Mode Mineral** (`data-theme="light"`).
* **Unidades:** Sistema métrico obrigatório (`kg`, `km`, `°C`, `%`, `h/min`).

### Guardrails Obrigatórios (Anti-Patterns)
1. **Nunca** usar `#000000` puro como fundo principal (evita *black smearing* em OLED e fadiga visual).
2. **Nunca** aplicar o gradiente de marca (`--gradient-focus-aura`) atrás de gráficos ou tabelas de dados.
3. **Nunca** plotar mais de 2 variáveis simultâneas em um mesmo gráfico de linha temporal.
4. **Nunca** interpolar dados ausentes (> 1 dia sem medição) como valor `0`; quebre a linha e sinalize com hachura.
5. **Sempre** aplicar `font-variant-numeric: tabular-nums lining-nums` em valores numéricos, KPIs, tabelas e eixos.
6. **Acessibilidade:** Contraste mínimo WCAG AA (`>= 4.5:1` texto normal, `>= 3:1` elementos gráficos/texto grande) e correlações sempre reforçadas por ícone/sinal (`↗ +`, `↘ -`), nunca apenas por cor.

---

## 2. Sistema de Cores

### 2.1 Tokens Semânticos (Superfícies, Texto e Marca)

| Token | Dark Mode (Padrão) | Light Mode (Mineral) | Uso |
| :--- | :--- | :--- | :--- |
| `--bg-canvas` | `#0B0D0F` | `#F4F2ED` | Fundo base da aplicação (asfalto escuro / alabastro) |
| `--bg-surface` | `#13161A` | `#FDFCFA` | Cards do Bento Grid e painéis de gráficos |
| `--bg-elevated` | `#1B2027` | `#EAE6DE` | Tooltips, dropdowns, estados hover e controles ativos |
| `--border-subtle` | `#232931` | `#DFDAD0` | Bordas de `1px` em cards e linhas de grade |
| `--border-strong` | `#394652` | `#9BA8AB` | Inputs em foco, divisórias estruturais e crosshair |
| `--text-primary` | `#F4F1EA` | `#111315` | Títulos, KPIs e leitura principal |
| `--text-secondary` | `#969FA6` | `#525860` | Subtítulos, descrições e labels de gráficos |
| `--text-muted` | `#6E7B85` | `#64748B` | Timestamps, metadados e eixos secundários |
| `--brand-accent` | `#E84D1C` | `#C93B12` | CTA primário, foco de teclado e destaque ativo |
| `--brand-accent-soft` | `rgba(232, 77, 28, 0.14)` | `rgba(201, 59, 18, 0.10)` | Fundo sutil de badges/estados ativos |

### 2.2 Paleta Categórica (Data Viz — 6 Variáveis Fixas)

Cada variável mantém identidade cromática imutável em cards, gráficos, legendas e matriz.

| Variável | Token | Dark Mode | Light Mode | Papel Visual |
| :--- | :--- | :--- | :--- | :--- |
| **Passos / Atividade** | `--data-steps` | `#E85022` | `#C93B12` | Energia / ação |
| **Sono** | `--data-sleep` | `#A78BFA` | `#6D28D9` | Noturno / recuperação |
| **Álcool** | `--data-alcohol` | `#F43F5E` | `#9F1239` | Carmesim de alerta (contraste AA garantido) |
| **Clima** | `--data-climate` | `#2E90D1` | `#0E5A8A` | Azul piscina olímpica (sóbrio) |
| **Alimentação** | `--data-nutrition` | `#34D399` | `#059669` | Esmeralda dessaturado |
| **Peso / Biometria** | `--data-weight` | `#D6D2C9` | `#334155` | Neutro estrutural (baseline) |

### 2.3 Semântica de Correlação e Status

| Estado | Token | Dark Mode | Light Mode | Regra Visual |
| :--- | :--- | :--- | :--- | :--- |
| **Positiva / Melhora** | `--status-positive` | `#22C55E` | `#15803D` | Sempre acompanhado de `↗` e sinal `+` |
| **Negativa / Adversa** | `--status-negative` | `#F43F5E` | `#BE123C` | Sempre acompanhado de `↘` e sinal `-` |
| **Neutra (`|r| <= 0.20`)** | `--status-neutral` | `#6E7B85` | `#64748B` | Sem ênfase cromática; linha tracejada |
| **Alerta / Atenção** | `--status-warning` | `#F59E0B` | `#B45309` | Déficit acumulado ou calibração pendente |

### 2.4 Assinatura de Marca (`Focus Aura`)
* **Uso restrito:** Glow discreto no `HeroInsightCard`, telas de autenticação, cabeçalho de relatórios e cards compartilháveis.
* **Composição:** Gradiente radial combinando `#E84D1C` (laranja) -> `#6E233A` (ameixa/bordô) -> `#161D2B` (ardósia) -> `#0B0D0F` (carbono), finalizado com camada de grão SVG (`4%` a `6%` de opacidade).

---

## 3. Tipografia e Escala

### 3.1 Arquitetura de 4 Papéis Rígidos

| Papel | Token | Fontes (Preferencial -> Fallback Web) | Regra Estrita |
| :--- | :--- | :--- | :--- |
| **Display** | `--font-display` | `'Druk Condensed', 'Dethrone', 'Barlow Condensed', sans-serif` | Caixa alta (`uppercase`), `>= 32px`. Apenas títulos de seção, banners e grandes scores. |
| **Editorial** | `--font-editorial` | `'Instrument Serif', 'Newsreader', Georgia, serif` | **Apenas `font-style: italic`**, `20px–28px`. Exclusiva para frases de insight e manifesto. Nunca em botões ou tabelas. |
| **UI & Corpo** | `--font-sans` | `'Givonic', 'Plus Jakarta Sans', 'Inter', system-ui, sans-serif` | Navegação, botões, formulários, descrições e títulos de cards. |
| **Telemetria** | `--font-mono` | `'JetBrains Mono', 'IBM Plex Mono', monospace` | Obrigatória para eixos, tabelas, timestamps, unidades, coeficientes (`r = -0.68`) e micro-tags. |

### 3.2 Escala Tipográfica (Base `16px`)

| Token / Classe | Família | Tamanho / Line-Height | Peso | Letter-Spacing | Uso |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `display-xl` | Display | `48px / 0.95` | `800` | `+0.01em` | Hero, score geral, resumo semanal |
| `kpi-lg` | Display ou Mono | `32px–36px / 1.00` | `700` | `-0.02em` | Métrica principal dentro de um `MetricCard` |
| `editorial-quote` | Editorial (Italic) | `22px–26px / 1.25` | `400` | `-0.01em` | Frase principal de correlação no `HeroInsightCard` |
| `heading-1` | Sans | `24px / 1.25` | `700` | `-0.02em` | Título de página |
| `heading-2` | Sans | `18px / 1.30` | `600` | `-0.01em` | Título de card, gráfico ou drawer |
| `body-md` | Sans | `15px / 1.50` | `400` | `0` | Explicações de correlação e texto corrido |
| `body-sm` | Sans | `13px / 1.45` | `400` | `0` | Legendas, filtros, tooltips e deltas |
| `data-md` | Mono | `14px / 1.20` | `500` | `-0.01em` | Valores exatos, tabelas, badges `r`, datas |
| `label-tech` | Mono | `11px / 1.20` | `600` | `+0.08em` | Micro-tags uppercase (`SONO // 7D`, `CLIMA · 22°C`) |

---

## 4. Layout, Espaçamento, Raios e Superfícies

* **Escala Base (4px):** `4px` (micro-gap), `8px` (label/valor), `12px` (padding de inputs/badges), `16px` (gap mobile), `20px` (padding de cards padrão e gutter desktop), `24px` (padding de cards principais/gráficos), `32px–48px` (separação entre blocos).
* **Bento Grid Responsivo:**
  * **Desktop (`>= 1280px`):** `max-width: 1440px`, 12 colunas, `gap: 20px`, padding lateral `32px`. Sidebar recolhível (`64px` colapsada / `220px` expandida).
  * **Tablet (`768px–1279px`):** 8 colunas, `gap: 16px`, padding lateral `20px`.
  * **Mobile (`< 768px`):** 4 colunas, `gap: 12px`, padding lateral `16px`, navegação inferior fixa (*bottom bar*).
* **Raios de Borda (Contidos / Técnicos):**
  * `--radius-sm: 4px` (badges, tags, células da matriz, barras de gráfico, inputs).
  * `--radius-md: 8px` (botões, tooltips, dropdowns, segmented controls).
  * `--radius-lg: 12px` (cards do Bento Grid e modais).
  * `--radius-full: 9999px` (apenas pontos indicadores e switch de tema).
* **Elevação:**
  * **Dark Mode:** Zero `box-shadow` em cards estáticos. Hierarquia via contraste de camadas (`canvas` -> `surface` -> `elevated`) + `1px solid var(--border-subtle)`.
  * **Light Mode:** `1px solid var(--border-subtle)` + sombra sutil (`0 1px 3px rgba(17, 19, 21, 0.06)`).
* **Iconografia:** Biblioteca **Lucide** ou **Phosphor (Regular)**, `stroke-width: 1.5px` ou `1.75px`, sem preenchimento fora de estados ativos.

---

## 5. Padrões Visuais e Regras de Data Viz

* **Micro-assinatura Editorial:** Usar separadores técnicos (`//` ou `·`) em labels (`PASSOS // 30D`, `ÁLCOOL × SONO`) e setas geométricas secas (`→`, `↗`, `↘`, `⇄`).
* **Padrão de Hachura (`45deg`):** Motivo gráfico exclusivo para:
  1. Faixas verticais de eventos discretos (ex.: dias com consumo de álcool atrás da curva de sono).
  2. Diagonal da matriz de correlação (`A × A`).
  3. Regiões de dados ausentes ou metas projetadas.
* **Barras de Progresso em "Raia":** Trilhas finas (`4px–6px` de altura) com um marcador vertical nítido (`2px × 10px` em `--text-primary`) sinalizando a média histórica pessoal (*baseline*).
* **Fotografia (Empty States / Login / Perfil):** Sempre em P&B de alto contraste ou *chiaroscuro*, leve granulação (`3%–5%`) e overlay escuro (`rgba(11, 13, 15, 0.65)`).

---

## 6. Design Tokens Prontos para Código

### 6.1 `tokens.css` (CSS Variables + Utilitários de Marca)

```css
:root,
[data-theme="dark"] {
  /* Superfícies e Bordas */
  --bg-canvas: #0b0d0f;
  --bg-surface: #13161a;
  --bg-elevated: #1b2027;
  --border-subtle: #232931;
  --border-strong: #394652;

  /* Texto */
  --text-primary: #f4f1ea;
  --text-secondary: #969fa6;
  --text-muted: #6e7b85;

  /* Marca */
  --brand-accent: #e84d1c;
  --brand-accent-hover: #f25f30;
  --brand-accent-soft: rgba(232, 77, 28, 0.14);

  /* Data Viz — 6 Variáveis */
  --data-steps: #e85022;
  --data-sleep: #a78bfa;
  --data-alcohol: #f43f5e;
  --data-climate: #2e90d1;
  --data-nutrition: #34d399;
  --data-weight: #d6d2c9;

  /* Status & Correlação */
  --status-positive: #22c55e;
  --status-negative: #f43f5e;
  --status-neutral: #6e7b85;
  --status-warning: #f59e0b;

  /* Elevação */
  --shadow-card: none;
  --shadow-popover: 0 8px 24px rgba(0, 0, 0, 0.45);

  /* Atmosfera de Marca */
  --aura-opacity: 0.18;
  --hatch-color: rgba(244, 241, 234, 0.08);
  --gradient-focus-aura: radial-gradient(
    circle at 88% 12%,
    rgba(232, 77, 28, 0.85) 0%,
    rgba(110, 35, 58, 0.55) 38%,
    rgba(22, 29, 43, 0.35) 72%,
    transparent 100%
  );
}

[data-theme="light"] {
  --bg-canvas: #f4f2ed;
  --bg-surface: #fdfcfa;
  --bg-elevated: #eae6de;
  --border-subtle: #dfdad0;
  --border-strong: #9ba8ab;

  --text-primary: #111315;
  --text-secondary: #525860;
  --text-muted: #64748b;

  --brand-accent: #c93b12;
  --brand-accent-hover: #b2320e;
  --brand-accent-soft: rgba(201, 59, 18, 0.10);

  --data-steps: #c93b12;
  --data-sleep: #6d28d9;
  --data-alcohol: #9f1239;
  --data-climate: #0e5a8a;
  --data-nutrition: #059669;
  --data-weight: #334155;

  --status-positive: #15803d;
  --status-negative: #be123c;
  --status-neutral: #64748b;
  --status-warning: #b45309;

  --shadow-card: 0 1px 3px rgba(17, 19, 21, 0.06);
  --shadow-popover: 0 8px 24px rgba(17, 19, 21, 0.12);

  --aura-opacity: 0.10;
  --hatch-color: rgba(17, 19, 21, 0.07);
}

:root {
  /* Tipografia */
  --font-display: 'Druk Condensed', 'Barlow Condensed', sans-serif;
  --font-editorial: 'Instrument Serif', 'Newsreader', Georgia, serif;
  --font-sans: 'Givonic', 'Plus Jakarta Sans', 'Inter', system-ui, sans-serif;
  --font-mono: 'JetBrains Mono', 'IBM Plex Mono', monospace;

  /* Raios */
  --radius-sm: 4px;
  --radius-md: 8px;
  --radius-lg: 12px;
  --radius-full: 9999px;

  /* Transições */
  --transition-fast: 150ms cubic-bezier(0.2, 0, 0, 1);
}

/* Utilitários Essenciais */
.tabular-nums {
  font-variant-numeric: tabular-nums lining-nums;
}

.focus-ring:focus-visible {
  outline: 2px solid var(--brand-accent);
  outline-offset: 2px;
}

.pattern-hatch {
  background-image: repeating-linear-gradient(
    -45deg,
    var(--hatch-color),
    var(--hatch-color) 2px,
    transparent 2px,
    transparent 8px
  );
}

.surface-grain {
  position: relative;
}

.surface-grain::after {
  content: "";
  position: absolute;
  inset: 0;
  pointer-events: none;
  opacity: 0.045;
  mix-blend-mode: overlay;
  border-radius: inherit;
  background-image: url("data:image/svg+xml,%3Csvg viewBox='0 0 200 200' xmlns='http://www.w3.org/2000/svg'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='0.85' numOctaves='3' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E");
}
```

### 6.2 Mapeamento Tailwind CSS (v4 `@theme` / Referência v3)

```css
/* Para Tailwind v4 (globals.css) */
@theme {
  --color-canvas: var(--bg-canvas);
  --color-surface: var(--bg-surface);
  --color-elevated: var(--bg-elevated);
  --color-border-subtle: var(--border-subtle);
  --color-border-strong: var(--border-strong);
  --color-ink-primary: var(--text-primary);
  --color-ink-secondary: var(--text-secondary);
  --color-ink-muted: var(--text-muted);
  --color-accent: var(--brand-accent);
  --color-accent-soft: var(--brand-accent-soft);

  --color-steps: var(--data-steps);
  --color-sleep: var(--data-sleep);
  --color-alcohol: var(--data-alcohol);
  --color-climate: var(--data-climate);
  --color-nutrition: var(--data-nutrition);
  --color-weight: var(--data-weight);

  --color-positive: var(--status-positive);
  --color-negative: var(--status-negative);
  --color-neutral: var(--status-neutral);
  --color-warning: var(--status-warning);

  --font-display: var(--font-display);
  --font-editorial: var(--font-editorial);
  --font-sans: var(--font-sans);
  --font-mono: var(--font-mono);

  --radius-sm: var(--radius-sm);
  --radius-md: var(--radius-md);
  --radius-lg: var(--radius-lg);
}
```

---

## 7. Anatomia dos Componentes Principais

### 7.1 `HeroInsightCard` (Card de Síntese Principal)
* **Grid:** 12 colunas (ou 8 colunas no topo do Bento Grid).
* **Container:** `min-height: 156px`, `padding: 24px`, `bg-surface`, `border: 1px solid var(--border-subtle)`, `radius-lg`, classe `.surface-grain`.
* **Glow de Marca:** Pseudo-elemento com `background: var(--gradient-focus-aura)` e `opacity: var(--aura-opacity)` restrito ao canto superior direito.
* **Estrutura:**
  1. **Header (`flex justify-between`):** Esquerda `label-tech` (`INSIGHT // 30D`). Direita badge de correlação (`r = -0.68`, `data-md`, fundo a `12%` da cor semântica, `radius-sm`, `padding: 4px 8px`).
  2. **Corpo:** Frase única em `editorial-quote` (`--font-editorial`, itálico, `max-width: 62ch`). Ex.: *"Noites após consumo de álcool reduziram seu sono profundo em 19%."*
  3. **Footer:** Ação textual `body-sm` (`Explorar correlação →`) que injeta o par de variáveis no `CorrelationChart`.
* **Estado de Calibração (`n < 7 dias`):** Substitui o badge `r` por `CALIBRANDO` (`--status-warning`) + barra tipo raia mostrando progresso de dias coletados.

### 7.2 `MetricCard` (Bento `1×1` — 6 Variáveis)
* **Grid:** 6 cards em linha (2 colunas cada no desktop 12-col) ou grid `3×2` (4 colunas cada).
* **Container:** `padding: 20px`, `bg-surface`, `border: 1px solid var(--border-subtle)`, `radius-lg`, `flex-col`, `gap: 12px`.
* **Estrutura:**
  1. **Header:** Ponto `6px` na cor da variável + nome em `label-tech` à esquerda; timestamp (`HOJE`, `07:15`) em `label-tech` (`--text-muted`) à direita.
  2. **Valor:** Número em `kpi-lg` (`tabular-nums`, `--text-primary`) alinhado pela linha de base com a unidade em `data-md` (`--text-secondary`).
  3. **Bloco "You vs. You":**
     * Delta em `body-sm` (`↗ +11% vs. média 30d`).
     * Barra tipo **raia** (`height: 4px`, fundo `--bg-elevated`, barra na cor da variável) com marcador vertical fixo (`2px × 10px`, `--text-primary`) indicando a média pessoal.
  4. **Sparkline (Base):** Linha 7 dias (`height: 28px`, `stroke-width: 1.5px`, sem eixos). Gaps de registro renderizados com traço tracejado em `--border-strong`.
* **Estados:**
  * *Hover:* `border-color: var(--border-strong)`, `background: var(--bg-elevated)`.
  * *Selecionado (Comparação A/B):* Borda `1.5px` na cor da variável + badge quadrado `18×18px` (`radius-sm`) no canto superior direito exibindo `A` ou `B`.

### 7.3 `CorrelationChart` (Gráfico de Correlação Dupla)
* **Grid:** 8 colunas no desktop; `min-height: 380px`; `padding: 24px`; `bg-surface`; `border: 1px solid var(--border-subtle)`; `radius-lg`.
* **Header:**
  * *Esquerda:* Dois seletores compactos (`height: 32px`, `bg-elevated`, `radius-md`) com dot da métrica + botão central de inversão (`⇄`).
  * *Direita:* Estatística em `data-md` (`r = -0.64 · n = 28d`) + alternador segmentado (`Temporal` | `Dispersão`).
* **Regras de Renderização (Modo Temporal):**
  * **Grade:** 4 linhas horizontais tracejadas (`3 3`, `--border-subtle` a `40%`). Sem moldura fechada.
  * **Eixos:** X em `label-tech` (`--text-muted`); Y esquerdo (Var A) e Y direito (Var B) em `data-md` (`tabular-nums`).
  * **Variável A (Principal/Desfecho):** Linha sólida `2px` + linha horizontal tracejada da mediana pessoal (`1px`, opacidade `35%`).
  * **Variável B (Contínua — Passos/Clima/Peso):** Linha tracejada (`4 4`, `1.5px`) ou área translúcida (`12%` opacidade).
  * **Variável B (Discreta — Álcool/Refeição tardia):** Faixas verticais com `.pattern-hatch` (`15%` opacidade) ao fundo + marcador sólido `4px` na base do eixo X.
* **Regras de Renderização (Modo Dispersão):** Pontos `r = 4px` (`75%` opacidade) + linha de regressão linear (`1.5px`, `--text-primary`) + faixa de confiança (`8%` opacidade).
* **Crosshair & Tooltip:** Linha vertical `1px solid var(--border-strong)`. Tooltip em `--bg-elevated`, `border: 1px solid var(--border-strong)`, `radius-md`, `padding: 12px`, `shadow-popover`, exibindo data (`label-tech`) e tabela de 2 colunas com valor e desvio da média (`data-md`).

### 7.4 `CorrelationMatrix` (Matriz Heatmap `6×6`)
* **Grid:** 4 colunas ao lado do `CorrelationChart`; `padding: 20px`; `bg-surface`; `radius-lg`.
* **Header:** `heading-2` (`Matriz`) + escala divergente compacta (`-1` -> `0` -> `+1`) em `label-tech`.
* **Grid Interno:** `6×6` (`gap: 4px`), siglas em `label-tech` (`PAS`, `SON`, `ALC`, `CLI`, `ALI`, `PES`), células `aspect-ratio: 1` com `radius-sm`.
* **Regras de Célula:**
  * **Diagonal (`A × A`):** Classe `.pattern-hatch`, sem texto, não clicável.
  * **Fraca (`|r| <= 0.20`):** Fundo `--bg-elevated`, texto `--text-muted` (`+.12`).
  * **Positiva (`r > 0.20`):** `--status-positive` com opacidade proporcional de `15%` a `65%`, texto `--text-primary`.
  * **Negativa (`r < -0.20`):** `--status-negative` com opacidade proporcional de `15%` a `65%`, texto `--text-primary`.
  * **Insuficiente (`n < 7`):** Fundo `--bg-canvas`, borda tracejada `--border-subtle`, texto `—`.
* **Interação:** Hover destaca cabeçalhos de linha/coluna + borda `1px solid var(--text-primary)`. Clique carrega o par no `CorrelationChart`.

### 7.5 `ControlBar` (Barra Sticky)
* **Container:** `position: sticky; top: 0; height: 56px; z-index: 20`; fundo `--bg-canvas` a `90%` com `backdrop-filter: blur(8px)`; `border-bottom: 1px solid var(--border-subtle)`.
* **Esquerda:** Segmented control temporal (`7D`, `14D`, `30D`, `90D`, `1A`), `bg-surface`, `padding: 3px`, `radius-md`; ativo em `bg-elevated`, `data-md`, `radius-sm`.
* **Direita:**
  * Toggle opcional `Somente dias completos` (chip `height: 32px`).
  * Botão Dark/Light (`36×36px`, `radius-md`, `bg-surface`, borda `--border-subtle`).
  * CTA Primário `+ Registrar` (`height: 36px`, `padding: 0 14px`, `radius-md`, fundo `--brand-accent`, texto `#FFFFFF`, `font-weight: 600`).

### 7.6 `QuickLogDrawer` (Registro Manual Rápido)
* **Container:**
  * *Desktop:* Gaveta lateral direita (`width: 400px`, `height: 100vh`, `bg-surface`, `border-left: 1px solid var(--border-subtle)`), backdrop escuro `rgba(0,0,0,0.55)`.
  * *Mobile:* Bottom sheet (`max-height: 85vh`, `radius-lg` apenas nos cantos superiores).
* **Header:** `Registro Diário` (`heading-2`) + seletor de data (`< Ontem | Hoje >`, `data-md`) + botão fechar (`×`).
* **Seções (`gap: 20px`, separadas por `1px solid var(--border-subtle)`):**
  1. **Álcool:** Botões rápidos (`0`, `1`, `2`, `3`, `4+`, `height: 36px`, `radius-sm`, ativo em `--data-alcohol`) + chips opcionais (`Cerveja`, `Vinho`, `Destilado`, `Após 21h`).
  2. **Alimentação:** Escala `1` a `5` + chips (`Alta proteína`, `Refeição tardia`, `Excesso calórico`).
  3. **Peso:** Input numérico central (`kpi-lg`, `tabular-nums`, sufixo `kg`) com steppers `-0,1` e `+0,1` (`36×36px`).
* **Footer:** Status de sincronização automática em `label-tech` (`AUTO-SYNC // PASSOS · SONO · CLIMA`) + botões `Cancelar` (ghost) e `Salvar` (`--brand-accent`).

---

## 8. Estados Globais

* **Skeleton Loading:** Shimmer discreto entre `--bg-surface` e `--bg-elevated` mantendo exatamente as dimensões dos cards (zero *Cumulative Layout Shift*).
* **Empty States:** Fundo `--bg-surface` com borda tracejada `--border-subtle`, ícone `24px` (`--text-muted`), título `heading-2`, instrução objetiva em `body-sm` e CTA direto para registrar ou sincronizar dados.
* **Tema Persistente:** Alternar `document.documentElement.setAttribute('data-theme', 'dark' | 'light')` com persistência em `localStorage` e padrão `'dark'`.
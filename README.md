<div align="center">

# PulseMonitor

**Sistema de monitoramento de APIs e serviços.**

O PulseMonitor é uma aplicação desenvolvida para acompanhar a disponibilidade e o desempenho de APIs e serviços, permitindo identificar falhas, acompanhar métricas e visualizar o histórico de monitoramento em uma interface centralizada.

## Funcionalidades

- Monitoramento automático de APIs e serviços.
- Dashboard com indicadores de disponibilidade e desempenho.
- Histórico de verificações.
- Identificação e gerenciamento de incidentes.
- Notificações sobre eventos e falhas.
- Métricas de tempo de resposta.
- Gerenciamento de serviços monitorados.
- Autenticação com JWT.
- Controle de acesso entre usuários.

## Tecnologias utilizadas

- Python
- FastAPI
- PostgreSQL
- Redis
- SQLAlchemy
- Alembic
- React
- TypeScript
- Tailwind CSS

## Interface

O sistema possui uma interface em tema escuro, com gráficos e indicadores para facilitar o acompanhamento dos serviços monitorados.

## Objetivo do projeto

O PulseMonitor foi desenvolvido como projeto de estudo e portfólio, com o objetivo de aplicar conhecimentos de desenvolvimento backend, construção de APIs REST, integração com banco de dados, autenticação, monitoramento e desenvolvimento de interfaces.

## Como executar

As instruções de instalação e execução serão documentadas conforme a configuração final do projeto.

## Autora

Desenvolvido por Emily Lamin.

[GitHub](https://github.com/lamiincyber)

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.168-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-4169E1?logo=postgresql&logoColor=white)
![Celery](https://img.shields.io/badge/Celery-5.7-37814A?logo=celery&logoColor=white)
![Redis](https://img.shields.io/badge/Redis-7-DC382D?logo=redis&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-7-3178C6?logo=typescript&logoColor=white)
![Testes](https://img.shields.io/badge/testes-157%20passando-22C55E)
![Cobertura](https://img.shields.io/badge/cobertura-96%25-22C55E)

![Dashboard](docs/screenshots/dashboard.jpg)

</div>

---

## Sumário

- [Funcionalidades](#funcionalidades)
- [Tecnologias utilizadas](#tecnologias-utilizadas)
- [Interface](#interface)
- [Objetivo do projeto](#objetivo-do-projeto)
- [Funcionalidades em detalhe](#funcionalidades-em-detalhe)
- [Stack técnica](#stack-técnica)
- [Arquitetura](#arquitetura)
- [Estrutura do projeto](#estrutura-do-projeto)
- [Modelo de dados](#modelo-de-dados)
- [API REST](#api-rest)
- [Como executar](#como-executar)
- [Dados demonstrativos](#dados-demonstrativos)
- [Executando os testes](#executando-os-testes)
- [Variáveis de ambiente](#variáveis-de-ambiente)
- [Segurança](#segurança)
- [Capturas de tela](#capturas-de-tela)
- [Próximos passos](#próximos-passos)
- [Autora](#autora)

## Funcionalidades

- Monitoramento automático de APIs e serviços.
- Dashboard com indicadores de disponibilidade e desempenho.
- Histórico de verificações.
- Identificação e gerenciamento de incidentes.
- Notificações sobre eventos e falhas.
- Métricas de tempo de resposta.
- Gerenciamento de serviços monitorados.
- Autenticação com JWT.
- Controle de acesso entre usuários.

## Tecnologias utilizadas

- Python
- FastAPI
- PostgreSQL
- Redis
- SQLAlchemy
- Alembic
- React
- TypeScript
- Tailwind CSS

## Interface

O sistema possui uma interface em tema escuro, com gráficos e indicadores para facilitar o acompanhamento dos serviços monitorados.

## Objetivo do projeto

O PulseMonitor foi desenvolvido como projeto de estudo e portfólio, com o objetivo de aplicar conhecimentos de desenvolvimento backend, construção de APIs REST, integração com banco de dados, autenticação, monitoramento e desenvolvimento de interfaces.

O foco principal é a **engenharia de backend**: uma API REST com autenticação e isolamento de dados por
usuário, um esquema relacional com migrações, processamento em segundo plano com agendador e workers,
um cliente HTTP de saída protegido contra SSRF e uma suíte de testes automatizados que roda contra um
banco PostgreSQL real. O frontend em React consome apenas a API real — não há dados simulados no
frontend (os [dados demonstrativos](#dados-demonstrativos) opcionais ficam no banco e são marcados
como tal).

## Funcionalidades em detalhe

| Área | O que faz |
|---|---|
| **Autenticação** | Cadastro, login, tokens de acesso JWT, hash de senha com Argon2id, troca de senha (revoga as outras sessões), redefinição de senha por token, limite de requisições nos endpoints de autenticação. |
| **Serviços** | CRUD dos endpoints monitorados: nome, URL, descrição, método (`GET`/`HEAD`/`OPTIONS`), código de status esperado, intervalo (30 s – 24 h), timeout, pausar/retomar, visibilidade pública. |
| **Monitoramento automático** | O Celery Beat dispara a cada 15 s; os serviços com verificação pendente são reservados com `SELECT … FOR UPDATE SKIP LOCKED` e enviados aos workers, que os verificam com HTTPX. |
| **Registro das verificações** | Data e hora, status HTTP, tempo de resposta (ms), resultado (`success`, `failure`, `timeout`, `connection_error`, `blocked`, `internal_error`) e mensagem de erro. |
| **Métricas** | Disponibilidade, latência média / mínima / máxima / p95, contagem de verificações e falhas e séries por intervalo de tempo (1 h, 24 h, 7 d, 30 d) — tudo calculado em SQL. |
| **Incidentes** | Abertos após *N* falhas consecutivas (configurável), sem duplicação, resolvidos automaticamente na recuperação, com status *Investigando → Identificado → Resolvido* e duração. |
| **Alertas** | Notificações no app para quedas e recuperações, contador de não lidas, marcar como lida / marcar todas como lidas. Abstração de canais pronta para e-mail/webhooks. |
| **Status page pública** | `/status/<slug>` mostra o status geral, barras de disponibilidade de 30 dias por serviço e incidentes — nunca URLs nem dados da conta. |
| **Relatórios** | Tabela de SLA por serviço com meta de 99,9 %, gráfico comparativo e exportação em CSV. |
| **Configurações** | Perfil, senha, limite de falhas, intervalo/timeout padrão, notificações de recuperação. |

## Stack técnica

**Backend** — Python 3.12, FastAPI, SQLAlchemy 2 (ORM tipado), PostgreSQL 16, Alembic, Pydantic v2,
HTTPX, PyJWT, pwdlib (Argon2id), Celery + Celery Beat, Redis, Pytest, Ruff.

**Frontend** — React 19, TypeScript, Vite, Tailwind CSS 4, componentes no estilo shadcn/ui sobre
primitivas Radix, ícones Lucide, Recharts, React Router, Axios, TanStack Query, React Hook Form, Zod.

**Infraestrutura** — Docker, Docker Compose, Nginx (frontend estático + proxy reverso), GitHub Actions.

## Arquitetura

```mermaid
flowchart LR
    U[Navegador<br/>SPA React] -- "HTTPS /api (JWT)" --> N[Nginx]
    N --> A[FastAPI<br/>API REST]
    A <--> P[(PostgreSQL)]
    A -. limites e cache .-> R[(Redis)]
    B[Celery Beat<br/>a cada 15 s] -- dispatch_due_checks --> R
    R -- run_service_check --> W[Workers Celery]
    W <--> P
    W -- "HTTPX (protegido contra SSRF)" --> T((APIs<br/>monitoradas))
```

O backend segue um desenho em camadas — **rotas → serviços → repositórios → modelos** — para que
HTTP, regras de negócio e SQL fiquem em lugares separados:

| Camada | Responsabilidade |
|---|---|
| `api/routes` | Só HTTP: lê a entrada, chama um serviço, serializa a saída. As dependências (sessão do banco, usuário atual, limitador) são injetadas com o `Depends` do FastAPI. |
| `services` | Regras de negócio: detecção de incidentes, métricas, validação de URL, agendamento. Independentes do framework e reutilizadas pela API e pelos workers Celery. |
| `repositories` | Todo o SQL fica aqui. Toda consulta voltada ao usuário filtra pelo dono, então registros de outros usuários são invisíveis (404, não 403). |
| `models` / `schemas` | Entidades SQLAlchemy e contratos Pydantic de requisição/resposta. |
| `workers` | App Celery, despachante periódico, tarefa de verificação, lock distribuído. |
| `core` | Configurações, segurança (JWT/hash), formato de erro, limite de requisições, cache. |
| `demo` | Script de dados demonstrativos (inserir/remover). |

### Como uma verificação acontece

```mermaid
sequenceDiagram
    participant Beat as Celery Beat
    participant Disp as dispatch_due_checks
    participant DB as PostgreSQL
    participant W as run_service_check
    participant T as API alvo
    Beat->>Disp: disparo (a cada 15 s)
    Disp->>DB: SELECT serviços pendentes FOR UPDATE SKIP LOCKED
    Disp->>DB: next_check_at = agora + intervalo (mesma transação)
    Disp->>W: enfileira uma tarefa por serviço
    W->>W: lock no Redis "check:{id}" (pula se ocupado)
    W->>T: resolve DNS → valida IPs → requisição no IP fixado
    T-->>W: status / timeout / erro
    W->>DB: trava a linha do serviço, grava a verificação, atualiza o status
    W->>DB: abre ou resolve incidente + notificação
```

Mais detalhes — incluindo o motivo de cada decisão técnica — estão em
[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) (em inglês).

## Estrutura do projeto

```text
.
├── backend/
│   ├── app/
│   │   ├── api/            # rotas + dependências (auth, paginação, limite de requisições)
│   │   ├── core/           # configuração, segurança, erros, limites, cache, logs
│   │   ├── database/       # engine/sessão, base declarativa, tipos de coluna
│   │   ├── demo/           # dados demonstrativos (python -m app.demo)
│   │   ├── models/         # modelos SQLAlchemy e enums
│   │   ├── repositories/   # acesso a dados (todo o SQL)
│   │   ├── schemas/        # modelos Pydantic
│   │   ├── services/       # regras de negócio (monitoramento, incidentes, métricas…)
│   │   ├── utils/          # proteção SSRF, tempo, formatação
│   │   ├── workers/        # app Celery, tarefas, lock no Redis
│   │   └── main.py
│   ├── alembic/            # migrações
│   ├── tests/              # suíte pytest (PostgreSQL real)
│   ├── Dockerfile
│   └── requirements*.txt
├── frontend/
│   ├── src/
│   │   ├── api/            # funções tipadas dos endpoints
│   │   ├── components/     # primitivas de UI, layout, gráficos, serviços, incidentes
│   │   ├── hooks/          # hooks do TanStack Query
│   │   ├── lib/            # cliente axios, formatadores, schemas zod
│   │   ├── pages/          # componentes de rota
│   │   └── providers/      # contexto de autenticação
│   ├── nginx.conf
│   └── Dockerfile
├── docs/                   # arquitetura, implantação, setup no macOS, capturas de tela
├── scripts/                # dev-services.sh (PostgreSQL/Redis locais) e doctor.py (diagnóstico)
├── .vscode/                # tarefas para rodar tudo pelo VS Code
├── docker-compose.yml
├── .env.example
└── DEVELOPMENT.md          # registro de progresso, problemas conhecidos, próximos passos
```

## Modelo de dados

```mermaid
erDiagram
    users ||--o{ monitored_services : possui
    users ||--o{ notifications : recebe
    users ||--o{ password_reset_tokens : solicita
    monitored_services ||--o{ monitoring_checks : tem
    monitored_services ||--o{ incidents : tem
    incidents ||--o{ notifications : gera

    users {
        uuid id PK
        string email UK
        string password_hash
        int token_version
        int failure_threshold
        string status_page_slug UK
    }
    monitored_services {
        uuid id PK
        uuid owner_id FK
        string name "único por dono, sem diferenciar maiúsculas"
        string url
        string http_method
        int interval_seconds
        int timeout_seconds
        bool is_active
        bool is_public
        bool is_demo
        string status
        int consecutive_failures
        timestamptz next_check_at "indexado com is_active"
    }
    monitoring_checks {
        bigint id PK
        uuid service_id FK
        timestamptz checked_at "indexado com service_id"
        string result
        int status_code
        int response_time_ms
        string error_message
    }
    incidents {
        uuid id PK
        uuid service_id FK
        string status
        timestamptz started_at
        timestamptz resolved_at "único parcial: um aberto por serviço"
        int failed_checks
    }
    notifications {
        uuid id PK
        uuid user_id FK
        uuid service_id FK
        uuid incident_id FK
        string type
        timestamptz read_at
    }
```

Restrições que valem destacar: `CHECK (timeout_seconds < interval_seconds)`, um **índice único
parcial** `UNIQUE (service_id) WHERE resolved_at IS NULL` (o próprio banco impede incidentes abertos
duplicados), `ON DELETE CASCADE` de usuários → serviços → verificações/incidentes e `SET NULL` nas
notificações, para que os alertas sobrevivam à exclusão de um serviço.

## API REST

Documentação interativa (Swagger UI) em **`/api/docs`** e ReDoc em `/api/redoc`. Todos os erros
seguem o mesmo formato: `{"error": {"code": "...", "message": "...", "details": ...}}`.

| Método | Endpoint | Descrição |
|---|---|---|
| `POST` | `/api/auth/register` | Cria a conta → token |
| `POST` | `/api/auth/login` | Login → token |
| `GET` | `/api/auth/me` | Usuário atual |
| `POST` | `/api/auth/forgot-password` | Pede um link de redefinição (sempre 202) |
| `POST` | `/api/auth/reset-password` | Define uma nova senha com o token de redefinição |
| `PATCH` | `/api/account/profile` | Atualiza o nome |
| `POST` | `/api/account/password` | Troca a senha (revoga os tokens antigos) |
| `PUT` | `/api/account/preferences` | Limite de falhas, padrões, alertas de recuperação |
| `PUT` | `/api/account/status-page` | Endereço (slug) e título da status page pública |
| `GET` | `/api/dashboard/summary?period=` | Cartões, séries e comparação |
| `GET` | `/api/services?search=&status=&page=` | Lista (paginada, com filtros) |
| `POST` | `/api/services` | Cria |
| `GET` / `PUT` / `DELETE` | `/api/services/{id}` | Lê / substitui (todos os campos obrigatórios) / exclui |
| `PATCH` | `/api/services/{id}` | Altera só os campos enviados |
| `POST` | `/api/services/{id}/pause` · `/resume` | Pausa / retoma o monitoramento |
| `POST` | `/api/services/{id}/check` | Verifica agora (com limite de requisições) |
| `GET` | `/api/services/{id}/checks?period=&result=&page=` | Histórico de verificações |
| `GET` | `/api/services/{id}/metrics?period=` | Disponibilidade e latência |
| `GET` | `/api/incidents?status=&only_open=&service_id=` | Incidentes |
| `GET` / `PATCH` | `/api/incidents/{id}` | Lê / marca como `identified` ou `resolved` |
| `GET` | `/api/notifications?unread_only=` | Notificações |
| `GET` | `/api/notifications/unread-count` | Contador do sino |
| `PATCH` | `/api/notifications/{id}/read` | Marca como lida |
| `POST` | `/api/notifications/read-all` | Marca todas como lidas |
| `GET` | `/api/public/status/{slug}` | Status page pública (sem login; cache de 30 s, limite por IP) |
| `GET` | `/api/health` | Saúde da aplicação + verificação do banco |

## Como executar

### Com Docker

```bash
cp .env.example .env          # depois defina POSTGRES_PASSWORD e JWT_SECRET_KEY
docker compose up --build
```

| URL | O quê |
|---|---|
| http://localhost:8080 | Aplicação web |
| http://localhost:8080/api/docs | Swagger UI (via Nginx; a porta da API não é publicada) |

> Situação da verificação: os arquivos Docker foram escritos junto com o código, mas **ainda não
> foram executados** no ambiente em que esta versão foi desenvolvida (não havia Docker disponível
> lá). Todo o restante abaixo foi executado e verificado — veja [DEVELOPMENT.md](DEVELOPMENT.md).

O container da API roda `alembic upgrade head` ao iniciar. O Compose sobe PostgreSQL, Redis, a API,
um worker Celery, o Celery Beat e o frontend servido pelo Nginx.

### Sem Docker

Requisitos: Python 3.12+, Node 20+, PostgreSQL 14+, **Redis 6.2+** (o transporte Redis do Celery usa
`ZRANGE … BYSCORE`).

```bash
# backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env            # defina DATABASE_URL, REDIS_URL, JWT_SECRET_KEY
alembic upgrade head
uvicorn app.main:app --reload   # API na porta 8000

# em mais dois terminais (mesmo venv)
celery -A app.workers.celery_app worker -Q checks,scheduler --pool threads --loglevel INFO
celery -A app.workers.celery_app beat --loglevel INFO

# frontend
cd frontend
npm install
npm run dev                     # http://localhost:5173, encaminha /api para a porta 8000
```

> No macOS, recomenda-se `--pool threads` para o worker (as verificações são de I/O e threads são
> mais leves que processos); o pool padrão (prefork) também foi verificado e funciona com o Celery 5.7.
>
> **Passo a passo no macOS:** [docs/LOCAL_SETUP_MACOS.md](docs/LOCAL_SETUP_MACOS.md) — PostgreSQL e
> Redis sem Docker nem Homebrew (`scripts/dev-services.sh`) e um verificador de ambiente
> (`scripts/doctor.py`) que confere dependências, `.env`, bancos, migrações e os quatro processos
> em execução.

### Pelo VS Code

Abra a pasta do projeto no VS Code, aperte **Cmd+Shift+P → Tasks: Run Task** e escolha
**PulseMonitor: iniciar tudo**. A tarefa liga o PostgreSQL e o Redis locais e abre um terminal para
cada processo (API, Worker, Beat e Frontend). Há também tarefas para os testes, as migrações, o
diagnóstico e os dados demonstrativos.

### Na internet (Vercel + backend hospedado)

O frontend pode ficar na Vercel (`frontend/vercel.json` já configura as rotas), mas a API, o Worker,
o PostgreSQL e o Redis precisam de hospedagem própria. Passo a passo, variáveis e limitações em
[docs/DEPLOY_VERCEL.md](docs/DEPLOY_VERCEL.md).

## Dados demonstrativos

Um script de seed preenche uma conta com **10 serviços demonstrativos e 30 dias de histórico**, para
que o dashboard, os gráficos, os relatórios e a lista de incidentes tenham o que mostrar. Ele nunca
altera dados reais.

```bash
cd backend
../.venv/bin/python -m app.demo status --email voce@empresa.com
../.venv/bin/python -m app.demo add    --email voce@empresa.com
../.venv/bin/python -m app.demo reset  --email voce@empresa.com   # recria, com histórico até "agora"
../.venv/bin/python -m app.demo remove --email voce@empresa.com   # pede confirmação
```

(Use `.venv` em vez de `../.venv` se o seu ambiente virtual estiver dentro de `backend/`. No VS Code,
os mesmos comandos são as tarefas **Demo: status**, **Demo: inserir dados**,
**Demo: recriar (histórico até agora)** e **Demo: remover dados**.)

- **Dados reais, regras reais.** O script planeja os resultados das verificações (latência, erros
  5xx, timeouts, erros de conexão) no intervalo de cada serviço e os reproduz pelo próprio código
  do worker (`MonitoringService._apply_outcome`, `IncidentService.evaluate`). Status, contadores de
  falhas, incidentes, notificações e todos os números do dashboard são calculados a partir das
  verificações gravadas.
- **Situações:** 5 online (alguns com incidentes resolvidos), 2 instáveis (falhando, mas abaixo do
  limite de falhas da conta, com picos de latência), 2 offline (com incidente aberto) e 1 pausado.
- **Bem identificados:** `monitored_services.is_demo = true`, descrição começando com `[DEMO]`, URLs
  no domínio reservado `.example`, selo **Demo** na interface e `is_demo` na API.
- **Isolados:** os serviços demo nunca são verificados pelo worker, nunca aparecem na status page
  pública e são somente leitura pela API (editar, pausar, retomar e verificar manualmente respondem
  409). Podem ser excluídos individualmente; ao excluir um, as notificações dele vão junto.
- **Inserção e remoção seguras:** o `add` roda em uma única transação e se recusa a rodar se já
  houver dados demo ou se um serviço real tiver o mesmo nome; o `remove` apaga apenas os serviços
  `is_demo` da conta, as notificações deles e (por `ON DELETE CASCADE`) as verificações e os
  incidentes.
- O histórico não avança sozinho: depois de algumas horas, a "última verificação" fica antiga. Rode
  `reset` para trazê-lo até o momento atual.

## Executando os testes

A suíte precisa de um banco PostgreSQL que possa ser apagado (o esquema é recriado pelas migrações do
Alembic a cada execução). Ela nunca acessa a rede: DNS e HTTP são substituídos por simulações em
memória.

```bash
cd backend
export TEST_DATABASE_URL=postgresql+psycopg://pulse:pulse@localhost:5432/pulsemonitor_test
pytest --cov=app
ruff check . && ruff format --check .
```

Resultado atual: **157 testes passando, 96 % de cobertura de linhas.** Áreas cobertas: cadastro,
login e validação de token, troca/redefinição de senha, limite de requisições, CRUD e validação de
serviços, proteção SSRF (faixas privadas, formas IPv6, respostas de DNS, redirecionamentos),
classificação das verificações (sucesso, status inesperado, timeout, erro de conexão, loop de
redirecionamento), abertura/deduplicação/recuperação de incidentes, cálculo de disponibilidade e
percentis, agregação do dashboard, privacidade da página pública, isolamento entre usuários,
reserva de serviços pelo agendador, tarefas Celery e dados demonstrativos.

## Variáveis de ambiente

| Variável | Padrão | Descrição |
|---|---|---|
| `DATABASE_URL` | — | URL do SQLAlchemy (`postgresql+psycopg://…`) |
| `REDIS_URL` | `redis://localhost:6379/0` | Broker do Celery, locks, limites e cache |
| `JWT_SECRET_KEY` | **obrigatória** | ≥ 32 caracteres; a aplicação não inicia sem ela |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `60` | Validade do token |
| `CORS_ORIGINS` | `http://localhost:5173` | Origens permitidas, separadas por vírgula |
| `FRONTEND_URL` | `http://localhost:5173` | Usada nos links de redefinição de senha |
| `SCHEDULER_TICK_SECONDS` | `15` | Com que frequência o Beat procura verificações pendentes |
| `MAX_SERVICES_PER_USER` | `50` | Limite contra abuso |
| `CHECK_RETENTION_DAYS` | `90` | Verificações mais antigas são apagadas a cada 6 h |
| `RATE_LIMIT_ENABLED` | `true` | Liga/desliga o limitador |
| `AUTH_RATE_LIMIT_PER_MINUTE` | `10` | Por IP, nos endpoints de autenticação |
| `MANUAL_CHECK_RATE_LIMIT_PER_MINUTE` | `6` | Por usuário |
| `PUBLIC_RATE_LIMIT_PER_MINUTE` | `60` | Status page pública, por IP |
| `PUBLIC_STATUS_CACHE_SECONDS` | `30` | Por quanto tempo a página pública fica em cache no Redis |

Veja a lista completa em [.env.example](.env.example).

## Segurança

- **Proteção contra SSRF** — o risco mais importante para uma ferramenta de monitoramento. Apenas
  `http`/`https`, sem credenciais na URL, `localhost`/`*.internal`/`*.local` recusados, e **toda**
  resposta de DNS precisa ser um IP roteável publicamente (faixas privadas, loopback,
  link-local/metadados de nuvem, CGNAT, multicast, reservadas e as formas IPv4-mapped/NAT64/6to4 são
  bloqueadas). A verificação então se conecta ao IP validado (DNS fixado, para que uma resposta de
  DNS rebinding não seja trocada no meio) enquanto o TLS continua sendo validado contra o nome
  original. Redirecionamentos são seguidos manualmente e cada salto é validado de novo. Proxies do
  ambiente são ignorados e o corpo das respostas nunca é baixado.
- **Apenas métodos seguros** — o monitoramento usa `GET`, `HEAD` ou `OPTIONS`, então a ferramenta
  não pode ser usada para disparar requisições que alterem dados de terceiros.
- **Senhas** — Argon2id via `pwdlib`; o login leva o mesmo tempo para e-mails inexistentes (sem
  enumeração de contas); os tokens de redefinição são aleatórios, de uso único, expiram em 30 min e
  só o hash SHA-256 deles é armazenado.
- **Tokens** — JWT de curta duração com o campo `token_version`: trocar ou redefinir a senha
  invalida todos os tokens emitidos antes.
- **Autorização** — toda consulta é filtrada pelo dono na camada de repositórios; IDs de outros
  usuários retornam 404.
- **Validação de entrada** — Pydantic na API (campos desconhecidos são recusados), Zod no cliente e
  restrições `CHECK` no banco.
- **SQL injection** — apenas consultas via ORM/parametrizadas.
- **Limite de requisições** — limites de janela fixa no Redis para autenticação, verificações
  manuais e a status page pública (que também tem cache). O login é limitado por IP **e** por conta,
  então trocar ou falsificar IPs não ajuda numa tentativa de força bruta. O `X-Forwarded-For` só é
  aceito vindo da rede interna do Docker (`FORWARDED_ALLOW_IPS`), o Nginx o sobrescreve com o
  endereço real do cliente e o container da API não publica nenhuma porta.
- **Cabeçalhos e CORS** — lista explícita de origens permitidas, `nosniff`, `X-Frame-Options: DENY`,
  `Referrer-Policy`.
- **Segredos** — lidos apenas de variáveis de ambiente; o `.env` é ignorado pelo git; os containers
  rodam com usuário sem privilégios de root.

## Capturas de tela

| Dashboard | Detalhes do serviço |
|---|---|
| ![Gráficos do dashboard](docs/screenshots/dashboard-charts.jpg) | ![Detalhes do serviço](docs/screenshots/service-details.jpg) |
| **Histórico de verificações** | **Status page pública** |
| ![Histórico de verificações](docs/screenshots/check-history.jpg) | ![Status page pública](docs/screenshots/public-status-page.jpg) |

Todas as capturas mostram verificações reais contra endpoints públicos (`example.com`, `github.com`,
`httpbin.org`) coletadas pelos workers em execução.

## Próximos passos

- [ ] Notificações por e-mail (`EmailSender` via SMTP/provedor + um `NotificationChannel`)
- [ ] Canais de alerta por webhook / Slack / Discord
- [ ] Verificações em várias regiões, para distinguir falhas regionais de quedas globais
- [ ] Validação de palavras-chave/JSON no corpo das respostas
- [ ] Monitoramento da expiração de certificados TLS
- [ ] Refresh tokens em cookies HttpOnly
- [ ] Particionamento (por mês) da tabela `monitoring_checks`
- [ ] Testes unitários/e2e no frontend (Vitest + Playwright)

## Autora

Desenvolvido por Emily Lamin.

[GitHub](https://github.com/lamiincyber)

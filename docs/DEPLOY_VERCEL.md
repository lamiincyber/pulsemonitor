# Publicar o PulseMonitor: frontend na Vercel, backend fora dela

A Vercel hospeda **só o frontend** (arquivos estáticos do React). O resto precisa de hospedagem
própria, porque são processos que ficam rodando o tempo todo ou bancos de dados:

| Peça | O que é | Onde pode ficar (exemplos) |
|---|---|---|
| Frontend | `frontend/` (Vite + React) | **Vercel** |
| API | `backend/` (FastAPI), imagem `backend/Dockerfile` | Render, Railway, Fly.io… (serviço web com Docker) |
| Worker + Beat | mesmos arquivos do backend, comando Celery | o mesmo provedor da API (serviço "background worker") |
| PostgreSQL 14+ | banco principal | Neon, Supabase, Render PostgreSQL, Railway |
| Redis **6.2+** | fila do Celery, limites de requisição, cache | Upstash, Render Key Value, Railway |

> **Sem o Worker e o Beat, o login e as telas funcionam, mas nenhum serviço é verificado
> automaticamente** (o status não muda, não há histórico novo nem incidentes).

Os nomes dos provedores acima são exemplos. Confira os planos, limites e preços diretamente com cada um.

---

## Opção gratuita: backend também na Vercel

O backend também pode rodar na Vercel (plano Hobby), com o PostgreSQL e o Redis criados pelo
Marketplace da Vercel (Neon e Upstash, ambos com plano gratuito). A diferença está no monitoramento
automático:

- A Vercel não mantém o Worker e o Beat do Celery rodando. No lugar deles, um **Schedule** da
  Vercel chama `POST /api/internal/run-due-checks` a cada 15 minutos (o mínimo do plano Hobby,
  com até 15 minutos de variação). Essa rota roda as mesmas regras do worker e exige
  `Authorization: Bearer <CRON_SECRET>`.
- Na prática, cada serviço é verificado **a cada ~15–30 minutos**, não a cada 15 segundos.
  O botão "Verificar agora" continua instantâneo.
- O Schedules está em beta, e o plano Hobby permite até 5.000 execuções por mês. A cada
  15 minutos são cerca de 2.900 por mês.

Configuração do projeto do backend na Vercel:

| Item | Valor |
|---|---|
| Root Directory | `backend` |
| Framework | FastAPI (detectado por `pyproject.toml` → `[tool.vercel] entrypoint = "app.main:app"`) |
| Build | `python -m alembic upgrade head`, roda a cada deploy (`[tool.vercel.scripts]`) |
| Schedule | `backend/vercel.json` (`*/15 * * * *` → `/api/internal/run-due-checks`) |

Variáveis de ambiente do projeto do backend:
- `DATABASE_URL` e `REDIS_URL`: com o mesmo nome, ou copiadas das variáveis que as integrações
  Neon e Upstash criarem.
- `JWT_SECRET_KEY`, `ENVIRONMENT=production`, `CORS_ORIGINS` e `FRONTEND_URL`: como na tabela
  da seção 4.
- **`CRON_SECRET`**: texto aleatório com 16 ou mais letras e números.

A Vercel define `VERCEL=1` sozinha. Com isso, a API usa o `X-Forwarded-For` (que a Vercel
sobrescreve com o IP real do cliente) para os limites por IP.

### Levar uma conta do banco local para o banco da internet

O banco da Vercel começa vazio. Para usar lá uma conta que já existe no seu Mac (com a mesma
senha, os serviços, o histórico e os incidentes), rode dentro de `backend/`:

```bash
../.venv/bin/python -m app.transfer --email voce@empresa.com --clipboard
```

O comando pede para você abrir o banco Neon (Vercel → Storage → aba `.env.local`), clicar em
**Show secret** e depois em **Copy Snippet**, e só então apertar Enter. O endereço é lido da área
de transferência e nunca aparece na tela.

O comando só **insere** dados no destino e nunca altera nem apaga nada em nenhum dos bancos.
Rodar duas vezes não duplica nada. Use `--without-demo` para não levar os serviços
demonstrativos. Se o site já tiver outra conta com o mesmo e-mail, o comando para sem mudar nada.

## 1. Por que aparecia "The page could not be found"

O frontend usa rotas no navegador (`/login`, `/services/…`, `/status/…`). Ao abrir uma dessas URLs
diretamente, a Vercel procurava um arquivo com esse nome e respondia 404. O arquivo
[`frontend/vercel.json`](../frontend/vercel.json) resolve isso: qualquer caminho que não seja um
arquivo real é servido pelo `index.html`.

O `vercel.json` precisa estar na pasta que a Vercel usa como raiz do projeto. Por isso, o
**Root Directory deve ser `frontend`** (passo 5).

## 2. Como o frontend fala com o backend

- Todas as chamadas usam a base definida em `frontend/src/lib/api.ts`:
  - **`VITE_API_URL`** (definida no momento do build), por exemplo `https://<endereço-da-api>/api`;
  - sem ela, `/api` no mesmo domínio. Isso só funciona localmente (proxy do Vite) ou no Docker
    (proxy do Nginx). Na Vercel daria 404, e o app mostra "Servidor da API não encontrado.
    Verifique a configuração VITE_API_URL."
- O login devolve um token JWT, salvo no navegador e enviado no cabeçalho `Authorization`. Não há
  cookies, por isso o CORS não precisa de credenciais.
- Como frontend e API ficam em domínios diferentes, a API só aceita requisições das origens listadas
  em **`CORS_ORIGINS`**.

## 3. Hospedar o PostgreSQL e o Redis

1. Crie um banco **PostgreSQL** e copie a URL de conexão.
   - Pode ser `postgres://…`, `postgresql://…` ou `postgresql+psycopg://…`: o backend converte
     para o driver correto sozinho.
   - Prefira a **conexão direta** (não a "pooled"). O backend envia o parâmetro de inicialização
     `options=-c timezone=utc`, e alguns poolers recusam esse parâmetro. Isso não foi testado em
     cada provedor.
   - Mantenha os parâmetros de SSL que o provedor incluir na URL (por exemplo `?sslmode=require`).
2. Crie um **Redis 6.2 ou mais novo** e copie a URL.
   - `redis://…` e `rediss://…` (com TLS) são aceitos; com `rediss://` o certificado é verificado.
   - O Celery consulta o Redis o tempo todo. Em planos gratuitos com cota de comandos, confira se
     a cota é suficiente.

O banco de produção começa **vazio**: as tabelas são criadas pelas migrações quando a API sobe, e
você precisa criar uma conta nova pelo site. Os dados do seu computador não vão junto.

## 4. Hospedar a API e o Worker

Em qualquer provedor que rode Docker a partir do GitHub:

### Serviço web (API)

- Repositório: `lamiincyber/pulsemonitor`, **diretório raiz `backend`**, Dockerfile `backend/Dockerfile`.
- Comando: o do Dockerfile. Ele roda `alembic upgrade head`, que cria e atualiza as tabelas sem
  apagar dados, e depois inicia a API na porta `$PORT` (ou 8000).
- Health check: `/api/health`.
- Endereço público: o provedor gera algo como `https://<nome>.<provedor>`. Esse é o
  **endereço da API**. Confira abrindo `https://<endereço-da-api>/api/health`, que deve responder
  `{"status": "ok", "database": "ok"}`.

### Background worker (Worker + Beat num processo só)

- Mesmo repositório, mesmo diretório `backend`, mesmo Dockerfile, com o comando trocado por:
  ```
  celery -A app.workers.celery_app worker -B -Q checks,scheduler --pool threads --concurrency 8 --loglevel INFO
  ```
- O `-B` roda o agendador (Beat) dentro do Worker. Use **exatamente uma instância** desse serviço.
  Testado localmente: o Beat embutido disparou as verificações a cada 15 s.
- Se preferir separar: um serviço com o comando acima **sem** `-B` (pode ter várias instâncias) e
  outro, de uma instância só, com `celery -A app.workers.celery_app beat --loglevel INFO`.

### Variáveis de ambiente do backend (API **e** Worker)

| Variável | Valor / origem |
|---|---|
| `DATABASE_URL` | URL do PostgreSQL (passo 3) |
| `REDIS_URL` | URL do Redis (passo 3) |
| `JWT_SECRET_KEY` | segredo novo com 32+ caracteres. Gere com `python3 -c "import secrets; print(secrets.token_urlsafe(48))"`. Não reutilize o do seu `.env` local e nunca o coloque no GitHub |
| `ENVIRONMENT` | `production` |
| `CORS_ORIGINS` | o endereço do site na Vercel, por exemplo `https://<projeto>.vercel.app` (sem `/` no final; várias origens separadas por vírgula) |
| `FRONTEND_URL` | o mesmo endereço da Vercel (usado nos links de redefinição de senha) |
| `FORWARDED_ALLOW_IPS` | veja a observação abaixo (só na API) |

As outras variáveis do [`.env.example`](../.env.example) são opcionais e já têm padrão.

**Sobre `FORWARDED_ALLOW_IPS`:** o Dockerfile confia só em `127.0.0.1`. Atrás do proxy do provedor,
a API então enxerga o IP do proxy, e todos os usuários dividem o mesmo limite por IP (por exemplo,
10 tentativas de login por minuto para todo mundo).
- Se o provedor documentar a faixa de IPs do proxy dele, use essa faixa.
- `*` faz a API usar o IP real do cliente, mas permite que alguém falsifique o IP para burlar os
  limites por IP. O limite de login **por conta** continua valendo nos dois casos.

## 5. Configurar a Vercel

1. Na Vercel, abra o projeto → **Settings → General → Root Directory** = `frontend`.
   Framework: **Vite**. Os comandos de build já vêm do `vercel.json`.
2. **Settings → Environment Variables** → adicione:

   | Nome | Valor | Ambientes |
   |---|---|---|
   | `VITE_API_URL` | `https://<endereço-da-api>/api` (o endereço do passo 4 + `/api`) | Production (e Preview, se quiser) |

   Essa é a **única** variável do frontend.
3. **Deployments → Redeploy.** A variável é lida no build, então mudar o valor exige um novo deploy.
4. Volte ao backend e confira se `CORS_ORIGINS` e `FRONTEND_URL` têm exatamente o endereço do site na
   Vercel. Se mudou algo, reinicie a API.

> Deploys de **Preview** da Vercel usam outro endereço (`https://<projeto>-<hash>.vercel.app`). Para
> que funcionem, esse endereço também precisa estar em `CORS_ORIGINS`.

## 6. Conferir se tudo funciona

1. `https://<endereço-da-api>/api/health` → `"database": "ok"`.
2. `https://<projeto>.vercel.app/login` abre direto, sem 404.
3. **Criar conta** → entra no dashboard.
4. Cadastre um serviço público (por exemplo `https://example.com`). Em até ~15 s a primeira
   verificação aparece. Se não aparecer, o Worker não está rodando: veja os logs dele.
5. Histórico de verificações, incidentes e notificações passam a ser preenchidos conforme as
   verificações acontecem.
6. Dados demonstrativos (opcional), pelo terminal/shell do serviço da API no provedor:
   `python -m app.demo add --email <seu-email-de-producao>`.

## 7. Limitações conhecidas

- **Esqueci minha senha:** o envio de e-mail ainda não existe. O link de redefinição só aparece
  nos logs da API.
- O que foi verificado localmente:
  - build com `VITE_API_URL` apontando para outro endereço;
  - CORS (origem permitida aceita, outra origem recusada, erros com cabeçalho CORS);
  - login de teste passando pelo preflight;
  - Worker com Beat embutido.
- O que **não** foi verificado:
  - o comportamento real da Vercel (o `vercel.json` segue o formato documentado pela Vercel);
  - o build da imagem Docker (não havia Docker disponível);
  - um Redis com TLS de verdade.

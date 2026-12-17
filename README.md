# MbxRead

[한국어](README.ko.md)

MbxRead is a reading app for learners of Korean. You read real texts (articles, YouTube
subtitles, books, feeds), tap the words you don't know, build a flashcard for each one and
sync the cards to Anki. Every word is saved by its **dictionary form**, so once you save
풀려서, every other form of 풀리다 lights up in every text. It runs on your own machine in
Docker; the language models run locally too, and no paid model API is used.

**Demo: [miobix.github.io/MbxRead-public](https://miobix.github.io/MbxRead-public/)**. A
static build with three sample texts: nothing is live, and the words you save stay in your
browser. The [tour](#tour-of-the-demo) below shows what each part of it is.

## What happens when you read
1. **Pick a text.** The library scores every text for *you* before you open it: what share
   of its words you already know and how many new words each page brings, next to a general
   level from a graded national vocabulary list.
2. **Tap a word.** The tokenizer (kiwipiepy) has already turned every word into its
   dictionary form (lemma). The word opens a card with a translation (DeepL), the
   dictionary entries (krdict) and *Similar usage*: other sentences in your library where
   the word has the same sense, ranked by a local embedding model and explained by a local
   LLM.
3. **Save.** The term is stored by lemma, so every inflection highlights from then on.
4. **Sync to Anki.** One button pushes new and edited cards to Anki desktop. Cards Anki
   considers mature come back as *known*.

## Tour of the demo
The demo opens on the **Library**. Each card shows the text's own score: *67% known, 26
new/pg* means a third of its words are new to you and each page brings about 26 of them;
*general: easy* is the level from the graded list, the same for everyone.

![The library: each text scored for the reader](docs/img/library.png)

Tap a word in the reader to open it. Here 풀려서 opens as **풀리다**, with the sentence it
came from. *Dictionary* lists the krdict senses; clicking one puts it on the card (the green
chip, the card's Back). *Translate* asks DeepL for the word. *Examples* and *Add your
own* fill the rest of the card.

![The word card: lemma, dictionary senses, card fields](docs/img/popover.png)

**Save**, and the word is highlighted wherever any form of it appears: saving 풀려서 in the
first paragraph also marks 풀리는 in the third.

![After saving: both forms of 풀리다 highlighted](docs/img/highlights.png)

**Similar usage** answers the question a dictionary can't: which of the senses is this one?
It finds the word's other sentences in your library, ranks them by sense, and a local LLM
(gemma4) names the sense and says which sentences share it. Here: *be relieved*, the same
sense as in 스트레스가 다 풀리는. *Add to back* puts that line on the card. In the demo
this answer is recorded from a real run of the app.

![Similar usage: the same word in the same sense, named by the local LLM](docs/img/usage.png)

More on each part, the measurements, the architecture and the delivery pipeline:
[docs/FEATURES.md](docs/FEATURES.md).

## Run it
**Needs:** Docker with Compose, and git.

```
git clone https://github.com/miobix/MbxRead-public.git
cd MbxRead-public
cp .env.example .env      # fill in the keys you have (see Configuration)
docker compose up -d --build
```

Open `http://localhost:8002`. Check health at `/api/health`; logs with
`docker compose logs -f mbxread`. After pulling changes, run `docker compose up -d --build`
again. Every service has `restart: unless-stopped`, so the app comes back whenever Docker
starts.

### Configuration (`.env`)

| Variable | Needed for | |
|---|---|---|
| `DEEPL_API_KEY` | Translate | Free at https://www.deepl.com/pro-api (500k chars/month) |
| `KRDICT_API_KEY` | Dictionary, examples | Free at https://krdict.korean.go.kr/openApi/openApiInfo |
| `TZ` | Stats | Your IANA time zone (e.g. `Asia/Seoul`): which day a read counts for |
| `POSTGRES_PASSWORD` | optional | Default `mbxread`; the db listens on `127.0.0.1` only |
| `ALLOWED_HOSTS` | Phone access | Extra host names the app answers to, comma-separated |
| `BACKUP_DIR` | optional | Where nightly dumps go (default `./backups`) |

Without keys the app still runs: Translate says the DeepL key is missing, and Dictionary
comes back empty. Restart after editing: `docker compose up -d`.

### Optional parts

- **Anki sync:** Anki desktop with the AnkiConnect add-on (code `2055492159`), open on the
  same computer. Compose reaches it at `host.docker.internal:8765`. On Linux, set
  AnkiConnect's `webBindAddress` to `0.0.0.0` (its default refuses containers). Full
  guide: [ANKI.md](ANKI.md).
- **Similar usage:** compose starts `embed` (downloads ~2 GB of bge-m3 weights on first
  start) and `ollama`. Pull the LLM once: `docker compose exec ollama ollama pull gemma4:e4b`.
  Library texts are indexed in the background. Without these the rest of the app works
  normally.
- **Phone access:** the app has no login, so it is published on `127.0.0.1` only. Use
  Tailscale to reach it from your own devices: install it on the computer and the phone
  (same account), run `tailscale serve --bg --http=8002 localhost:8002` once on the
  computer, add the computer's Tailscale names to `.env`
  (`ALLOWED_HOSTS=<computer-name>,<computer-name>.<tailnet>.ts.net`) and restart, then
  open `http://<computer-name>:8002` on the phone. Never use `tailscale funnel`: that
  makes it public.
- **Host and Origin checks:** the app answers only to `127.0.0.1`, `localhost` and
  `ALLOWED_HOSTS`, and refuses writes (POST/PUT/PATCH/DELETE) sent from any other site's
  page. A request with no `Origin` header (curl, scripts) still works.

### Backups and moving machines

The `backup` service writes `mbxread-<date>.dump` (`pg_dump -Fc`) daily into `BACKUP_DIR`
and keeps the newest 14 (`docker compose logs backup` shows each run).

To restore on a new machine: clone, copy `.env`, then

```
docker compose up -d --wait db
docker compose cp mbxread-2026-11-17.dump db:/tmp/restore.dump
docker compose exec db pg_restore -U mbxread -d mbxread --clean --if-exists /tmp/restore.dump
docker compose up -d --build
```

and pull the LLM again (see Optional parts).

### Development

```
python -m venv .venv
.venv/bin/pip install -r requirements-dev.txt     # Windows: .venv\Scripts\pip
docker compose up -d db                            # tests and dev runs use it (127.0.0.1:5433)
.venv/bin/python -m pytest server/tests -q         # offline: every external service is mocked
cd web && npm ci && npm run lint && npm run build
```

- Tests create a throwaway database per test, so they never touch your data.
- Dev server: stop the compose app (`docker compose stop mbxread`), then
  `uvicorn server.main:app --port 8002` from the repo root; it serves `web/out`. On
  Windows, `start.ps1` does that, rebuilding `web/` first if it's stale.
- `requirements.txt` is what the image installs; test-only deps go in
  `requirements-dev.txt`.

### Terraform

`infra/` describes a second, disposable copy of the stack with Terraform and the Docker
provider (containers `mbxread-tf-*`, app on `http://127.0.0.1:18002`, empty database). It
never touches the compose stack.

```
cd infra
terraform init
terraform apply      # -var enable_models=true adds embed + ollama (downloads model weights)
terraform destroy
```

CI runs the same apply, health check and destroy on every pull request.

## Results
How each was measured is in [docs/FEATURES.md](docs/FEATURES.md#similar-usage-same-word-same-sense).

| What | Result |
|---|---|
| Similar usage, 100 hand-labelled sentences (8 words, 2-4 senses each): a same-sense sentence ranked first | 73% with bge-m3 vectors, against 46% for keyword overlap and 28% by chance |
| The local LLM's sense line (gemma4:e4b) | right 96% of the time, so no cheap/strong model router was built |
| Tests | 331, offline, every external service mocked, a throwaway Postgres database per test |

## Layout

```
server/          FastAPI app: API routes, Postgres schema, tokenizer, usage search
web/             Next.js frontend, built to web/out and served by the app
translate_svc/   DeepL, krdict and their caches, used as a library
import_tools/    YouTube subtitles and PDF text extraction (also usable as CLIs)
scripts/         one-off and eval scripts (demo data, usage eval, SQLite migration)
infra/           Terraform: the disposable stack, also run in CI
docs/            features, architecture, spec, decision log, status
compose.yaml     app + Postgres + embed + ollama + backup
Dockerfile       the app image (API + web); .dockerignore is an allowlist
```

## Docs
`docs/FEATURES.md` (how each part works, measurements, architecture), `docs/STATUS.md`
(current state), `docs/SPEC.md` (what is built), `docs/ARCHITECTURE.md` (schema and API),
`docs/DECISIONS.md` (why). `docs/README.md` explains what each doc is for.

## Licence
MIT, see [LICENSE](LICENSE). The Korean Wikipedia excerpt in the demo is CC BY-SA, credited
in the demo itself.

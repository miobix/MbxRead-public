# Decision log (append-only)

## 2026-07-19 — Rebuild from scratch instead of extending Lute
Lute keys terms by surface text; the user needs lemma-based terms (save 입다, highlight
입고/입은/입었어요…), a deliberate tap→tooltip→translate→save flow instead of
all-words-clickable, and hand-editable lemma+translation. All three fight Lute's core
design. `translate_svc/` (DeepL/Claude + cache + krdict) is reused as a library.

## 2026-07-19 — kiwipiepy for Korean morphology
Pure-pip, no system deps, works on Windows/Py3.10. Heuristic eojeol→lemma mapping is
acceptable because the UI lets the user correct the lemma before saving.

## 2026-07-19 — Remote access via Tailscale, no auth code
App stays on the user's PC; tailnet-private. Public deploy + login explicitly out of scope.

## 2026-07-19 — Anki: AnkiConnect pool-sync, no .apkg files
User wants words to accumulate with per-word deck assignment and be pushed manually in
bulk from the PC; edits must UPDATE existing notes (store `anki_note_id`), never duplicate.
Downloads (.apkg) rejected as bothersome.

## 2026-07-19 — Frontend: Next.js static export served by FastAPI
User rejected Jinja ("ugly and clunky") and asked for Next.js. Static export keeps
production to a single uvicorn process; `next dev` for development.

## 2026-07-19 — 3 word statuses
learning (highlighted, synced) / known (plain, not synced) / ignored. Lute's 1–5 scale
deemed unnecessary UI.

## 2026-07-21 — venv on Python 3.10, not the system's newer default
The machine has 3.10, 3.12 (x2), and Anaconda's python on PATH; `py -3.10 -m venv
.venv` was used explicitly since SPEC assumes 3.10 for kiwipiepy compatibility. 3.10
installed kiwipiepy 0.23.2 cleanly with no build step needed.

## 2026-07-21 — Tokenizer rule 2 matches verb tag by prefix, not exact tag
kiwipiepy tags irregular-conjugation verb/adjective stems with a suffixed subtag —
`VV-R` (ㄹ-irregular, e.g. 입다), `VV-I` (ㄷ-irregular, e.g. 듣다/돕다), `VA-I`
(ㅂ-irregular, e.g. 덥다) — rather than the bare `VV`/`VA`/`VX` SPEC §6 rule 2 shows
in its examples. Verified via direct `kiwi.tokenize()` probing on 입고, 들어요, 더워요,
도와요, 갔다. `tokenizer.py` matches `tag.startswith(("VV","VA","VX"))` so these
common irregular verbs still resolve; `pos` on the emitted token is left as the exact
kiwi tag (e.g. `VV-R`) rather than normalized, since SPEC only requires "pos (tag of
chosen morpheme)".

## 2026-07-21 — Oversized single-sentence pages allowed over mid-sentence splits
`paging.split_pages` prioritizes "never split mid-sentence" over the ~1500-char page
size target: if one sentence alone exceeds `max_chars` (no break point found within
the limit), it takes the next available break point past the limit rather than
cutting the sentence. An oversized page is a minor UX cost; a torn sentence would
break tokenizer offsets' usefulness to the reader.

## 2026-07-21 — Translate/dict tests mock at the route module boundary, not httpx
`server/routes/translate.py` imports the `translate` function by name from
`translate_svc.translators`, so tests monkeypatch `server.routes.translate.translate`
directly rather than `translate_svc.translators.translate` (patching the latter
wouldn't affect the already-bound name in the route module) or `httpx.post` (which
would still exercise `translate_svc.cache`, writing to the real
`translate_cache.sqlite3` — forbidden by CLAUDE.md). `krdict` is imported as a
module, not a bare function, so `server.routes.translate.krdict.lookup` and
`translate_svc.krdict.lookup` are the same object and either patch target works.

## 2026-07-21 — DB init moved to FastAPI lifespan, not app-factory call time
`create_app()` only registers a `lifespan` handler that calls `db.init_db(path)`;
init doesn't run at import/factory-call time. This lets `server/main.py` be imported
(and `create_app()` called with a temp path) in tests without ever touching the real
`reader.db`, while `uvicorn server.main:app` still initializes the real DB on actual
startup via the same lifespan hook.

## 2026-07-21 — Highlighting stays exact-lemma-match even right after a correction
SPEC §5 defines highlighting as `token.lemma in terms && status === 'learning'` —
purely a string match against each token's own (fixed, tokenizer-computed) lemma.
Verified directly: created a term for 입다 (matching the 입고 token, which
highlighted correctly), then renamed it to 착용하다 via PATCH (simulating "tap a
highlighted token → edit lemma → Save"). On a fresh page reload, *no* token
highighted anymore — because 입고's own computed lemma is still 입다, and the terms
map no longer has that key. This is correct per the literal spec rule, but means
SPEC §11's manual-check wording ("hand-correct a bad lemma guess; highlight follows
the corrected lemma") only holds for *other* occurrences whose own tokenizer lemma
matches the corrected string, not necessarily the exact instance that was tapped, if
its own tokenizer guess differs from the correction. No special-case "instance
override" was added — the plain rule is simpler, matches the spec's own words, and
avoids client/server highlight state diverging after a reload.

## 2026-07-21 — Deck select is hardcoded to `["Korean"]` pending Epic 7
SPEC §7's popover needs a deck `<select>` "from settings, default `default_deck`",
but `GET/PUT /api/settings` is explicitly Epic 7 scope (SPEC §10), and building it
now would preempt that epic's own deliverable and blur epic boundaries.
`web/app/read/TokenPopover.tsx` hardcodes `DECKS = ["Korean"]` (matching section 4's
own default) with a `TODO(Epic 7)` comment, plus a fallback that adds an existing
term's deck to the option list if it's some other value (so editing a
hand-seeded/legacy term with a different deck doesn't silently blank the select).
Replace with real settings once Epic 7 builds that route.

## 2026-07-21 — Sentence extraction reimplemented client-side, mirroring paging.py
"Current sentence extracted around the tap point" (SPEC §7) needs to run against
`page.content` in the browser — there's no API round-trip for it. `web/lib/
sentence.ts`'s `extractSentence()` uses the same break-character class as `server/
paging.py` (`[.?!…]` or a newline) to find the previous/next sentence boundary
around a character index. Verified against a live server: for "그는 옷을 입고
나갔다. 날씨가 좋았다." tapping 입고 (offset 6) extracts exactly "그는 옷을 입고
나갔다." — the first sentence, correctly excluding the second.

## 2026-07-21 — Click-delegated tap/selection handling, not per-span handlers
`read/page.tsx` uses one `onClick` on the `<article>` container rather than a
handler per token `<span>` (~10-50+ spans per page). Inside it: check
`window.getSelection()` first — if non-empty, treat it as a phrase selection
(SPEC's "long-press drag" case) and use the raw selected text as the lemma; else
fall back to `e.target.closest('[data-token-index]')` to resolve which token (if
any) was tapped. This single delegated handler correctly disambiguates a plain tap
from a drag-selection without double-firing, since a plain click always collapses
any prior selection before the handler runs.

## 2026-07-21 — Dropped next/font/google (Geist) from the create-next-app default
The scaffold's `app/layout.tsx` used `next/font/google` to self-host Geist Sans/Mono,
which fetches font files from Google's CDN during `next build`. Replaced with the
system font stack (no font import at all) to keep the build free of an external
network dependency — relevant since this app is meant to build reliably on the
user's PC without assuming reliable internet at build time.

## 2026-07-21 — `npm run lint` is now part of the pre-commit check, not just `tsc`
`next build`'s TypeScript pass didn't catch a real bug: `app/read/page.tsx` called
`setState` synchronously inside a `useEffect` body for the "no book id in URL" case,
which `eslint-plugin-react-hooks`'s `react-hooks/set-state-in-effect` rule flags
(can cause cascading renders). Fixed by deriving that condition at render time
instead of storing it in the async `error` state meant for fetch failures. `npm run
build` alone would not have caught this — `npm run lint` must run too from Epic 4
on.

## 2026-07-21 — Reader route is `/read/?id=<bookId>`, not `/read/[bookId]`
SPEC §7 names the reader route `/read/[bookId]`. With `output: 'export'`, Next.js
requires every dynamic route segment to be enumerable at build time via
`generateStaticParams()` (confirmed against the bundled Next 16 docs —
`node_modules/next/dist/docs/.../static-exports.md` explicitly lists "Dynamic Routes
without `generateStaticParams()`" and "with `dynamicParams: true`" as **unsupported**
for static export). Book IDs are created at runtime after deployment and are
unbounded, so they can't be enumerated at build time. Used a single static `/read`
route instead, reading the book id from `?id=` via `useSearchParams()` (wrapped in a
`Suspense` boundary per Next's requirement for search params in prerendered routes).
FastAPI's static mount doesn't care about the query string, so this has no server-side
cost. `web/next.config.ts` also sets `trailingSlash: true`, since static export's
default output (`out/read.html`) isn't resolvable by Starlette's
`StaticFiles(html=True)` (which only auto-serves `index.html` for a *directory* path,
not `<name>.html` for a bare path) — `trailingSlash: true` makes export emit
`out/read/index.html` instead, which does resolve for `GET /read/`.

## 2026-07-21 — Bugs found during the Epic 4/5 manual visual/touch pass
The user did the overdue browser pass and hit three real issues, fixed same-day:
1. **`sqlite3.ProgrammingError` on the very first request after boot.** FastAPI runs
   sync generator dependencies (`db.get_db`) in a worker-thread pool via anyio, and
   the pool doesn't guarantee the thread that opens the connection is the same one
   that later closes it — `sqlite3.connect()` defaults to `check_same_thread=True`
   and refuses that. Fixed by passing `check_same_thread=False` in
   `db.get_connection()`; safe here because a given connection is still only ever
   touched by one logical request at a time, never concurrently from two threads.
2. **Saved phrase/sentence terms never highlighted and couldn't be "recovered"**
   (reselecting showed an empty popover, then Save 409'd because the term already
   existed). Root cause: `GET /api/books/{id}/pages/{n}` only returns terms whose
   lemma matches a *tokenizer-produced* lemma (`server/routes/books.py`), so a
   multi-word phrase's lemma — which never matches any single token — is invisible
   in `page.terms` even though it's in the `terms` table. The no-highlight half is
   correct per SPEC's literal per-token rule (matches the earlier 착용하다 decision
   above) and was left as-is. The no-recovery half was a real gap: `web/app/read/
   page.tsx`'s phrase-selection branch now falls back to `GET /api/terms?q=<text>`
   (added as `api.listTerms` in `lib/api.ts`) and filters for an exact lemma match
   when `page.terms` doesn't have the selection, so a saved phrase term now reopens
   pre-filled.
3. **Removed the "Translate sentence" button.** It worked (network tab confirmed a
   response), but wrote to a separate `sentenceTranslation` paragraph above the
   textarea instead of into the editable translation field, which read as broken
   and was redundant with "Translate" per the user's own call. Deleted the button,
   handler, and state from `TokenPopover.tsx`; the italic sentence-context line
   (used for the saved `sentence` field) stays.

## 2026-07-21 — Epic 6: bare-bones `/terms` stub instead of building Epic 7 early
SPEC §7's "Sync to Anki" button lives on the `/terms` page, but that page (filter
table, inline edit, delete) is explicit Epic 7 scope — building it now would blur
epic boundaries and duplicate work. `web/app/terms/page.tsx` is a minimal stub: a
heading, the Sync button, and the `{added, updated, failed}` result — nothing else.
Linked from the home page header. Epic 7 replaces this file's contents with the
real table; the Sync button/logic moves in as-is.

## 2026-07-21 — Anki sync: empty `deck` column falls back to Anki's "Default" deck
`terms.deck` defaults to `''` in the schema (SPEC §4), but AnkiConnect's `createDeck`/
`addNote` need an actual deck name. The current UI's deck `<select>` always has a
value (`TokenPopover.tsx`'s hardcoded `["Korean"]`), so `''` is only reachable for
hand-seeded/legacy terms. `routes/anki_sync.py` treats an empty deck as the literal
string `"Default"` (Anki's own built-in default deck) rather than erroring or
skipping the term.

## 2026-07-21 — Server port changed 8000 → 8002
Discovered while manually testing Epic 2/3: the user's Android app syncs content via
a Docker-based service already listening on `localhost:8000` on this machine (it was
polling `/sync/pull` in the background and its 404s showed up in our server's log
once our test uvicorn instance briefly occupied the port). korean-reader now uses
**8002** instead throughout the docs (SPEC.md, ARCHITECTURE.md, CLAUDE.md) — no app
code needed to change since the port was never hardcoded anywhere (only passed via
`uvicorn --port` on the command line, and will be passed to `web/next.config`'s dev
rewrite target once that's written in Epic 4).

## 2026-07-21 — Epic 8: Lute retired, on the user's explicit confirmation
The user confirmed they've fully switched to korean-reader and no longer use Lute
day-to-day, and explicitly chose to fully replace `start.ps1` (rather than keep a
separate `start-lute.ps1` fallback). Per SPEC §10 Epic 8's gating condition ("delete
`translate_svc/main.py`'s Lute-HTML role only after confirming the user has stopped
using Lute"), `translate_svc/main.py` is deleted. `%LOCALAPPDATA%\Lute3` (Lute's own
data) is explicitly out of scope — not touched, not this repo's to manage.

## 2026-07-21 — Epic 8: docs/launcher done, live cold-start verification deferred
The user asked to prepare for deployment (retire Lute, rewrite `start.ps1`/`README.md`,
add Tailscale docs) but explicitly not to "go live yet," and said they want to keep
developing afterward — so this isn't treated as the project's final epic in spirit,
just the ops chapter. SPEC §10's Epic 8 accept criterion ("fresh `start.ps1` run serves
the full app on :8002 from a cold start") was not executed in this session on that
basis — `start.ps1`'s build-staleness check and the `--host 0.0.0.0` uvicorn launch
were reasoned through and match the already-verified individual pieces (`npm run
build`, `uvicorn server.main:app --port 8002`) from prior epics' manual checks, but the
actual double-click-to-browser flow, the Windows Firewall prompt, and the Tailscale
phone connection are all still the user's to run when they're ready. See
`docs/STATUS.md`.

## 2026-07-21 — Warm "paper" palette via Tailwind v4 @theme + dark-mode variable override
Ad-hoc visual redesign (not tied to a SPEC epic — the user asked directly, after
trying Claude Design and deciding it wasn't the right tool for polishing an
already-working app; see the "not going live yet" Epic 8 entry above for the
session's broader arc). `web/app/globals.css` defines semantic color tokens
(`--color-paper`, `-surface`, `-ink`, `-muted`, `-border`, `-accent`, `-accent-ink`,
`-highlight`, `-danger`, `-danger-soft`) inside Tailwind v4's `@theme` block, which
auto-generates `bg-*`/`text-*`/`border-*` utilities from them. A single
`@media (prefers-color-scheme: dark)` block re-declares the same custom-property
names on `:root` with dark values. Because that block sits outside any `@layer`
(unlike Tailwind's own generated rules, which are layered), it wins the cascade
whenever the media query matches, regardless of source order — so every consumer
utility (`bg-paper`, `text-muted`, etc.) tracks the swap automatically. This let
almost every page in `web/app/` drop its old paired `dark:bg-zinc-950
dark:text-zinc-50`-style classes down to a single semantic class. Headings use
Tailwind's built-in `font-serif` utility (zero new fonts, no network dependency)
for a little "reading app" character; body/UI text stays on the default sans stack.
**User has confirmed the palette but still wants a fuller per-page UI makeover
later** — this redesign is a baseline, not a final pass.

## 2026-07-21 — Epic 9: difficulty counts every saved term as "known", all statuses
`difficulty.known_lemmas()` is `SELECT lemma FROM terms` with no status filter — a
`learning`, `known`, or `ignored` term all count toward coverage. Rationale: difficulty
is "how much of this text is *not new to me*." `learning`/`known` are words the user has
already met (whether or not mastered), and `ignored` words won't be studied, so counting
any of them as new would overstate difficulty. The alternative (only `known` counts)
would make coverage track *mastery* rather than *familiarity*, which is the wrong signal
for "should I pick up this text" — a text of words you're mid-learning isn't as hard as
one of words you've never seen. `new_per_page` (unknown-unique / reader-page-count) is
the headline cold-start metric since it's meaningful even from an empty known-set;
`coverage` is `None` (not 0) when a text has no resolvable lemmas, to keep "undefined"
distinct from "0% known".

## 2026-07-21 — Epic 9: additive schema changes via idempotent ALTER, not a rewrite
The three new `books` columns (`coverage`, `new_per_page`, `scored_at`) are applied by
`db._apply_migrations()`, called from `init_db` right after `executescript(SCHEMA)`.
SQLite has no `ADD COLUMN IF NOT EXISTS`, so it guards each `ALTER TABLE ... ADD COLUMN`
on a `PRAGMA table_info()` check. This upgrades an existing `reader.db` in place (the
user has real data) without a destructive recreate and without a migration framework
(overkill for a single-user app). `_ADDED_COLUMNS` is a plain `{table: {col: decl}}` map
so future additive columns (Epic 11's `topic`/`source_ref`/etc.) extend the same path.
Idempotent by construction — re-running `init_db` never double-adds (covered by
`test_migration_is_idempotent`).

## 2026-07-22 — Epic 11: `tags` as a JSON-encoded TEXT column, `topic` as plain TEXT
Single-user app, so a `book_tags` join table is overkill — same reasoning already
applied to `settings.decks`. `topic` stays a single plain string (one primary category:
gaming/fitness/news/literature/other, matching `docs/CONTENT_CATALOG.md` and the future
`feeds.topic` column) rather than JSON, since a book has one home shelf but can carry
several free-form tags. `tags` round-trips through `json.dumps`/`json.loads` in
`routes/books.py`, same pattern as `routes/settings.py`.

## 2026-07-22 — Epic 11: `source_ref` dedup via a partial UNIQUE index, not a `NOT NULL` column
`source_ref` (video id / feed guid) is `NULL` for every paste/txt book and only ever
set by Epic 12's importers / Epic 14's daily job. A plain `UNIQUE` column would still
work in SQLite (multiple `NULL`s never collide under `UNIQUE` there), but a partial
index (`CREATE UNIQUE INDEX ... WHERE source_ref IS NOT NULL`) makes that guarantee
explicit rather than relying on an easy-to-forget SQLite-specific `NULL` behavior, and
keeps the dedup rule visible next to `_apply_migrations` rather than buried in a column
declaration. `POST /api/books` catches the resulting `sqlite3.IntegrityError` and
returns 409, same shape as `terms.py`'s duplicate-lemma 409.

## 2026-07-22 — Epic 11: `feeds` table lands with no CRUD routes yet
Per the Cycle 2 plan, Epic 11 only needs the schema to exist so Epic 14's daily job and
a future settings page have somewhere to read/write; nothing in this epic populates or
edits it, so no `routes/feeds.py` was written — would be an unused, untestable
abstraction before Epic 14 exists. It's a brand-new table (`CREATE TABLE IF NOT EXISTS`
in `SCHEMA` directly), not an additive column, so it needed no `_apply_migrations` entry.

## 2026-07-22 — Epic 11: `PATCH /api/books/{id}` now returns the full book row
Previously reused `get_book()`'s reduced `{id,title,current_page,page_count}` shape
(matching what the reader page's pagination patch needed). Now that `PATCH` can change
`topic`/`tags`/`archived`/`read`, callers (the home page's Archive/Mark-read buttons)
need those fields back to update state without a second round trip, so `patch_book`
returns `_book_dict()` directly — the same full shape `POST`/`score` already return.
`GET /api/books/{id}` (used by the reader page, which only ever wants the reduced
shape) is unchanged. Checked the one other `patchBook` caller (`read/page.tsx`'s
current-page persistence) discards the response already, so this is a safe widening.

## 2026-07-22 — Epic 12: `trafilatura` for article extraction, not a hand-rolled BeautifulSoup heuristic
No existing code did HTML→article-text extraction (`import_tools` only covers
YouTube/PDF). Considered a lightweight BeautifulSoup heuristic (grab `<article>`/`<p>`
tags) vs. a dedicated extraction library. Chose `trafilatura`: it's specifically built
for exactly this (boilerplate/nav/ad stripping, main-content detection across
arbitrary site templates) and ships its own metadata extraction for a title, which a
hand-rolled heuristic would have to redo badly. Accepted the larger transitive
dependency tree (lxml, courlan, htmldate, justext, dateparser, babel, …) as the
tradeoff for not maintaining bespoke extraction logic across however many different
Korean news/blog templates the user ends up feeding it. Verified live against a real
URL (`https://www.yna.co.kr/`) — title + clean body text extracted correctly.

## 2026-07-22 — Epic 12: three different dedup-key shapes for one `source_ref` column
`source_ref` is a single nullable TEXT column (Epic 11), but the three importers have
no shared natural id, so each prefixes its own namespace into the same column rather
than adding per-source columns: `yt:<video_id>` (yt-dlp's own stable id, immune to URL
query-string variants), `article:<url>` (exact string match — accepted as a known gap;
a re-formatted URL to the same article won't dedupe, judged not worth a canonicalizer
for a personal app), `pdf:<sha256 of the uploaded bytes>` (PDFs have no natural id at
all; hashing the raw bytes means an identical re-upload always dedupes regardless of
filename/title typed at upload time). The `yt:`/`article:`/`pdf:` prefixes also mean
the three namespaces can never collide with each other under the one partial unique
index from Epic 11.

## 2026-07-22 — Epic 12: `yt_subs.fetch_subs` raises instead of `SystemExit`, gains a `video_id` return
The pre-existing CLI script used `raise SystemExit(...)` for the no-subtitles case,
which is fine for a script exiting the process but would crash the FastAPI worker if
called as a library. Changed to a proper `NoSubtitlesError(Exception)`; the CLI
`__main__` block now catches it and converts back to `SystemExit` itself, so
`python import_tools/yt_subs.py <url>` behaves identically from the command line.
`fetch_subs` also now returns the video id (`info["id"]`, already available from the
same `yt_dlp` call) as a third tuple element — needed for the `yt:<video_id>`
dedup key — so its return shape changed from `(title, text)` to
`(title, text, video_id)`; the CLI's unpacking was updated to match.

## 2026-07-22 — Epic 12: `pdf_text.extract()` accepts bytes directly, no temp file
The upload route receives the PDF as in-memory bytes from `UploadFile.read()`.
Rather than writing them to a temp file just so `extract()` could keep taking a
`Path` (extra disk I/O, Windows temp-file cleanup edge cases), `fitz.open()` already
supports `stream=<bytes>, filetype="pdf"` directly — so `extract()` now branches on
`isinstance(pdf_source, bytes)` and the CLI's `Path` usage is unchanged.

## 2026-07-22 — Epic 13: NIKL's graded word list, not the actual TOPIK exam vocab
`docs/CONTENT_CATALOG.md` named two candidates: the official NIIED TOPIK vocab lists
(graded 1–6) or 국립국어원(NIKL)'s "한국어 학습용 어휘 목록" (graded A/beginner,
B/intermediate, C/advanced). Went with NIKL's: it's hosted directly on korean.go.kr
with an explicit public-use statement ("이용자의 편의를 위해... 목록을 원하는 사람은
누구나 이용할 수 있도록... 공개"), whereas the actual TOPIK vocab list's licensing/
distribution terms weren't as cleanly verifiable in this pass. A pre-existing
third-party GitHub repo (`julienshim/combined_korean_vocabulary_list`) had already
combined both sources into a TSV, but its GitHub API metadata shows `license: null`
— no stated license on that specific compiled derivative — so it was used only to
confirm the two source lists existed and roughly what a combined schema could look
like, not as the actual data source; the real import goes straight to NIKL's own
download, not through that repo. 3 grades (not TOPIK's 6 levels) is coarser but
sufficient for score_text's binary "assume familiar" cold-start signal.

## 2026-07-22 — Epic 13: NIKL vocab list downloaded via a session-cookie'd request, not a plain URL
`https://www.korean.go.kr/front_eng/down/down_02V.do?etc_seq=70` (the page's own
"text file" download link) 403s directly — the site requires a session cookie
established by first loading the etcData detail page
(`front/etcData/etcDataView.do?mn_id=46&etc_seq=71`), whose HTML embeds the real,
one-time download URL under a *different* path prefix (`/common/download.do?
file_path=etcData&c_file_name=<uuid>_0.xls&o_file_name=...`). Fetched with `curl -c/-b`
carrying that cookie plus a browser `User-Agent` and the detail page as `Referer`;
without cookie+referer it 404s. Downloaded the `.xls` (Excel 97-2003 binary,
cp949-codepage internally — `xlrd` decodes it correctly despite how it displays in a
non-UTF-8 terminal) rather than the "text file" variant since the text download link
was the one that 403'd. This only matters if the list ever needs re-downloading; the
committed `server/data/vocab_levels.tsv` is what the app actually reads at runtime.

## 2026-07-22 — Epic 13: convert to a committed TSV at build time, not xlrd-at-runtime
Considered shipping the raw `.xls` and parsing it with `xlrd` on every `init_db` call.
Rejected: `xlrd` would become a permanent runtime dependency for a file that only
needs parsing once, the binary `.xls` doesn't diff cleanly in git, and homograph
dedup (가다01/가다02 -> 가다, keeping the easiest grade) has to happen somewhere
regardless. Instead ran the xlrd conversion once (locally, `xlrd` installed
transiently and then uninstalled — never added to `requirements.txt`), and committed
the clean output as `server/data/vocab_levels.tsv` (lemma/grade/rank, UTF-8, sorted by
lemma for readable diffs). `db.py`'s `_seed_vocab_levels()` just does `csv.DictReader`
over this file — stdlib only, no new runtime dependency.

## 2026-07-22 — Epic 13: cold-start fallback is grade-A-only, binary, threshold-gated at 50
Three judgment calls with no spec-mandated number, made together because they compose:
(1) **Grade A only, not a continuous weight across A/B/C** — a text's cold-start
coverage is "how much of this would a beginner already know," and NIKL's grade A is
specifically the beginner tier; partial credit for grade B added complexity (a weight
to justify) without a clear benefit for the coarse "does this text look hard" signal
`new_per_page`/`coverage` exist to give. (2) **Binary membership, not rank-weighted**
— the `rank` column is stored (per Epic 13's "tag lemmas with frequency rank" goal,
for potential future use) but unused by `score_text` itself; grade alone already
satisfies the acceptance criterion (rare text scores harder than common text) without
inventing a rank-to-familiarity curve. (3) **Threshold 50** — arbitrary but
conservative: low enough that a user who's saved a real, personal vocabulary
(anything approaching normal daily use) quickly falls back to pure personal coverage
(the "secondary to personal coverage" requirement from STATUS.md), high enough that a
handful of terms saved while just poking around during onboarding doesn't
prematurely disable the fallback before it's done any good. All three are easy to
revisit if real usage shows the fallback over- or under-shoots.

## 2026-07-23 — Epic 15 named after the already-planned Epic 14/15, not in place of them
The user had already planned Epic 14 (daily fetch job, capstone) and Epic 15 (UI
makeover + go-live) in `docs/STATUS.md`. This session's plan — a curation queue, a
general/public difficulty tag, and a source-type filter — was drafted independently and
initially wasn't sure where it fit; the plan's own footer even said "mark Epic 14 done."
Asked the user directly: this work becomes **Epic 15**, the old Epic 15 (UI makeover)
shifts to **Epic 16**, and the old Epic 14 (daily fetch job) entry stays in place but
gets a short amendment noting its scope is now much smaller (see its STATUS.md entry) —
rather than being silently rewritten, since the user might decide it's not needed at all
once `/queue`'s manual "Fetch new candidates" button exists.

## 2026-07-23 — Epic 15: `status` gets a CHECK constraint, unlike every prior additive column
Epics 9/11/13 all added columns via `_ADDED_COLUMNS`/`_apply_migrations` with no CHECK
(`coverage`, `topic`, `archived`, etc.) — incidental flags/caches where a bad value just
means bad data, not bad behavior. `status` is different: it's a central enum (`'library'|
'candidate'|'discarded'`) that `GET /api/books`'s default filter, the Queue page, and the
promote/discard flow all key off of — a typo'd value would silently break filtering
everywhere at once. Worth the deviation. Still applied through the same idempotent
`ALTER TABLE ... ADD COLUMN` path (the full declaration string, CHECK included, is just a
longer value in the same `{col: decl}` dict) — no new migration mechanism needed.

## 2026-07-23 — Epic 15: candidate lifecycle is a `books.status` value, not a separate table
A feed-fetched candidate needs full page content (to read/score it) and a cached
difficulty score (to judge it) before the user decides — i.e. it's structurally a book
already, not a lighter-weight preview record. Reusing `books` with a `status` column
means "promote" is a single `PATCH .../status=library`, not a copy across tables with a
new id; the reader, scorer, and every existing book route work on a candidate with zero
special-casing. The alternative (a `candidates` table) would have needed its own page-
storage, its own scoring path, and a real INSERT-into-books + DELETE-from-candidates
migration step at promote time for no real benefit at this single-user scale.

## 2026-07-23 — Epic 15: discard is a soft delete (`status='discarded'`), never a real DELETE
Rejected `DELETE /api/books/{id}` for the Queue's Discard button specifically because the
`source_ref` unique index (Epic 11) is what stops the same feed item from being re-fetched
and re-created on every subsequent `POST /api/feeds/fetch` run — a hard delete would free
up that `source_ref` and the exact item the user already said no to would reappear next
fetch. `status='discarded'` keeps the row (and its `source_ref`) around forever, at the
cost of a permanently-growing `books` table — an acceptable tradeoff for a single-user app
where "discarded" items are a small fraction of total volume. `DELETE /api/books/{id}`
still exists for a genuine hard-delete need (e.g. a future "empty discarded" action), just
not wired to Discard.

## 2026-07-23 — Epic 15: general/public difficulty is a separate function, never blended with personal coverage
`score_general_difficulty(text, frequency)` takes no `known` set at all — it answers "how
hard is this for a typical learner" using only the `vocab_levels` grade distribution,
while `score_text`'s `coverage` answers "how hard is this for *me*". Epic 13's cold-start
fallback already blends frequency-grade data into personal coverage when the user's own
vocabulary is thin, which could look similar at a glance — but that blend is a *temporary,
threshold-gated stand-in* for personal coverage during onboarding, whereas this is a
*permanent, independent* second number shown side by side, useful even after the user has
thousands of saved terms (a text can be "80% covered by what I personally know" and still
be "hard for a typical learner" if it's full of book-specific proper nouns, or vice versa).
Keeping them as two separate functions/fields (`coverage` vs `general_coverage`) rather
than one blended score means the two numbers can never silently contaminate each other's
meaning as usage evolves — verified directly:
`test_general_difficulty_is_independent_of_personal_known_set` saves a personal term and
confirms `general_coverage`/`general_level` don't move while `coverage` does.

## 2026-07-23 — Epic 15: general-difficulty weights (A=1.0/B=0.5/C=0.15/unlisted=0) and 0.75/0.45 bands
Judgment calls, flagged here as tunable (same spirit as Epic 13's threshold-50 note):
**grade C gets a small nonzero floor (0.15), not 0** — a text tagged "advanced" in NIKL's
scheme is often still partly loanwords/technical terms a learner half-recognizes, so
treating it identically to a totally unlisted lemma felt too harsh. **Unlisted lemmas get
0**, the most conservative choice, since an unrecognized word (proper noun, slang, typo,
a word simply missing from a 5.5k-entry list) is *more* likely to trip up a learner than
a word NIKL bothered to grade at all, not less. **Bands recalibrated to 0.75/0.45**
(lower than `score_text`'s 0.95/0.85): a weighted average across every unique lemma in a
real text — including its inevitable minority of unlisted/rare words — rarely climbs into
the high-90s even for genuinely easy text, so reusing the personal-coverage bands verbatim
would have mislabeled almost everything "hard". Verified this matches intuition on the two
real reference sentences from Epic 13: the all-common STORY scored 1.0/"easy", the mixed/
mostly-unlisted RARE_STORY scored 0.358/"hard" (see STATUS.md's Epic 15 entry for the live
`vocab_levels`-backed numbers, not hand-built test dicts). All four numbers are easy to
retune once real candidate text (from the actual feeds) has been scored and eyeballed.

## 2026-07-23 — Epic 15: `GET /api/books` defaults `?status=` to `"library"`, judged a safe widening
Before this epic, `list_books` had no concept of `status` and returned every row. Now that
candidates/discarded rows exist, returning everything by default would mean a fresh
`POST /api/feeds/fetch` run immediately clutters the home page with un-vetted candidates —
exactly what Epic 15 exists to prevent. Defaulting the filter to `'library'` when the
query param is omitted keeps the home page's existing behavior *for every book that
existed before this epic* (all default to `status='library'` per the column's own
`DEFAULT`), while giving `/queue` an explicit `?status=candidate` to see the rest. Checked
every existing `test_books.py`/`test_difficulty.py`/`test_imports.py` book-creation call
site: all go through `insert_book`/`BookCreate`, both of which default `status="library"`,
so nothing currently visible becomes hidden — confirmed by reading all three files, not
just reasoning about it.

## 2026-07-23 — Epic 16: stats/reading-time tracking deliberately un-backlogged
SPEC §227's backlog explicitly listed "stats/reading-time tracking" as out-of-scope, do
not build. Epic 16 reverses that at the user's direct request: they want a stats screen for
accountability (stay honest about reading) and to show off progress ("instagrammable"),
plus two specific asks — new words per book (watch the curve flatten) and new words per
page. The §227 line is amended to point here. The original exclusion was about not gold-
plating the core reading tool; now that the tool is complete, a stats layer is a
deliberate, wanted addition, not scope creep.

## 2026-07-23 — Epic 16: term provenance is two nullable columns, forward-only
`terms.source_book_id`/`source_page` (added via the same `_ADDED_COLUMNS` path as Epics
9/11/15) record where a word was *first* saved — a term is one global row per lemma, so
the origin is unambiguous (you saved it once). Nullable and no FK: terms saved outside the
reader (e.g. `/terms`) have no origin, and a later book delete just leaves a harmless
dangling id (the stats join is an inner join, so orphaned ids simply drop out). Forward-
only — the handful of pre-Epic-16 test terms stay NULL, which is fine since real reading
starts at go-live. This is what makes "new words per book" a count of terms actually
learned *from* that book, not a re-derivation from the difficulty scorer's coverage.

## 2026-07-23 — Epic 16: reading-log dedup via PRIMARY KEY + 5s dwell gate
Two safeguards the user asked for. **No double-count:** `page_reads` is keyed
`PRIMARY KEY(book_id, page_no)` and writes with `INSERT OR IGNORE`, so the first genuine
read of a page inserts a row (stamped `read_at`) and every later revisit — e.g. re-checking
a word on a page read yesterday — is a silent no-op. "Pages read" is therefore *distinct
pages ever read*, each counting once on the day it was first read. **Dwell gate:** the
reader client only pings `POST /api/reads` after the page has been visible for
`READ_DWELL_MS = 5000`, cancelled if the tab is hidden — so flicking past a page in under
5s never counts. Streak = the union of days a word was saved OR a page was first read; pure
re-reading (no new page, no new word) does not extend the streak, matching the user's
"shouldn't count" intent. Both the 5s window and the union rule are tunable.

## 2026-07-23 — Epic 16: page size is a setting; difficulty stays pinned to the paging default
`settings.page_size` (default 650 chars, ~one phone screen at the reader's
text-lg/leading-loose) is passed to `split_pages` at import time and on a library-wide
re-pagination when the setting changes. **Difficulty scoring is deliberately NOT coupled to
it:** `difficulty.score_text` keeps calling `split_pages(text)` with its own 1500-char
default as a fixed reference, so a book's `new_per_page` means the same thing regardless of
how the user has set their reading page size — otherwise every score would silently shift
when the setting changed. Re-pagination reconstructs each book's original text by joining
its stored page slices (lossless — `split_pages` slices are contiguous), re-splits,
preserves reading position by character offset, and **clears that book's `page_reads`
rows** (page_no boundaries moved, so old read marks no longer map — accepted, since re-
pagination is deliberate and rare, and there's near-zero read history pre-go-live).

## 2026-07-23 — Epic 14: the curated feed roster (content selection over automation)
The "curated list of content" the user dreaded. Sources were **selected by the assistant
to the user's stated tastes** (they don't consume this content themselves, so "go with the
popular ones that fit"): male-presenter, idea-exposition/science-focused essayists over
variety/lifestyle/interview content. Final roster (15 feeds, see docs/CONTENT_CATALOG.md
for names + channel IDs): gaming (Inven, Ruliweb RSS + G식백과, 김실장 YouTube), ideas
(슈카월드, 충코의 철학, 셜록현준, 최준영 지구본연구소), science (리뷰엉이), fitness
(김명섭의 헬스교실), tech (조코딩 YouTube + 요즘IT RSS), news/long-form (ㅍㅍㅅㅅ,
슬로우뉴스, 뉴스페퍼민트 RSS). **Every feed was verified live this session** — RSS via the
app's own no-UA `fetch_feed_xml` (slownews 403s *with* a browser UA but works without one,
which is exactly how the app fetches; ppss lives at the CMS `/rss/allArticle.xml` path),
YouTube channel IDs resolved via yt-dlp and confirmed against each channel's Atom feed.
Dropped in review: 김지윤 지식Play (user cut), 1분과학 (dead ~1yr), 과학드림 (biology/low
cadence), 피지컬갤러리·핏블리 (variety/mixed-gender), 씨리얼 (documentary, no host),
운동하는 물리치료사 자반 (too clinical), 얄팍한 코딩사전 (user cut), 디스이즈게임 (RSS
hard-403s every path — Inven/Ruliweb already cover gaming). Shipped as seeds (db._SEED_FEEDS,
guarded per-URL by _seed_feeds), not a migration — a growing hand-editable roster.

## 2026-07-23 — Epic 14: YouTube-channel fetch support (channel feed → transcript)
Epic 15's fetcher only handled `rss` (article feeds) and skipped `youtube`. Since the
curated roster is mostly YouTube essayists, the fetch job would have been inert without
this. `server.feeds.parse_youtube_feed` parses a channel's Atom feed
(youtube.com/feeds/videos.xml?channel_id=UC…, ~15 latest, `<yt:videoId>` per entry);
`routes/feeds._process_youtube` dedupes each video on `source_ref="yt:<video_id>"` **before**
fetching, then pulls the Korean transcript via the existing `import_tools.yt_subs.fetch_subs`
(yt-dlp) and inserts a `status='candidate'` book scored like any other. Decisions:
(1) reuses the **same `yt:<video_id>` source_ref shape as Epic 12's manual YouTube import**,
so a video imported by hand and via feed collapse to one book. (2) A video with **no Korean
subtitles is `skipped_no_subs`, not `failed`** — it's an expected outcome, not an error, and
shouldn't read as a broken feed. (3) `YOUTUBE_MAX_PER_FETCH = 5` caps new videos processed
per channel per run — each transcript is a yt-dlp round-trip, so an uncapped first run over
9 channels could stall the interactive "Fetch new candidates" button for minutes; later runs
pick up the rest. All three are tunable. Verified live (network-only, no DB): 조코딩's feed →
real 37k-char transcript end-to-end.

## 2026-07-23 — Epic 14: feeds CRUD + /feeds page (retouch the roster without code)
The user wanted to "easily retouch the content list to swap something later." Added
GET/POST/PATCH/DELETE `/api/feeds` and a `/feeds` management page (add / inline-edit /
enable-disable toggle / delete), so the roster is user-editable at runtime — swapping a
channel or turning a noisy source off is a few taps, not a re-seed. No UNIQUE constraint on
`url_or_channel_id` (single-user, UI-curated — a duplicate is the user's call to make, and
the fetch job dedupes on `books.source_ref` regardless). The topic vocabulary grew to
gaming/ideas/science/tech/fitness/news/literature/other (shared `web/lib/topics.ts`), used
by the home filter, add-book modal, and feeds editor.

## 2026-07-23 — Epic 14: Queue title-translate button; Task Scheduler timing deferred
Folded in a per-row **"Translate" button on the Queue** (calls `POST /api/translate` on the
candidate's title) so an unfamiliar auto-fetched item can be judged at a glance before
promote/discard — the user flagged that judging content they can't read is otherwise hard.
Candidate **category is already handled**: each fetched item inherits its feed's `topic`
(+ the feed name as a tag), shown on the Queue row. **Deferred to a later Task Scheduler
session** (the user's call): the actual scheduled timer that pings `POST /api/feeds/fetch`,
and the policy for new-content cadence / retention/archival of stale candidates. The manual
"Fetch new candidates" button on /queue covers the workflow until then.

## 2026-07-23 — EPUB import: ebooklib + stdlib HTML-strip, byte-hash dedup
Added a fifth importer (`POST /api/import/epub`, source `epub`) mirroring the PDF path
exactly: multipart upload → in-memory bytes → `import_tools/epub_text.py:extract(bytes)`
→ shared `insert_book` with `source_ref="epub:<sha256 of bytes>"` (same byte-hash
rationale as PDF — EPUBs have no natural id, an identical re-upload always dedupes).
**Library choice:** `ebooklib` (already had `lxml` transitively via trafilatura, so the
only genuinely new package) to walk the OPF spine in reading order, plus a small stdlib
`HTMLParser` subclass to strip each XHTML document to text rather than pulling in
BeautifulSoup — the extraction we need (drop script/style, insert newlines at block
boundaries, collapse whitespace) is small enough to own. **Spine order over
declaration order:** iterate `book.spine` and resolve each idref to its document so
chapters come out in reading order, falling back to `get_items_of_type(ITEM_DOCUMENT)`
only if a book declares no spine. **Empty-text 502:** unlike the PDF route, the EPUB
route explicitly returns `502 {"error": "No extractable text in this EPUB."}` when the
strip yields nothing — a DRM'd or purely image-based EPUB parses without raising but has
nothing to read, and a silently-empty book is worse than a clear error. **Title:** taken
from the typed field or the filename stem (same as PDF), not the EPUB's embedded `DC:title`
metadata — kept the `extract()` boundary returning a plain `str` so the route tests can
mock it exactly like `extract_pdf`; using embedded metadata is an easy future enhancement
if the filename-stem default proves annoying.

## 2026-07-23 — Epic 17: retention reuses status='discarded', no new enum value
The user considered a distinct "expired" status but chose to keep candidate auto-expiry
indistinguishable from a manual discard: both flip `books.status` to `'discarded'`, so the
existing permanent `source_ref` block (never re-fetched) applies identically either way —
no schema/CHECK-constraint change, no new branch in any code that already switches on
`status`. The tradeoff (can't tell "aged out" from "actively rejected" in stats) is
deliberately deferred to Epic 19, which is free to add a `discard_reason` column later
without touching this epic's code again.

## 2026-07-23 — Epic 17: expiry piggybacks on every /api/feeds/fetch call, no separate cron
Considered a second Task Scheduler entry dedicated to expiry so its cadence could be tuned
independently of the fetch interval. Rejected: the expiry check is a single indexed
`UPDATE ... WHERE status='candidate' AND created <= cutoff`, cheap and idempotent, so
running it on every fetch call (scheduled or manual, whole-roster or single-feed retry)
costs nothing extra — and a second scheduled entry is a second thing that can silently fail
with no user-visible symptom, for a feature the first entry already covers for free.

## 2026-07-23 — Epic 17: last_fetch_attempt is a settings row, not a fetch_log table
A single nullable `settings` key (`last_fetch_attempt`, JSON-encoded string like every
other settings value) rather than a new append-only log table — the requirement is "when
did we last try," not a history of every run (scripts/fetch_feeds.log already covers
after-the-fact debugging of individual runs). Deliberately excluded from `SettingsPut` so
a `PUT /api/settings` body can never clobber it — pydantic silently drops unknown fields,
so sending it back is harmless, it just never writes. Stamped via SQLite's own
`CURRENT_TIMESTAMP` (not Python's clock) to match the string format every other
TIMESTAMP-ish column in this app already uses (`books.created`, `feeds.last_fetched`).

## 2026-07-23 — Epic 17: "Library" replaces "book(s)" as the umbrella word, copy-only
The user found "book" overloaded — used for both "your whole reading list" and "an actual
long-form book" (PDF/EPUB import). Resolved as a **UI copy pass only**: nav links, the
add-content modal, and stats headings now say "Library"/"item(s)"; a small "Book" badge
was added next to `pdf`/`epub`-sourced rows on `/` to reserve that specific word. The
`books` table, `source` column values, every API field name, and every TS type/identifier
(`Book`, `book_id`, `NewWordsPerBook`, etc.) are unchanged — renaming those would be a much
bigger, purely-cosmetic migration for zero user-facing benefit beyond what the copy pass
already delivers.

## 2026-07-23 — Epic 18: source-type chips reuse the existing palette, no new hues
Considered per-source arbitrary Tailwind colors (red for YouTube, blue for articles,
etc.), rejected in favor of the existing warm "paper" theme tokens (`accent`/`border`/
`muted`) — the palette was deliberately kept small and cohesive (see the Epic 16-era
DECISIONS entry on the Tailwind redesign), and only two source types reach the Queue
today. `web/lib/chips.tsx` stays a one-file lookup table, easy to extend with a new
hue if a third source type genuinely needs its own color later.

## 2026-07-23 — Epic 18: word_count computed for every source, not just text ones
`insert_book()` derives `word_count` from `text.split()` unconditionally rather than
only for `article`/`pdf`/`epub` — simpler (one code path, no source-type branching)
and harmless for `yt` (a transcript's word count is still a real, useful number,
`formatLength()` just prefers `duration_seconds` when both are present).

## 2026-07-23 — Epic 18: "Shortest first" sort uses a 250-wpm heuristic, never shown
Ranking a short article against a 2-hour video transcript needs one common unit.
`estimatedMinutes()` (`web/lib/length.ts`) converts both to a rough "minutes to
consume" number using a standard reading-speed constant — but only to order the list;
`formatLength()` always displays the *exact* word count or *exact* duration, never the
estimate, so the heuristic's imprecision never reaches the user as a stated fact.

## 2026-07-23 — Epic 19: kept discard_reason as its own column, per the spec's recommendation
SPEC §10 flagged this as a judgment call: lump auto-expiry and manual discard under
plain `status='discarded'`, or add `discard_reason` to tell them apart. Kept the
column — a pile of `expired` candidates in one topic (nobody looked, cadence/volume
problem) reads completely differently from a pile of `user`-discarded ones (looked,
rejected, taste/relevance problem), and that distinction is the entire point of a
"what's NOT being promoted" stats section; collapsing it would make half the feature
unable to answer its own question. Nullable, no `CHECK` (unlike `status`) — it's
informational, not a lifecycle gate, and pre-Epic-19 discards (and the
`test_fetch_feeds_skips_scraper_feed_type`-era rows with no `feed_id` at all) simply
have it NULL. Two write sites only: `routes/books.py`'s manual `PATCH
status='discarded'` sets `'user'`; `routes/feeds.py`'s `_expire_stale_candidates`
(Epic 17's auto-expiry `UPDATE`) sets `'expired'` in the same statement — no third
place ever writes it.

## 2026-07-23 — Epic 19: feed_id is a soft reference, no FK, mirrors terms.source_book_id
`books.feed_id` replaces the old `tags=[feed["name"]]` join-back-to-a-feed convention
(fragile across feed renames — Epic 14/15's `_insert_and_score` used to stash the
feed's *name* as a tag) with a stable id, but deliberately without a foreign key: a
deleted feed (`DELETE /api/feeds/{id}`) must never cascade-delete or orphan-block the
books it produced, since those books' reading/curation history is worth keeping even
after the subscription itself is gone. `GET /api/stats`'s curation breakdown handles a
now-missing feed by `LEFT JOIN`-ing and falling back to `"(deleted feed #<id>)"` rather
than dropping the row. Manual imports (`routes/imports.py`'s four importers) and
paste/txt (`routes/books.py`'s `create_book`) never set it, which is also exactly the
condition the curation query uses to exclude non-automated content
(`WHERE feed_id IS NOT NULL`) — no separate "is this feed-sourced" flag needed.

## 2026-07-23 — Epic 20: term "forms" (aliases) as a normalized table doing double duty
The reported bug: the user hand-edited a term's **lemma** into `승인 / 승인서` to keep the
derived word 승인서 visible on the Anki card, which silently broke highlighting — matching
is exact `token.lemma == terms key` equality and `승인 / 승인서` is no tokenizer lemma. Fix:
a term can carry extra **forms** (aliases). Three choices worth recording:
- **Normalized `term_forms(term_id, form)` table, not a JSON `forms` column on `terms`.**
  Matching in `books.get_page` stays a set-membership `WHERE form IN (page_lemmas)` join
  (the same shape as the existing lemma match), instead of loading every term's JSON to
  test membership in Python. `ON DELETE CASCADE` + the always-on FK pragma means deleting
  a term drops its forms; plain `CREATE TABLE IF NOT EXISTS` in `SCHEMA` (like
  `pages`/`page_reads`), no migration bookkeeping.
- **One `forms` list serves both highlighting and the Anki card** (the user's explicit
  choice over two separate lists). Each form both lights up in the reader *and* renders on
  the card's Korean face (`_render_front` → `lemma / form1 / form2`). `lemma` stays the one
  clean dictionary form so the tokenizer/`known_lemmas` logic is untouched.
- **`get_page` now returns `lemma` + `forms` per matched term, and keys the map by the
  form string too** (direct-lemma match wins on collision). Carrying the parent `lemma`
  lets the reader popover show 승인 when a 승인서 token is tapped; a forms change is a
  dirty trigger so the card front re-syncs. Deferred to Epic 21 (no Claude, per the user):
  interactive dictionary click-to-add, krdict example sentences, and a custom two-way Anki
  note type with examples confined to each card's answer side.

## 2026-07-23 — Epic 21: dictionary click-to-add, krdict examples, custom two-way note type
Phase B of the term-forms plan (`term-forms-plan`). Hard user
constraint carried through: **no Claude API** anywhere — krdict + DeepL + manual only.
Four choices worth recording:
- **krdict examples come from a second `view` call, not the search response.** The
  `search` API's `<sense>` carries glosses but no example sentences; examples live under
  `word_info/sense_info/example_info/example`, only returned by the `view` API keyed on
  an item's `<target_code>`. So `krdict.lookup()` now does 1 search + up to N `view`
  calls (N = `max_entries`, raised 3→5 so more derived headwords surface for click-to-add),
  each `view` best-effort (returns `[]` on any failure — no key, network, bad XML — so a
  dictionary lookup never breaks over examples). Deduped and capped at 5 per entry.
- **Examples stored as a JSON `examples` column on `terms`, not a normalized table.**
  Unlike `term_forms` (matched against page tokens in `get_page`, so it must be a
  set-membership join), examples are **display-only** — they only ever render on the Anki
  card back. A JSON list column is simpler; `routes/terms.py` folds it into the same
  generic UPDATE + `_DIRTY_TRIGGER_FIELDS` dirty check as the plain text columns (the
  value is compared as its stored JSON string).
- **Custom two-way note type, existing `Basic` notes preserved not migrated.** New terms
  sync onto `"Korean Reader 2-way"` (fields Korean/English/Examples; two templates, both
  keeping `Examples` on the back only — the anti-spoiler guarantee, asserted in tests).
  A new `anki_model` column records which model a synced term lives in: notes synced
  before Epic 21 have it NULL and keep the stock Front/Back update path, so their SRS
  scheduling history is never disturbed — the sync loop branches on `anki_model`, no
  re-creation, no `notesInfo` round-trip needed. `ensure_model()` is create-once
  (guarded on `modelNames`), called best-effort each sync like `createDeck`.
- **Phrase selections get a translate-only popover.** A multi-word span has no single
  dictionary lemma or card-worthy forms, so `read/page.tsx` flags `isPhrase` (selection
  contains whitespace) and `TokenPopover` hides the dictionary / forms / examples UI for
  it — matching the user's words-vs-phrases distinction. Clicking a dict headword adds it
  to `forms`; clicking a sense appends its English gloss to the translation; clicking an
  example chip attaches it to the card's examples.

## 2026-07-24 — Reader pagination switched from char count to estimated row count
Ad hoc user request (not a numbered epic), three small asks in one session; this is the
substantial one. The complaint: `settings.page_size` (Epic 16, char-budget) made pages look
wildly inconsistent depending on how newline-dense the text was — a page of subtitle-style
short lines or dialogue racked up far more on-screen rows than a page of one dense paragraph
at the same char count, since char count says nothing about line-wrap behavior.
- **New `paging.split_pages_by_rows(text, max_rows, chars_per_row)`, `split_pages` (char-based)
  left untouched.** `difficulty.score_text`/`score_general_difficulty` still call `split_pages(text)`
  with its own fixed 1500-char default as a page-size-independent scoring reference (the Epic 16
  rule) — that reference must not drift just because the reader's own pagination changed, so it
  was left as a separate function entirely rather than folding rows into `split_pages` itself.
- **`estimate_rows(s, chars_per_row)` is a pure heuristic, not a DOM measurement:** every `\n`
  forces a row, and each line between newlines wraps every `chars_per_row` characters (ceil
  division, blank line = 1 row). No client-side measurement needed — pagination stays fully
  precomputed server-side (at import and on a settings change), so per-page reading load stays
  exactly as cheap as before (one page's content + tokenize, independent of book length).
  `chars_per_row` is deliberately a user-editable setting (not hardcoded) since real wrap width
  depends on the device/font — the user tunes it once they're actually looking at their phone.
- **`settings.page_size` replaced outright by `page_rows` (default 22) + `chars_per_row`
  (default 32)**, not kept alongside it — there's no use for a char-budget reader setting once
  rows exist, and keeping both would mean two independent "page size" concepts to reconcile.
  Old `page_size` rows left in an existing `settings` table are simply inert extra keys (the
  settings table is a merge-over-defaults k/v store, not a migrated column), harmless.
- **Performance: `split_pages_by_rows` walks the sorted breakpoint list with a single forward
  cursor across the whole call**, instead of `split_pages`'s original pattern of rescanning the
  full breakpoint list from the start on every page. This was specifically to address the user's
  stated worry about lag/jitter repaginating a very long (1000+ page) book on a settings change —
  total breakpoint-list work is now linear in text length rather than closer to quadratic.
- Same session, two smaller UI asks: a source link (`↗`) on Library rows (Queue already had
  one) — placed in the row's action-button strip, not inside the row's own `<Link>` wrapper,
  since nesting an `<a>` inside a Next `Link`'s anchor is invalid HTML; and topic/source filter
  `<select>`s on `/queue` matching `/`'s existing ones (the API already accepted `?topic=`/
  `?source=` on `GET /api/books`, just wasn't wired into the Queue page's UI).

## 2026-07-24 — Epic 22: `term_back_items.group_key` is a stable id, not a live lemma join
The popover's Front/Back card builder needs to know which "group" (the lemma, or a specific
extra form) each Back chip belongs to. The tempting shortcut — join on the term's current
`lemma` text — breaks the moment the lemma is hand-corrected (a routine action: SPEC's whole
premise is that the tokenizer's lemma guess is sometimes wrong and the user has final say). If
the lemma's own back items were keyed by its literal text, editing the lemma would silently
orphan them. Instead `group_key` is `''` for the lemma's own group, a fixed sentinel
independent of whatever the lemma field currently says, and a `term_forms.form` string for
every other group (forms themselves are add/delete-only, never renamed in place, so keying by
their text is safe). This mirrors the same reasoning Epic 20 already applied to `term_forms`
matching by string rather than by a live foreign key into a mutable field.

## 2026-07-24 — Epic 22: the old `examples` column is superseded, not dropped
The structured card builder's `term_back_items.korean_def` (plus the reading `sentence` and
free-typed `notes`) now supplies everything that goes into the Anki `Examples` field for any
term that uses it — the old flat `examples` JSON column (Epic 21's krdict-collocation list) has
no role in that path. It's left in the schema untouched rather than dropped, per the project's
additive-only migration convention (`_ADDED_COLUMNS`, no destructive `ALTER TABLE`), and it
still matters for genuinely legacy terms: `routes/anki_sync.py` renders from it whenever a term
has zero `term_back_items` rows, so a term nobody has opened in the new popover keeps syncing
exactly as it did before this epic. Also folded into this epic: the user's assumption that the
Anki field itself needed renaming from "Examples" to "Notes" turned out to be a false alarm
(checked against a live Anki install) — the field really is called "Examples," so `server/
anki.py`/`ensure_model()` needed no changes at all, only what gets rendered into it.

## 2026-07-24 — Queue text purge is source-gated, not status-gated
Auto-expiry (Epic 17) and manual Discard both flip `books.status` to `'discarded'` for any
source — but the new text-reclaiming purge only runs `DELETE FROM pages` when
`source IN ('article', 'yt')`. In practice every Queue candidate is already one of those two
(the feed fetcher is the only thing that ever creates `status='candidate'` rows, and it only
ever uses those two sources), so the gate is currently redundant with the status check alone.
It's kept explicit anyway as a hard guarantee: if a paste/pdf/epub/txt book is ever manually
discarded through the same `PATCH .../status=discarded` path, its text must never be deleted —
the user was explicit that those sources are kept indefinitely regardless of status. Gating on
source directly (rather than reasoning "candidates are always article/yt so it's fine") means
that guarantee holds even if a future change ever lets other sources reach `candidate`.

## 2026-07-24 — `color-scheme` over per-component dark classes for native form controls
A native `<select>`'s open dropdown list is drawn by the browser/OS, not by author CSS in most
engines — setting `background-color`/`color` (or Tailwind's `bg-transparent`) on the closed
`<select>` box has no effect on that popup. The app's dark theme is pure `prefers-color-scheme`
media-query-driven (no `dark:` utility classes, no JS toggle), so the popup was defaulting to
light chrome regardless of the page's dark palette — unreadable white-background/light-text.
Fix is the CSS-standard one: `color-scheme: light` / `color-scheme: dark` on `:root`, mirroring
the same `prefers-color-scheme` branch the rest of the palette already uses, which tells the
browser which native widget rendering to use. Chosen over hunting down and restyling every
`<select>` call site individually — it's one global rule, can't miss a spot, and is the
documented fix for exactly this class of bug.

## 2026-07-24 — Tokenizer: strip edge symbols + merge XSN compound-noun suffixes
Two parsing fixes prompted by 어린 왕자 p2 (`〈자연계의 진짜 이야기〉…`):
1. **Leading/trailing symbol morphemes are stripped per eojeol.** A word led by a
   bracket/quote (`〈자연계의`) previously had the symbol as its *first* morpheme, which
   matched no word rule → the whole eojeol produced no token → no clickable span and no
   highlight (the reported "clicking does nothing, saved term won't highlight" bug). The
   token's offset span now covers just the word, so highlights no longer include the
   surrounding punctuation. Internal symbols (mid-word `?` in `이야기?라고`) are untouched.
2. **Noun heads absorb trailing derivational suffixes (XSN) into one compound lemma**
   (`자연계의 → 자연계`, `가능성 → 가능성`, `형이상학적 → 형이상학적`) — *except* the plural
   `들`, which stays dropped so `사람들이 → 사람` (SPEC §6, difficulty scoring). Before this,
   kiwi's split (`자연`+`계`) meant a hand-saved compound like `자연계` never auto-highlighted.
   Trade-off accepted with the user: `coverage`/`general_coverage` shift slightly on the next
   re-score, and a term previously saved as a bare head noun may stop auto-highlighting its
   compound occurrences (recoverable via the term's forms/aliases). Separately-saved terms
   stay independent — saving `자연` highlights `자연`, not `자연계`, and vice versa.

Also corrected the one page's stored text where extraction mis-scanned the closing CJK
bracket `〉` (U+3009) as `?` — data, not a parser issue; reimport would reproduce it (EPUB
dedup hashes the same bytes) and would cost the book's reading progress + page-read history.

## 2026-07-27 — Epic 24 (stage 1): reader pagination moves to the client

**Problem.** Reader pages were split server-side by `split_pages_by_rows` using one global
`chars_per_row: 32` estimate. The server can't know a device's viewport, so the estimate was
wrong on every screen and wrong by *different factors* — web content width ~480px fits ~27
Korean chars per line, a phone's ~358px fits ~20. The same page 7 rendered **11 lines on web,
14 on mobile**, and page length also wandered between pages (the estimate is only wrong for
long lines; a page of short dialogue lines estimates correctly). Not fixable by tuning: one
shared `pages` table plus `current_page`/`page_reads` keyed to global page numbers cannot
represent two devices needing different boundaries.

**Decision.** The browser paginates, via CSS multi-column:
`height: {N}lh; column-width: {viewport}px; column-gap: 0; column-fill: auto`. The `lh` unit
is one line-height, so a column breaks after exactly N *rendered* lines — measured after
wrapping, on any device, with no estimate and no measurement loop. Lines-per-page is a
**per-device** localStorage value (`readerLines`, default 15), not a server setting.

**Consequences, accepted with the user:**
- Page boundaries and page counts now differ per device. Position is a **character offset**
  (`books.current_offset`, backfilled once from `current_page`), so switching devices lands
  on the same sentence; only the numbering differs.
- The reader footer shows **percentage, not page numbers** — derived from the offset, so it
  reads identically everywhere. This was the deciding reason to keep the divergence invisible.
- `pages` is demoted to a **storage substrate**: its rows are contiguous lossless slices that
  `_book_text` rejoins. No content migration was needed, which kept the blast radius small.
- New `GET /api/books/{id}/text?offset=&window=` serves a sentence-aligned slice (20k default,
  50k cap). Windowed rather than whole-book because the long YT transcripts reach 104k chars;
  measured, one 20k window is 4.6k tokens / ~330 ms, and 어린 왕자 (45k) walks in 3 fetches.

**Two things found while planning, worth recording:**
1. **`TokenPopover` was never at risk.** It's a `fixed inset-0` full-screen overlay (bottom
   sheet on mobile, centred on desktop) rendered as a *sibling* of `<article>`, so it neither
   anchors to the token nor sits inside the column container. Columns are scrolled with
   `scrollLeft`, not `translateX`, so the "transform makes a containing block for `position:
   fixed`" hazard cannot arise even if it later moves inside.
2. **Korean was breaking mid-word — a pre-existing bug, not caused by this epic.** There was
   no `word-break` rule anywhere in `web/`, so the article inherited `word-break: normal`,
   under which browsers may break between any two Hangul syllables (`성공` -> `성` / `공`).
   Tolerable at a line break, bad at a *column* break where the halves land on separate
   screens. Fixed with `word-break: keep-all` + `overflow-wrap: break-word`. Note this fix was
   *incompatible* with the old design — `keep-all` yields a more ragged right edge, i.e. more
   rows than `chars_per_row` predicts — and is free under browser pagination.

**Deliberately unchanged:** `new_per_page` difficulty scoring still uses the fixed 1500-char
`split_pages`, independent of reader pagination (Epic 16 entry). Read logging keeps the
`page_reads` table for now but is keyed to a **1500-char bucket** rather than a rendered page
— the same unit `new_per_page` uses, so "N new words per page" and "N pages read" finally
refer to the same page, and the bucket is identical on every device.

**Stage 2 (not yet done):** delete `page_rows`, `chars_per_row`, `estimate_rows`,
`split_pages_by_rows`, `repaginate_all` and `current_page`; replace `page_reads` with
`read_days (book_id, day)`. The pages-read *counts* are being dropped as unhelpful, but
`stats.py` builds `active_days` from `set(words_by_day) | set(pages_by_day)`, so deleting the
table outright would silently make the **streak words-only** — a day spent reading without
saving a word would break it. `read_days` exists purely to keep that honest.

## 2026-07-27 — Epic 24 (stage 2): the cleanup

Deletes everything stage 1 made dead, and re-keys the reading log. Nothing user-visible
changes except the two stats labels below.

**Deleted:** `paging.estimate_rows`, `paging.split_pages_by_rows`,
`settings.repaginate_all`, `settings.get_page_rows`, `settings.get_chars_per_row`, the
`page_rows` / `chars_per_row` settings, and `books.current_page`. `_insert_book` now chunks
storage with plain `split_pages`. `PUT /api/settings` no longer re-paginates anything, so
it's a plain write.

**Two migration details worth remembering:**

1. **Stored settings outlive their defaults.** `_read` returns `{**DEFAULTS, **stored}`, so
   removing a key from `DEFAULTS` is *not* enough — a row written before the change keeps
   surfacing in `GET /api/settings` forever. Caught on a dry run against a copy of the live
   DB, where `page_rows: 12` (written 2026-07-27) was still being served after the code that
   defined it was gone. The migration now deletes `page_size`, `page_rows` and
   `chars_per_row` rows outright. Any future settings removal needs the same treatment.
2. **Ordering in `_apply_migrations` matters** for a DB upgrading straight from pre-Epic-24:
   add `current_offset`, backfill it *from* `current_page`, and only then drop
   `current_page`. Guarded so re-running is a no-op (verified by a test that runs it twice).

**`page_reads` → `read_days (book_id, day)`.** The pages-read counts were dropped as
unhelpful (user's call), but the table could not simply be deleted: `stats.py` builds
`active_days` from `set(words_by_day) | set(pages_by_day)`, so removing it would have made
the streak **words-only** — a day spent reading a book you mostly understand, saving
nothing, would break it. Keyed by day rather than page because page numbers are per-device
since stage 1 and wouldn't compose across a phone and a laptop.

**Existing history was preserved, not discarded** — the migration folds every distinct
(book, local day) from `page_reads` into `read_days`, using `date(read_at, 'localtime')`,
the same bucketing `stats.py` already applied. Verified on a copy of the live DB: streak
stayed at 2, and all reading positions were untouched.

**Stats field renames** (`/api/stats`): `totals.pages_week` → `totals.days_read_week`,
`activity[].pages` → `activity[].read` (books read that day), `new_words_per_book[].pages_read`
→ `.days_read`. The UI's "N pages" hint became "read N days", and the per-book chart tooltip
dropped its `new_words/pages_read` ratio, which no longer had a meaningful denominator.

**Deliberately kept:** `GET /api/books/{id}/pages/{n}`. Unused by the reader now, but it's a
coherent read API and the scoring/import tests exercise it.

## 2026-08-18 — Subtitle import: a format-agnostic file importer, not a Netflix client

**Ask:** import Netflix episodes (BoJack Horseman) as readable Korean text.

**What was built instead:** `POST /api/import/subtitles`, which takes *subtitle files* in
any of five formats and knows nothing about where they came from. Netflix publishes no
subtitle export, and the only way to get one out of the player is against their terms — so a
Netflix-specific client was never on the table. It would also have been the wrong shape even
if it were: it breaks the first time the player changes, and it only ever serves one source.
A file importer serves Netflix, Disney+, a DVD rip, a fansub, or a `.smi` from 2009 with the
same code, which is the same reasoning the PDF and EPUB importers already embody — the app
takes a file, the user decides where files come from.

**One parser, five formats, via a common `Cue`.** `.srt`, `.vtt`, `.smi`, `.ass/.ssa` and
`.ttml/.dfxp` all normalize to `Cue(start_ms, end_ms, text)` before a single cleanup path
runs. This is what makes the format count cheap: the cleanup, the duplicate collapsing, the
duration and the "did we get any text" check are written once. SRT and WebVTT share a parser
outright — the dialect differences (index lines, cue identifiers, trailing cue settings,
`,` vs `.` in timestamps) are all absorbed by one timestamp regex and a "read until blank
line" loop, so neither dialect needs to be identified.

**Format is sniffed from content, extension only as fallback.** Misnamed subtitle files are
routine — a `.srt` that is actually WebVTT is common enough to be worth handling, and it
costs nothing here because they parse identically anyway.

**Encoding is sniffed, and CP949 is in the list.** Korean `.smi` files are overwhelmingly
CP949, and the failure mode matters: latin-1 would *succeed* and import silent mojibake,
where a bad decode should either be caught or fail loudly. Order is utf-8-sig → utf-8 →
cp949 → latin-1.

**A cue's internal line breaks are display wrapping, so they collapse to a space.** Subtitles
are broken to fit the screen, not the grammar. Keeping those breaks would hand the tokenizer
and the sentence-aware pager fragments of sentences. Breaks *between* cues are kept — one
cue per line, matching what `yt_subs.clean_vtt` already produced for YouTube.

**Batch, not one-file-per-request.** The whole point is dropping a season in at once; 24
sequential round trips would each need their own error handling in the UI. Consequences:
the route always returns 201 with a per-file `{imported, skipped, failed}` summary, because
partial success is the *normal* outcome (a re-dropped season is expected to be mostly
duplicates) and no single status code describes it. Files import in filename order so an
episode-numbered season lands in the Library in episode order. A malformed file is recorded
in `failed` and the rest of the batch continues.

**`title` only overrides for a single file.** A batch title would be identical across every
episode, which is worse than useless in a Library list, so a batch always titles per
filename — with the trailing language tag (`.ko`, `.kor`, `.ko-KR`) stripped, since it would
otherwise appear in the title of every single episode ever imported.

**Duration counts every cue, including dropped ones.** Text-less cues (music-note-only,
stray punctuation) are dropped from the text but still count toward `duration_seconds` — a
closing music cue is real screen time, and the field describes the episode, not the
transcript. Caught by a test, having originally been written the other way. Seconds are
rounded half-up with integer arithmetic rather than `round()`, whose banker's rounding
reported an 8.5-second file as 8.

**Tests run the real parser, not a mock at the module boundary.** Every other importer is
mocked there because it does network I/O; subtitle parsing is pure local string work, so
end-to-end costs nothing offline and is what actually proves the route.

## 2026-08-18 — SubStation tag stripping is shared cleanup, not an `.ass` concern

The first real subtitle import (a Netflix-sourced `.srt`) came in with `{\an8}` position
tags on 28 lines. The parser stripped `{...}` only inside `parse_ass`, on the assumption
that SubStation markup arrives in SubStation files — but converters routinely emit `.srt`
and `.vtt` carrying the tags they failed to translate, and that is the common case, not an
exotic one.

So `{\...}` blocks, the legacy `{y:i}` spelling, and the `\N` / `\n` / `\h` escapes are now
removed in `_clean_cue_text`, which every format goes through. The shared pattern only
strips brace groups that are *demonstrably* markup — an override block always opens with a
backslash — so a brace in real dialogue survives; `parse_ass` keeps its broader "any `{...}`
is markup" rule, which is true inside a Dialogue line and lets it drop `{comment}` blocks
too.

The one already-imported episode was repaired in place with the same regexes rather than
re-imported: re-importing would have collided with its own `source_ref` digest, and the book
was unread (`current_offset` 0), so rewriting the two affected pages shifted nothing.

## 2026-08-18 — Subtitle text: recover the structure the file *does* carry

Reading the first imported episode raised the obvious complaint: a subtitle track is an
undifferentiated wall of one-line utterances with no indication of who is speaking. Surveying
the real file (a Netflix `.srt` rip, 519 cues) settled what is actually available:

**Speaker names are simply not in a plain track, and that is normal.** SubRip and SAMI have
no speaker field at all; ASS/SSA has a Name column that fansubs sometimes fill and rips leave
empty; WebVTT has a real `<v Speaker>` voice tag and TTML has `ttm:agent`, both of which
streaming services author around rather than with. The one place names reliably appear is an
SDH/CC track, where the Korean convention is a parenthetical `(이름)` before the line — a
different file to download, not something a parser can recover. This file had zero of any of
them: no italics, no font tags, no parentheses, no music notes.

*Correction, same day:* the sentence above originally asserted that a Korean SDH track carries
`(이름)` speaker labels. That was written from recollection, not checked, and the user could
not source such a track. What holds is the definition — SDH exists precisely to identify
speakers and sound cues — not the claim that a Korean one is available for a given title.
Korean SDH is authored far less consistently than English SDH. Treat the parenthetical form
as unverified until an actual file confirms it.

**What it did carry, and we were destroying: the dash convention.** When two people speak
inside one cue, each line is dash-prefixed. Cue-internal newlines were being collapsed to a
space wholesale — correct for display wrapping, which is the reason the rule exists — so
`- 안녕하세요` / `- 반가워요` arrived as one line reading as a single person saying both. 63 of
this episode's lines were affected. A dash now opens a new line; every other break still
folds. Matched as dash + space or dash + letter, so `-5도` on a wrapped line stays put.

**Silence is structure, so a gap becomes a paragraph break.** The timings were being used
only for the duration stat, but they say where the scenes are: within a conversation cues
follow each other in under a tenth of a second (this file's median gap is 84 ms), while the
tail is real — 31 gaps over 2 s in 25 minutes. Two seconds of silence now emits a blank line,
which the reader already renders as a paragraph (`whitespace-pre-wrap`). The gap is measured
from the last cue that *produced text*, not the last cue, so it works identically whether the
file leaves a hole in its timeline (SRT/VTT) or fills it with a text-less clear cue (SAMI,
where every cue runs up against the next and a hole is impossible).

Two existing fixtures straddled the 2 s threshold and started emitting a paragraph break.
Their timings were nudged rather than their expectations rewritten: those tests are about
CP949 decoding and TTML tick times, and paragraphing now has its own two tests.

**`{\an8}` stays stripped rather than becoming a marker.** It is tempting to read
top-positioning as "on-screen text, not dialogue", but it only means the line was moved to
avoid covering something burned into the frame — in this episode it marks a TV interview that
*is* dialogue. Not a reliable signal, so it remains markup to discard.

The already-imported episode was rebuilt from the source file rather than patched, since both
changes alter line structure. It was still unread (`current_offset` 0), so no offset remap was
needed; the rebuilt pages round-trip identically through the `/text` concatenation.

## 2026-09-02 — Epic 25: hanja Front template settled live, against the real note type

The spec left the starter card template as an illustrative placeholder ("Card templates are
deliberately undecided... the user shapes the cards in Anki desktop later"), with an example
Front of just `{{Korean}}`. Testing live against the user's actual Anki (they had it open
mid-session) surfaced the real requirement immediately: the whole point of storing Hanja is
to tell homographs apart (제일 祭日 "day of ancestral rite" vs 제일 第一 "the most"), so hiding
it behind a flip defeats the feature — you can't test "what does 제일 mean" without already
knowing which 제일. Final Front is `{{Korean}}<br>{{Hanja}}` (Hanja on its own line below,
not inline/parenthesized — user correction after the first attempt), Back is English +
KoreanDef only. Because `ensure_hanja_model()` is create-once (guarded on `modelNames`), the
already-created live model had to be patched in place via `updateModelTemplates` — code and
the user's real Anki were re-verified to match afterward. `docs/SPEC.md` §Epic 25 was updated
to record this as the actual starter template, not just an example.

## 2026-09-02 — Epic 25 same-day fix: hanja lost on save, deck filter blind to hanja_deck

First live use of "Add word" surfaced two bugs. `reader.db` showed the smoking gun directly:
a saved term with `hanja=''` that had synced as a plain `Korean Reader 2-way` note instead of
`Korean Reader Hanja` — the create-time branch in `routes/anki_sync.py` picks the model on
`if row["hanja"]:`, so a blank Hanja field doesn't error, it silently downgrades the note
type. Root cause: `TokenPopover.addDictHeadword` (click the dictionary headword) was the only
path that copied krdict's `origin` into the Hanja field; clicking one of its definitions
underneath — the more natural action when you just want a translation — called
`addDictSense`, which never touched `hanja`. Fixed by also setting `hanja` from `entry.origin`
on a definition click. Separately, added a save-time guard specific to `hanjaMode` (the "Add
word" entry point only, not the reading-flow popover): an empty Hanja field now blocks save
with an inline error, so a word krdict has no `origin` for can't repeat this silently.

Second bug: `/terms`' deck filter dropdown only read `settings.decks` (the plain user-edited
list, default `["Korean"]"`) — `hanja_deck` is a separate setting and was never merged in, so
한자어 could never appear as a filter option no matter how many words landed there. Fixed by
unioning `hanja_deck` into the filter's option set, same as `TokenPopover`'s own `deckOptions`
already did for the save-target select.

The one stuck term (근본, wrong model) was deleted from the app DB; its stray Anki note was
left for the user to remove by hand — this app has no note-delete path to Anki, deliberately
(sync only ever adds/updates).

## 2026-09-09 — Epic 26: one lemma, many hanja — why the term row stayed unique

Sino-Korean homographs share a 한글 lemma (시장 = 市場 market *and* 市長 mayor), and Epic 25
stored exactly one `hanja` string per term against a `UNIQUE` lemma, so the second sense was
refused with a 409 that the popover rendered as a dead red error.

Two shapes were on the table. **Rejected:** relax the constraint to `UNIQUE(lemma, hanja)`,
one term row and one Anki note per sense. It reads clean but costs three things — SQLite
cannot drop a column-level `UNIQUE` (it is an implicit autoindex), so it needs a full table
rebuild of the live `terms` table; `books._terms_for_lemmas` keys the reader's highlight map
*by lemma*, so two rows sharing one would need an arbitrary tie-break; and Anki dedups on a
note type's first field, so a second 시장 note needs `allowDuplicate`, giving up the guard
that stops real accidental duplicates.

**Chosen:** one row and one note per lemma, holding an ordered list of senses. It sidesteps
all three, and it means appending a sense to a word that already synced *updates* that note
instead of adding one, so its SRS scheduling history survives — which matters more here than
per-sense scheduling, since the two senses of a homograph are exactly the pair you want to
be tested on together.

Storage followed the `terms.examples` precedent (Epic 21): `hanja` became a JSON list in the
same column, a value-level backfill (`'第一'` → `["第一"]`), no new table and no rebuild. The
meanings needed no new structure at all — `term_back_items.group_key` already groups Back
chips by front entry, so on a hanja term the group *is* the hanja spelling. That let the Anki
renderer reuse `_label_items` unchanged: the sense list runs through `_render_korean` for the
Hanja field, and the English labels come out numbered to match (`1. 市場 / 2. 市長` against
`1. market / 2. mayor`). The one thing generalized was `_front_entries`, whose entries now
carry their own `group` rather than `_group_key` hardcoding index 0 → `''`.

The migration also moves each converted term's lemma-group chips into its hanja's group, so
an Epic 25 term arrives in the new shape with its meanings already attached to its sense; a
chip whose group names no sense is folded into the first sense at render time, so nothing can
silently drop off a card. Verified on a copy of the live `reader.db`: 38 hanja terms
converted, chips regrouped, second pass a no-op.

**UX decision (user's framing):** a collision should not be a denial. The popover now asks
"is this saved?" on the same Enter that fires the dictionary lookup, via a new exact-lemma
endpoint (`GET /api/terms/by-lemma` — the list endpoint's `q` is a LIKE across three columns
and cannot answer it), and on a hit folds that term in, banners it, and relabels its primary
button "Append to <lemma>". The 409 path stays as a fallback for a cold Save and lands in the
identical state, so both routes end at the same button. Merging is client-side by design: the
popover already holds both halves, so an append is a plain PATCH and needed no merge endpoint.

## 2026-10-02 — Epic 27: the hanja study loop is a skill over a tested module, not a site feature

The user's daily loop (a new character in Anki, then Gemini for analysis, namu.wiki to check
the name, then one-at-a-time entry on `/terms`) pulled them out of the Anki run. The costly
part is judgment: how the character is formed, which words are used in conversation vs. news
vs. not at all. That is an LLM conversation, so it became the `/hanja` skill
(`.claude/skills/hanja/SKILL.md`). Everything deterministic went into `server/hanja_study.py`
behind a thin JSON CLI (`scripts/hanja_study.py`), so nothing depends on the model following
steps: dataset lookup, candidate filtering, definition trimming, and the create-or-append
save. A `/terms` batch panel was considered and deferred until the skill has run on a few
characters; it would call the same module.

**krdict first.** Candidates come from krdict's origin search, so every word is real and
carries a verified `origin`. The pick-then-verify order the user described would let an
LLM-invented word reach the verify step; inverting it removes that failure. Words krdict lacks
are saved on request as `manual` and reported unverified, with a per-character 훈음
breakdown so the user can check the pieces against the meaning.

**Top 3 per usage category, not a difficulty filter.** krdict's 초/중급/고급 is learner
difficulty and says nothing about what is worth learning (see `hanja/DECISIONS.md`). The
skill assigns words to everyday and news/official by judgment, up to 3 each (fewer when a
category is thin, so junk is never promoted to fill it), ranked within a category by
measured signals: a substring count over the user's own books, then NIKL rank. krdict grade
stays a displayed column. Reveal-style words (여행 = 旅行) arrive through the everyday tier.
The corpus count is the check on the judgment: on the first run, 경선 appeared 51 times in the
user's books and 경매 once, against a tier order made without that data.

**Modifier derivatives dropped by rule, never silently.** 하다/되다/적/률/화/자/장/력/심/성/
사/국/의식/품/번 words are removed only when their stem is also in the pool (so 경매 stays,
경쟁력 goes), and the dropped list is always shown so any can be asked back. This follows
the user's preference for a short list without modifiers, small exceptions allowed.

**The user's `Hanja::*` Anki decks are read-only to this tooling.** The user stated it in
session: those decks stay as they are and every edit, name changes included, is theirs.
The module therefore has no write path to them: `_anki()` refuses any action outside
`findNotes`/`findCards`/`notesInfo`/`cardsInfo`, and a test asserts it. A card whose name
disagrees with the dataset, or whose Formation is empty, is reported and left alone. The
app's own `한자어` deck and `Korean Reader Hanja` note type are a separate thing, written
through the normal sync.

**Dataset.** `hanja/hanja_grade_dataset.csv` (official 어문회 급수, from
github.com/rycont/hanja-grade-dataset, 5,978 characters, missing 率 and 椄) was copied to
`server/data/hanja_grade.csv` rather than imported from `hanja/`, so a live tool does not
depend on the abandoned exploration folder. Unlike the old build scripts it carries no variant
table (奬/獎, 絕/絶, 姊/姉); a character the dataset lacks falls back to the namu.wiki
배정한자 page, named as the source.

**Hardening pass (Epic 27).** Checked: the save path never overwrites (`save_word` creates,
appends a sense, or reports `exists`; a repeat is a no-op, tested); a first run needs no DB
migration; Anki unreachable degrades to `null`, tested. Found: one hardening miss of my own.
While checking the CLI I chained a real `save` into a command meant as a look, which appended
a bogus 景氣 sense (gloss "x") to the live 경기 term. It had no Anki note yet, so nothing
synced; I restored the term to its single 競技 sense by PATCH and added `save --dry-run`,
which the skill now names for any test of `save`. Not checked: the corpus count is a plain
substring count (경기 also matches 경기도), so it ranks but does not measure.

**Known data left as-is.** The 416 existing hanja terms include ~10 with repeated meanings
(성격 "character; character"), 8 with a Korean suffix in the hanja field (明白하다) and some
`A/B` variant spellings; `trim_gloss` and `clean_origin` prevent new ones, a cleanup of the
existing rows was not done.

## 2026-10-02 — Epic 27 follow-up: a reading-saved word found via its hanja is converted in place

All 128 reading-saved terms are synced two-way notes in the `Korean` deck. Finding one again
through its hanja hit a gap: the popover and `save_word` appended hanja to it, but the sync
chooses the card layout from the existing note's `anki_model`, so the hanja was stored and
never shown. The user wanted the reading card gone and the hanja card kept.

**Convert in place, not delete and recreate.** `terms.lemma` is unique and the reader
highlights words through the saved term, so deleting the row would un-highlight the word in
the books and drop its source and sentence. `POST /api/terms/{id}/convert-to-hanja` instead
rewrites the same row (deck, hanja, Back chips, `status = learning`) and clears
`anki_note_id`/`anki_model`, so the next sync adds a fresh Hanja-model note. `DELETE` was left
as it was; it never touched Anki.

**The old Anki note is left alone (the user's call).** It sits in the `Korean` deck with its
review history and "doesn't hurt"; the response and the CLI name its id so it is easy to find.
The user also chose to keep the book sentence and examples, so `_render_hanja` now folds the
sentence into KoreanDef (it passed an empty one before, correct only while every hanja term
was an on-demand save). The krdict `examples` stay stored but are not rendered on the Hanja
card.

**Explicit, previewable.** `save` writes nothing for a reading-saved word until `--convert`,
reporting `reading_term` first so the skill asks. `char` returns `in_db.from_reading` rather
than a truthy string; the old shape made the skill skip exactly these words. `save
--dry-run` now reads the live term and reports `created`/`appended`/`exists`/`converted`.
`status` is forced to `learning` on convert, since a `known` term is never selected for sync
and the user converting it means they want the card; the prior status is returned.

**Not checked live.** The running server predates the endpoint, so `--convert` needs a
restart from the tray. Verified by tests and by `--dry-run` against `자연계`.

## 2026-10-02 — Epic 27: krdict outages fail loudly, and one gloss line keeps every sense

krdict timed out for the rest of a session, and `krdict.lookup` swallows every exception, so
the CLI reported "krdict has no 구조". An outage reads as a missing word, and `char` would
have returned an empty candidate list that looks like a character with no words. The CLI now
probes krdict when an entry or the whole result is missing and says it is unreachable; a
save in that state writes nothing, and the skill is told not to fall back to `--manual`,
since that would store the word without krdict's Korean definition. `lookup` itself keeps
swallowing errors, as the reader's tooltip depends on that.

The user's rule for a correct hanja is to keep every krdict sense, collapsed into one line of
concatenated meanings. `save --all-senses` does that and lifts `trim_gloss`'s cap of 3 (which
`save_word` takes as `gloss_cap`), still deduplicating repeats; the Korean definitions are
joined with " / ". The default stays capped for one-sense saves.

Not exercised live: `--all-senses` was only tested offline and by dry-run, the outage began
before it could save the first words with it.

## 2026-10-02 — krdict flood: /hanja locked until its request logic is reworked

The "outage" above was not an outage. krdict loaded fine from the user's phone on mobile data
and not from this PC, so the PC's IP was blocked for excess requests. Cause: one `char` run
sends up to 7 origin queries (`search_by_origin` length buckets) plus one `krdict.lookup` per
kept candidate for homographs (`hanja_study.search`), with no delay, no cache and no stop on
failure. A common character means 50 to 100+ requests in seconds, and the session repeated
runs while testing and retrying during the "outage". Block duration is undocumented.

The user paused the skill and asked for a hard failsafe that forces the request logic to be
touched before it runs again. `server/hanja_study.py` has `KRDICT_LOCKED = True`: the CLI exits
on every command and `search`/`homographs` raise before any request; a test pins this. It is a
code constant, not a flag or setting, so unlocking takes a deliberate commit. The skill file
and `CLAUDE.md` tell Claude not to run `/hanja` while locked, nor to flip the lock itself
without being asked to do the rework.

Before unlocking, at minimum: cache krdict responses in SQLite (one fetch per character/word,
ever), look up homographs only for picked words or throttle them, and abort the run on the
first failed request. Better option discussed: import krdict's full dictionary download
(사전 내려받기) into SQLite and make the origin search local, leaving the live API as a
fallback. `/api/dict` (one lookup per tap in the reader) was left unlocked: low volume, and
the reader depends on it.

## 2026-10-06 — A deck change in the popover now reaches Anki

The user moved reading-saved words (풍경, 세월, 망원경, ...) to `한자어` in the popover and
added their hanja; Anki never changed. The dirty-sync path only rewrote fields on the existing
note: it never moved cards between decks and kept the 2-way note type, so the hanja was stored
but never shown. `convert-to-hanja` (2026-10-02) did this right but only the `/hanja` CLI calls
it; the page had no way to reach it.

**The sync now repairs the state instead of waiting for a button.** Every sync, a `learning`
term in the hanja deck with hanja, whose note is not a Hanja-model note, gets its sync state
cleared and is re-added as a Hanja note, same outcome as `convert-to-hanja`. This also catches
terms already "converted" this way before the fix, with no migration. A term with hanja that
stays in another deck (자연계 in `Korean`) keeps its 2-way note: the deck move is the signal.
The old 2-way note is left alone, as on 2026-10-02.

**Plain deck changes move the cards.** A dirty term's note cards are moved to its deck with
`changeDeck`, skipping cards already in that deck or one of its subdecks so the user's own
subdeck organisation in Anki survives.

**Live audit before the fix (759 synced terms):** 세월, 망원경, 풍경 in `한자어` in the DB but a
2-way note in `Korean`; 사정, 정성, 교훈 in `한자어` with their 2-way note missing from Anki
(deleted there); 자연계 has hanja but is in `Korean`, left as is.

Tests now point `ANKICONNECT_URL` at a dead port (autouse fixture) because Anki is usually open
on this machine and an unmocked call would have edited the real collection.

## 2026-10-06 — The /hanja lock above was dropped before it was committed

The user called the lock an overreaction and removed it; `KRDICT_LOCKED`, its test and the
lock notes in `CLAUDE.md`, the skill and STATUS were never committed. The entry above stays
for its cause analysis, which still holds: the request logic is unchanged (no cache, no
throttle, no stop on failure), so a run on a common character can flood krdict again. The
rework listed there is still the fix.

## 2026-10-07 — Epic 28: visual redesign (indigo, Noto Sans KR, metro progress)

The user found the UI "default". The warm-paper palette (cream, brown, rust accent) is
the look most generated interfaces fall back on, and the rest was stock Tailwind
(system font, pill buttons, tiny all-caps labels). Three directions were mocked up with
real reader content in a private artifact: Indigo (쪽빛), Celadon (청자) and Seoul Metro
(지하철). The user picked Indigo's palette, structure and word card, and took two pieces
from Metro: full-line-height highlights and progress as subway stations (one stop per
10%, rounded to the nearest stop). Full spec in SPEC Epic 28.

**Font: Noto Sans KR over a serif.** The user asked which is easier on the eyes. For a
learner reading on a phone, a gothic face: serif (바탕/명조) thin strokes and brush ends
make similar jamo harder to tell apart, worst in dark mode. Noto Sans KR shares its
Hangul with Pretendard, the de facto Korean UI face, and is on Google Fonts.

**`next/font/google` is back, reversing the Epic 4 deviation.** Epic 4 removed it to
keep the build off the network. The Korean font changes the trade-off: Google's CSS
splits Noto Sans KR into ~120 unicode-range slices, and next/font self-hosts all of
them, so a phone over Tailscale downloads only the slices a page uses (a few hundred KB)
instead of a multi-MB file. Serving stays fully local; only `next build` needs network,
and only when the font isn't in `.next/cache`. Vendoring a single woff2 with
`next/font/local` was the alternative, rejected for that download size.

**The reader highlight uses vertical padding on the inline span.** Padding on an inline
element paints the full line box without changing layout, so the CSS-column page breaks
measured in Epic 24 are unaffected. No horizontal padding for the same reason.

**Library actions moved from a side column to a row under the meta.** The side column
existed so Archive wasn't hit by accident (Epic 24 follow-up); a row of small text
buttons below the progress bar and score keeps that distance from the title.

Found while checking the result, not fixed (pre-existing): the reader's term summaries
(`GET /api/books/{id}/text` → `terms`) carry no `hanja`, so tapping a hanja term in the
reader (풍경, 風景) shows neither its hanja nor its sense-grouped meaning chips.

## 2026-10-07 — Epic 28 follow-up: Library back to cards, sheets for its forms

Reviewed on the phone the same day. The ruled-list Library from the mockup looked
cluttered at the top (title row, a filter row, a sort row) and its items left uneven
gaps (bar, % line, an empty score row, an action row). The user pointed at the Queue as
the organized one, so the Library now uses the Queue's card layout. This reverses the
"ruled lists, not cards" line in SPEC Epic 28 for the Library only.

**Item actions went into a "⋯" menu.** Four text actions plus a Start/Continue button
don't fit one row at phone width, and the menu keeps Archive a deliberate two-tap action,
which is what the old side column (Epic 24 follow-up) was protecting.

**Topic is chips in the sheets, still a select in the filters.** The topic list is short
and fixed, so chips show every option with one tap where a form is filled in; in the
filter panel a select stays compact. No behavior change: same fields, same API calls.

## 2026-10-07 — Reader term summaries now carry `hanja`

The follow-up found during Epic 28: `_terms_for_lemmas` (the `terms` map of
`GET /api/books/{id}/text` and `/pages/{n}`) never selected `terms.hanja`, though the
frontend's `TermSummary` type declared it. Tapping a hanja term in the reader (풍경 風景)
opened the popover as a plain word: no hanja, and its Back chips (grouped under the
hanja spelling since Epic 26) had no row to show in. Nothing was lost on save, since the
popover only sends `hanja` when it shows it and resends the back_items it was given.

The summary now includes the full ordered `hanja` list, for lemma and form matches alike
(one shared `_term_summary` builder replaces the two copied dict literals). Several senses
needed no new design: the list is the Epic 26 data model, and the popover already draws
one row per sense with that sense's meanings, which is the same view `/terms` shows.


## 2026-10-07 — Hardening pass after Epic 28

Checked `scripts/server.log` (10,647 lines, 1.0 MB, appended since go-live), the running
server after the tray restart, and today's changes. No tracebacks and no 500s in the log.
Found, none fixed (all noise or slow growth, no failures):

- **`server.log` never rotates.** `tray_app.py` opens it in append mode on every start.
  About 1 MB in 2.5 months, so no pressure yet; a size check at tray start would bound it.
- **926 × 404 on `GET /api/terms/by-lemma`.** By design (404 means "not saved yet", the
  popover's normal case on a new word), but it is 58% of all 404s and buries real ones.
  Returning 200 with `null` would make the log readable.
- **~660 × 404 on `/<route>/__next.<route>.__PAGE__.txt`.** The Next client router
  prefetches RSC payloads that this static export (`trailingSlash: true`) doesn't serve
  under those names, so client-side navigation falls back to a full page load. Harmless
  today; worth a look if navigation feels slow, and it may explain why the browser kept
  showing stale pages after a rebuild during Epic 28.
- **Epic 28 font:** `next/font/google` fetches Noto Sans KR at build time, unpinned to a
  font revision (Google serves the current one). Accepted in the Epic 28 entry; a clean
  build without network fails.

## 2026-10-13: AnkiConnect URL is 127.0.0.1, not localhost

Hanja deck syncs were slow. Measured: each AnkiConnect call took ~2.1s via `localhost` and
~0.03s via `127.0.0.1` (Windows tries IPv6 `::1` first, AnkiConnect listens on IPv4 only, and
the refused connect is retried before falling back). Sync is one call per new note and four per
edited note, so this dominated. Switched `server/anki.py`, `server/hanja_study.py` and
`hanja/anki_levels.py`. Batching via AnkiConnect `multi` left as a possible follow-up.

## 2026-10-14 — Epic 29: hanja candidates are local; krdict only for picked words

The 2026-10-02 flood analysis still held, so the user asked to keep krdict out of candidate
generation entirely and use it only for words chosen for Anki. Importing krdict's own
dictionary download was dropped: its license terms couldn't be confirmed from here, and the
user preferred not to copy it.

- **Word list: libhangul `hanja.txt`** (the IME hangul→hanja table, BSD per its header),
  pinned to commit `717409c`, trimmed and gzipped. It has correct hanja and good coverage
  (266 entries for 競) but no frequency, so ranking stays on corpus count and NIKL grade,
  checked by Claude's judgment. Both measures belong to the hangul, so a common homograph
  inflates them (경영 競泳 c76 is 經營); the skills say so.
- **The list is a gate, not only a menu.** A cap on the `rare` list cut real words (志望,
  鬪志, 敎師) and no local signal orders them, so words Claude knows are allowed once
  `check` finds the exact hangul+hanja pair. Nothing unchecked reaches the output.
- **Official names from `hanja_grade.csv`, not namu.wiki or `hanja.txt`.** On today's 20
  characters the dataset matched namu.wiki on 19 exactly (祭 lacks the minor readings 좨/채);
  `hanja.txt`'s character glosses disagreed on 6 (想 係 律 際 常 布), being general
  dictionary readings rather than the 한국어문회 representative 훈음. The user trusts the most
  official list, so namu.wiki is only a fallback for characters missing from the dataset.
- **krdict client: cache + 30 min pause, no throttle.** With candidates local, the only
  callers are `defs` (one lookup per pick, reused by `save`) and the reader's tap lookup, so
  a throttle buys little. The pause trips on any failure, including one `view` call, so a
  single timeout also pauses reader lookups for 30 min; accepted as the price of never
  retrying into a block. Responses are cached with no expiry (the dictionary barely changes).
- **`/hanja-today`** is a separate skill from `/hanja`: a daily batch the user reviews by
  hand for a few days before deciding the next step, so it writes a gitignored file and
  saves nothing. Its deck is a constant (`Hanja::4급-II`) rather than auto-detected,
  because the radicals deck also has cards introduced daily and must not be mixed in.
  `anki-queue` used to include `Hanja::Pending*`, which is why it offered 詠 (3급); fixed.

## 2026-10-14 — /hanja-today: Card 1 only, daily limit counts cards

First real run listed 20 characters: `getDeckStats.new_count` (20) was applied to notes, but
each 4급-II note has two cards (Card 1 recognition, Card 2 recall) sharing one due number,
so the user sees 10 new characters a day. `anki_today` now takes the first `new_count` new
cards in (due, template) order and keeps only Card 1, and the today/due/learning query is
`card:1` too; the user wants the list for recognition only. The 20-character file was split
into 2026-10-14 and 2026-10-15, and the skill reports an existing file for the day instead
of regenerating it.

## 2026-10-14 — Renamed to MbxRead (repo, folder, app title)

The user names personal apps Mbx<thing> (MbxP, MbxBrush, MbxWrite). korean-reader becomes
MbxRead everywhere: GitHub repo, folder `C:\Work\PyCharmProjects\MbxRead`, UI title and tray
(was MbxAndria, a play on the Library of Alexandria), FastAPI title, Startup shortcut, the
fetch-feeds scheduled task, and the user-level skills that list the repo. Kept on purpose:
the Anki note type names `Korean Reader 2-way` / `Korean Reader Hanja` and the tag
`korean-reader`, because the sync finds its models by name and renaming them means editing
the user's collection for no visible gain. History entries (this log, `docs/archive/`,
LEARNED_LESSONS) keep the old names. `.venv` was rebuilt after the move (its launchers
hardcode the old path).


## 2026-10-15 — /hanja-today lists first-time characters only

The user studies the word list for characters they meet for the first time; reviews in the
list got in the way. `anki_today`'s seen-query was `card:1 (rated:1 OR is:due OR is:learn)`,
which pulled in every review and lapsed card. It is now `card:1 introduced:1` (first studied
today) plus today's remaining new Card 1s, so a mid-deck run never lists old characters.
The hand-made 2026-10-16..18 files (written ahead for a trip) dropped their review line too.

## 2026-10-21 — Over-engineering cleanup (ponytail audit)

A repo-wide audit for dead code and duplication; one commit per group. Each deletion was
checked against the live `reader.db` (read-only) before it went.

- **One-time migrations removed.** `_backfill_current_offset`, `_migrate_page_reads_to_read_days`,
  `_backfill_hanja_json`, the `current_page` drop and the retired-settings purge had all run
  (live DB: no `page_reads`, no `current_page`, no non-JSON `hanja`). `hanja_list` is now a
  plain `json.loads`. `_ADDED_COLUMNS` stays: a fresh DB still needs it to get its columns.
  An older backup of `reader.db` would need the version before this commit to upgrade.
- **Legacy `Basic` Anki path removed.** The live DB has 0 synced notes on `Basic` (every
  note is on `Korean Reader 2-way` or `Korean Reader Hanja`), so `add_note`,
  `update_note_fields`, `_render_back` and the sync's fallback branch were dead. A dirty
  term whose `anki_model` is not the hanja model now updates as a two-way note.
- **`GET /api/books/{id}/pages/{n}` removed.** Nothing has called it since Epic 24 moved the
  reader to `/text`. Its tests now hit `/text`, which shares the same token/highlight code.
  `pages` stays as the storage table.
- **`server/anki.py` note helpers collapsed.** The three add/update pairs and two
  `ensure_*model` functions shared one body each; they are now one-liners over `_add`,
  `_update` and `_ensure`, keeping the public names the sync and tests use.
- **`scraper` feed type and `difficulty_min`/`difficulty_max` dropped from the API and UI.**
  The fetcher never had scraper logic and nothing read the difficulty range (0 live rows
  used either). The DB columns and CHECK stay, since removing them needs a table rebuild for
  no gain. `skipped_feed_types` went with scraper (it could only ever be 0).
- **PDF and EPUB imports share `_import_file`.** The two routes were the same function. One
  behaviour change: a PDF with no extractable text (an image-only scan) now gets the EPUB's
  502 "No extractable text" instead of becoming an empty book.
- **`_book_dict` spreads the row.** It copied all 23 `books` columns by hand; it now spreads
  `dict(row)` and overrides only the JSON/boolean ones. The existing key-set test in
  `test_books.py` catches any future column leaking into the API.
- **`_normalize_examples`/`_normalize_hanja` merged** into `_normalize_strings`
  (`dict.fromkeys` keeps first-seen order).
- **`estimatedMinutes` removed from `web/lib/length.ts`.** The "Shortest first" sort moved
  server-side (`_SORT_CLAUSES["shortest"]`), which left the client copy unused.
- **Doc-hygiene pass (own commit).** STATUS rolled up (epics 25–29 to one line each, test
  count, stale `/pages/{n}` and Basic-note facts, audit follow-ups added). SPEC's
  current-state sections (§4 schema, §5 API, §7 UX, §8 sync) and ARCHITECTURE now match the
  cleanup; SPEC's per-epic scope entries are left as written, since they record what each
  epic was asked for. Code comments cut to WHY-only, two lines max, with every "Epic N" /
  date tag removed (the history is here and in git). Verified comment-only: each Python
  file's AST (docstrings and SQL `--` lines stripped) and each TS file's comment-free
  printed AST match the previous commit. Not cut: `import_tools/subtitles.py`'s per-format
  notes, which document real format quirks.
- **`same-code` user-level skill written** (`~/.claude/skills/same-code/`, indexed in the
  user's global CLAUDE.md) from the comment-only verifier built for the doc-hygiene pass, so
  any future comment/doc cleanup can prove it left the code untouched.
- **No TokenPopover / reader file split for now.** `TokenPopover.tsx` (706 lines) and
  `read/page.tsx` (551) have clean seams (the Front→Back preview and Examples sections; the
  selection hit-test helpers), but those screens may be redesigned, so splitting now would be
  work thrown away. Revisit as part of that redesign.
- **Audit items 12–15 done; item 11 kept.** `yt_subs` calls `html.unescape` directly,
  `score_book` scores `_book_text` (fixing its `"\n"` page join, so a score sees exactly the
  text the reader shows), subtitle import has one `except`, `_group_key` is inlined. Item 11
  (the no-back_items rendering in `anki_sync.py`) is not dead: the popover can save a term
  with no chips, and removing the branch would change those cards, so it stays.
- **Claude translator dependency deferred.** `anthropic` is still not in `requirements.txt`;
  the app runs on DeepL + krdict keys (no Anthropic key, no Claude-cached translations).
- **`/code-review` of the cleanup (093e5c4..fff6c41).** 7 findings. Fixed: a malformed
  `pages` field on PDF import raised an uncaught ValueError (500); it is now a 422, with a
  test. `hanja_study.annotate` reuses `routes.terms.hanja_list` instead of a second inline
  parser. Not changed, because they only bite a pre-cleanup `reader.db` (old backup or
  hand-edited row), which the migration decision above already covers: strict `hanja_list`,
  the two-way `else` in sync, scraper rows reaching the YouTube path, the dead feed columns
  in SCHEMA, and no stale-schema check in `init_db`.
- **No old-backup restores (user, 2026-10-21).** The live DB has moved on since deployment and
  the user won't restore a pre-cleanup backup, so there is no stale-schema guard in
  `init_db`. Future reviews: findings that need a pre-cleanup `reader.db` are out of scope.

## 2026-10-21 — Hardening pass after the cleanup

Evidence first: `scripts/server.log` (1.2 MB, 12.7k lines, 33 restarts since July),
`scripts/fetch_feeds.log` (4 runs), `translate_cache.sqlite3`, live `reader.db` (read-only).

- **Solid ground (checked, nothing found):** 0 tracebacks; the only 5xx are designed 503s
  (5 krdict-paused, 2 Anki-closed). krdict never caches a failed response, its cooldown is
  not stuck, and the cache is 900 rows / 3.9 MB from one hanja session (growth is use-driven,
  no expiry needed). DeepL cache is 141 rows. Settings rows match DEFAULTS (no drift);
  `requirements.txt` is fully `==`-pinned and `web/package-lock.json` exists. Fresh-DB init
  runs on every test (temp sqlite), so the first-run path is exercised continuously.
  Per-request DB connections close in `finally`; the fetch job isolates per-feed failures.
- **Noise, by design:** 1,178 404s are `GET /api/terms/by-lemma` answering "not saved yet";
  10 are Chrome devtools probes; 1 is the removed `/pages/{n}` (my own smoke test).
- **Fixed:** `server.log` was append-only forever and the tray leaked one file handle per
  restart. The tray now rotates the log at start past 5 MB (one `server.log.1` kept, also
  gitignored) and closes its handle after launch. yt-dlp progress bars no longer land in the
  log (`noprogress`). The tray docstring said Task Scheduler; it is a Startup shortcut.
  STATUS's "feed still errors" follow-up was stale: that feed fetched fine on 07-25..27.
- **Proposed, not done (in STATUS):** 473 stale candidates because expiry only runs inside
  the paused fetch; yt-dlp's Python 3.10 deprecation and missing JS runtime; Next.js
  prefetch 404s (~720, a naming mismatch between the client and the static export).
- **Minor, noted only:** `fetch_feeds.log` shows Korean feed names as mojibake (PowerShell
  5.1 decodes the JSON as ANSI); the tray has no watchdog if uvicorn dies (no crash seen in
  the log); the tray icon still reads "MA" in the old orange; the `import_tools` CLIs
  overwrite their output file without asking.
- **Follow-ups acted on (user, same day).** 473 stale Queue candidates expired through the
  app's own `_expire_stale_candidates` (recorded as `expired`, text purged), then VACUUM:
  `reader.db` 7.6 MB -> 1.1 MB; pre-change backup kept outside the repo. Next.js prefetch
  404s fixed by a `StaticFiles` subclass that retries `__next.<seg>.<file>.txt` as
  `__next.<seg>/<file>.txt` (test with a temp export dir). `fetch_feeds.ps1` decodes the
  response bytes as UTF-8 (PowerShell 5.1 read the charset-less JSON as Latin-1).
- **Tray: new icon and a crash log.** The "MA" monogram (old name, old orange) is now an
  open book under a ㅎ in the app's indigo, drawn from shapes so it needs no font. A
  watchdog thread logs any uvicorn exit the tray didn't ask for to `scripts/crash.log`
  (with the last 30 `server.log` lines) and restarts it, giving up after 3 crashes in 10
  minutes so a startup failure can't loop. The tray's own exceptions go there too, since
  pythonw has no stderr. Safe with the restart-tray skill: it kills the tray first, and the
  watchdog polls every 5 s.
- **Python upgrade queued** in STATUS: the venv is 3.10.11; target 3.14 or the most stable
  version at the time (yt-dlp has deprecated 3.10).

## 2026-10-28 — Epic 30: Add batch from a /hanja-today list

- **Why:** the user read each day's list, then copy-pasted 2-3 words one by one into Terms >
  Add word. `/terms/batch` loads a list by date with an Add button per word that opens the
  same popover, word and hanja prefilled. krdict stays a manual click (user's request).
- **One check for "already in Anki" and "just added":** both mean the `terms` row for that
  lemma lists that hanja; `anki_note_id` set and not dirty shows "In Anki", otherwise
  "Saved". Matching is per hanja, so a homograph with other hanja stays addable. No
  AnkiConnect call: words added to Anki by hand are not detected, and the page works with
  Anki closed.
- **The md's meaning is not prefilled:** it is Claude's unverified gloss; krdict is the source.
- **Parser reads the first four table cells** because the 2026-10-22 list has a fifth
  column; all seven existing lists parse every row. The skill's SKILL.md now says the page
  depends on its format.
- Endpoints live in `routes/terms.py` (no new router); `hanja_output/` is read from disk,
  so the page also works from the phone over Tailscale.

## 2026-10-28 — Add batch looks up krdict on open

- The user always starts with krdict on this page, so Add now opens the popover with the
  lookup already running (`TokenPopover` `autoLookup`). Supersedes "krdict stays a manual
  click" in the Epic 30 entry. The reader and Add word keep the manual button.
- The mount effect carries a `set-state-in-effect` lint disable: it is a one-shot fetch, and
  the busy flag is its only synchronous setState.

## 2026-10-28 — Hardening and skill pass after Epic 30

- **Checked, nothing to fix:** the date in `/api/terms/hanja-lists/{date}` must match
  `YYYY-MM-DD` before any path is built (malformed and traversal-shaped dates 404, tested);
  the endpoints keep no state between requests; `hanja_output/` grows ~6 KB a day
  (128 KB now, gitignored), not worth retention. Every existing list parses every row.
- **Skill pass:** no procedure was repeated or painful this session; no candidates.

## 2026-10-28 — Epic 31: Anki decides "known"; Terms list browsable

- **Why:** status only changed by hand, so all 1,153 terms were `learning` and the status
  filter, the reader's highlight rule and the stats "known" count meant nothing. The user
  studies in Anki, so Anki's maturity is the signal.
- **Mature = shortest card interval ≥ 21 days**, Anki's own threshold. Shortest across the
  note's cards, so a two-way note needs both directions learned. One-way: a lapse never
  demotes (user agreed; simpler, and an edited known term stays known).
- **Known terms keep syncing edits.** The dirty-update step never filtered on status, so no
  code change, only a test and a SPEC correction (it claimed known terms were not synced).
- **Reader keeps known words visible** as a dotted underline: the user wants to see words
  they have worked on, without the full highlight. Picked underline over a paler fill
  (two fills are hard to tell apart in dark mode); no mockup, user chose directly.
- **Promotion is best-effort:** an AnkiConnect error there leaves terms as they are and the
  sync still reports its adds/updates.
- **Terms page: "Show more" instead of numbered pages.** Newest first puts today's words on
  top, and search/filters are already server-side, so the list is mostly browsed from the
  top. Client-side slice over the full response: 1,153 rows is a small payload; move the
  limit to the API if it gets slow.

## 2026-10-28 — Epic 31 follow-up, hardening and skill pass

- **Underline thickened to 2px** (`decoration-2`) after the user read it live: dotted and
  the color were right, 1px was too faint.
- **Checked:** first live sync promoted terms from one `findCards` + `cardsInfo` over every
  synced note (~1,150) inside the 5 s AnkiConnect timeout. If that ever times out, the
  promotion is skipped quietly and the sync still succeeds (tested); batch the note ids
  then. No new state, loops or growing files.
- **Skill pass:** nothing repeated or painful this session; no candidates.

## 2026-10-29 — /hanja-today fixes today's Anki cards

- **First write to the `Hanja::*` decks, narrowly scoped.** The user asked `/hanja-today`
  to do the card edits they were making by hand: official 훈음 first in `name` (card
  reading kept after ` / `, typos replaced), and `*훈: English` lines under the `examples`
  image. `fix_today` writes only those two fields, only on today's notes (re-read from
  Anki, anything else refused), and only with `--apply` after a previewed plan. The read
  guard `ANKI_READ_ACTIONS` stays on every other path.
- **A/B/C classification is Claude's judgment, not code**: 훈 differs → keep both; only 음
  differs → typo, take the official. The preview step exists because "typo" is a guess.
- **Idempotent 훈 lines:** skipped when the examples already hold a `*` line, so reruns and
  cards the user already edited are left alone. Format copied from the user's 112 edited
  notes (`<br>*해하다: harm, damage`). The dry-run output is kept as
  `hanja_output/<date>-anki.json`, the undo record (AnkiConnect has no undo).

## 2026-10-30 — /hanja-today `--ahead N`

- **Why:** cards for days ahead (10-31 and 11-01, asked for on 10-30). That
  took a one-off script (next queue slice + `fix_fields` without the today guard). `today`
  and `fix` now take `--ahead N`; the fix guard checks the note against that day's set.
- **Day N** = new cards `[new_count + (N-1)*perDay, +perDay)` in queue order, Card 1 only.
  `new.perDay` comes from `getDeckConfig` (joins the read-only allowlist). Correct only if
  the user does exactly one day's new cards per day; the skill says to state that.
- The one-off 10-31/11-01 writes (20 notes, undo records in `hanja_output/`) were approved
  explicitly and match what `--ahead 1/2` now returns (re-preview: 0 pending).

## 2026-11-13 — Public repo, history rewritten; growth roadmap

- **This repo was created from the private original with `git filter-repo`.** Dropped from
  all history: the hanja study workload (`hanja/`, its Claude Code skills,
  `hanja_study.py`, its data files and tests) and a personal reading list. Machine-specific
  paths and the Tailscale hostname were replaced with placeholders; authors use the GitHub
  noreply address. History is otherwise kept as it happened, hanja epics included.
- **Unit 0 removes the in-app hanja feature and the Task Scheduler fetch job.** Feeds, the
  manual fetch and the Queue stay as core features.
- **Roadmap order:** Docker, compose, CI, Postgres, RAG, agent, eval, then cloud deploy.
  CI comes before Postgres so the migration lands behind a working gate. Full migration
  to Postgres rather than Postgres only as a RAG store: one database, and the app gets
  the real migration.
- **RAG uses public-domain Korean texts only;** imported books are copyrighted.
- **API keys are bring-your-own** via `.env` (never committed, `.env.example` lists them).

## 2026-11-13 — Epic 32: remove in-app hanja and the scheduled fetch (roadmap unit 0)

- **Removed:** the `Korean Reader Hanja` note type and its sync path, the `hanja_deck`
  setting, the multi-sense popover UI, `POST /api/terms/{id}/convert-to-hanja`,
  `GET /api/terms/hanja-lists[/{date}]`, the Add batch page (`/terms/batch`), and
  `scripts/fetch_feeds.ps1` with its README setup steps. Feeds, the manual fetch, retention
  and the Queue are unchanged.
- **Columns stay, nothing destructive.** `terms.hanja` is still created (default `'[]'`) so
  fresh and old DBs share one schema and no user data is dropped; the API no longer reads,
  writes or returns it (a `hanja` key in a request is ignored). A stale `hanja_deck` row
  in `settings` is echoed by `GET /api/settings` and otherwise unused. krdict's hanja
  (`origin`) still shows in the dictionary list.
- **Already-synced hanja notes are skipped on update.** Their fields (Korean/Hanja/English/
  KoreanDef) differ from the two-way model, so a two-way `updateNoteFields` would fail on
  every sync. They stay as they are in Anki and still count for mature → `known`.
  Re-adding them as two-way notes was rejected: it leaves duplicate cards in Anki.
- **Old sense chips fold into the lemma.** A pre-32 term's Back chips are grouped by hanja
  spelling, which matches no front entry; `_render_two_way` and the popover now place such
  chips under the lemma, so no meaning silently drops off a card or out of view.
- **Terms > Add word stays** as a plain add into `default_deck`. It was the hanja entry
  point, but adding a word without a book is useful on its own. `/by-lemma` stays too:
  the popover's "already saved, add to it" answer to a 409 uses it for every save.
- **Fetching is manual only.** The scheduled job was Windows-specific and a single-machine
  concern; scheduling, if wanted again, belongs to whatever runs the app once it is
  containerised (later roadmap units).

## 2026-11-13 — Unit 1: Dockerfile for the API

- **Python 3.14.10** (`python:3.14.10-slim-trixie`, pinned by digest). yt-dlp has deprecated
  3.10, and every native dep ships an `abi3` or cp314 wheel, so slim needs no compiler; a
  missing wheel would fail the build loudly. The full suite (282) passes on it in a
  throwaway container. The local venv stays on 3.10 until the follow-up in STATUS.
- **API only.** `web/out` is left out; `main.py` already skips the static mount without
  it. How the web is served is a compose decision (unit 2), not baked in here.
- **`MBXREAD_DATA_DIR`** (default repo root) moves both SQLite files, so a non-root
  process writes only to `/data` and local behaviour is unchanged. One env var rather
  than one per file: both files are the app's state and move together. The one-line
  default is repeated in `server/db.py` and `translate_svc/config.py` instead of shared,
  so the server's DB module doesn't import the translator package.
- **`.dockerignore` is an allowlist**, so `.env`, `reader.db` or any new stray file can't
  reach the build context even when nobody updates the ignore list.
- **Requirements split in two:** `requirements.txt` (runtime, what the image installs) and
  `requirements-dev.txt` (`-r` it, plus pytest and the Windows tray's pystray/pillow). A
  third file for the tray alone was not worth it: both extras are only ever installed on
  the dev machine.
- **Single stage.** No build tools are installed, so a multi-stage build would save
  almost nothing; ~507 MB is mostly `kiwipiepy_model` (105 MB), pymupdf and numpy.
- **Non-root `app` (uid 10001)**, code owned by root and read-only; healthcheck uses
  `urllib` because slim has no curl.

## 2026-11-16 — Unit 2: Compose, API + static web

- **One container serves the web and the API.** A node stage builds `web/out` and the
  final image copies only that folder; `main.py` already mounts it. A separate web-server
  container was rejected: a second image and a reverse proxy for files FastAPI serves fine.
- **AnkiConnect stays.** `ANKICONNECT_URL` (default `127.0.0.1:8765`, so local runs are
  unchanged) is set by compose to `host.docker.internal:8765`, plus `extra_hosts:
  host-gateway` for Linux. Anyone running compose next to their own Anki can sync. Linux
  also needs AnkiConnect's `webBindAddress` at `0.0.0.0` (documented, not automatable).
  A server on another machine can't reach desktop Anki; CSV export is the answer there,
  deferred to the deploy unit.
- **deno in the image** (`denoland/deno:bin-2.9.6`, by digest), about 100 MB. YouTube
  import still worked without it on 2026-11-16, but yt-dlp warns that runtime-less
  extraction is deprecated; with deno on PATH the warning is gone. Not installed in the
  local venv setup: local runs still work, and the warning says when they stop.
- **Claude translator removed** (backend, `ANTHROPIC_API_KEY`, the Settings picker). It was
  never installable (`anthropic` not in requirements) and never used. The
  `translator_backend` setting and the backend plumbing stay; unit 6 may route models
  through them. A stored `claude` value now fails with "Unknown backend".
- **`env_file: .env` is required**, not `required: false`: that syntax needs Compose 2.24
  and this machine has 2.18. The README says to copy `.env.example` first.
- Verified in a throwaway compose project on port 8012: `/` and `/settings/` 200,
  `/api/health` ok, deno 2.9.6 present, YouTube subs fetched in-container without the JS
  warning, sync 503 with the right message (Anki was closed, so a live sync through
  `host.docker.internal` was not exercised).

## 2026-11-16 — Unit 3: CI

- **Three jobs, not one.** `test` and `web` run in parallel and fail separately, so a red
  check names the broken half. `image` waits for both: no point building an image whose
  code fails its tests.
- **PRs build the image without pushing**, so a broken Dockerfile is caught before merge.
  Only `main` publishes, as `latest` plus the commit SHA (an exact, pullable version
  for a later deploy).
- **Actions pinned to commit SHAs**, the same reasoning as the digest-pinned base images:
  a moved tag can't change what CI runs.
- **`packages: write` only on `image`**; the workflow default is `contents: read`.
- **No CI-only requirements file.** CI installs `requirements-dev.txt`; pystray and pillow
  install fine on Linux and cost seconds.
- **Not run locally** (no `act` here); the first PR run is the test of the workflow.

## 2026-11-16 — Skills: finish-unit, pin-versions

- **`finish-unit`** (`.claude/skills/`, project): the end-of-unit routine was done the same
  way in units 1-3 and grew a CI watch, a post-merge sync and a GHCR check in unit 3. Holds
  the gotchas that cost a retry: port 8002 taken by the tray (smoke-test on 8012), Git Bash
  mangling `gh api /path`, the token lacking `read:packages`. Indexed in `CLAUDE.md` rule 4.
- **`pin-versions`** (`~/.claude/skills/`, user-level): digest and SHA pinning was done by
  hand twice (base images in unit 2, actions in unit 3) and applies to every repo with a
  Dockerfile or workflow. Indexed in the user-level `CLAUDE.md`.

## 2026-11-16 — Unit 4: SQLite to Postgres

- **Postgres is the only database.** No SQLite backend, no fallback, and the translate
  and krdict caches moved in too. Two databases would drift, and the user ruled out any
  sync work. `reader.db` survives only as an offline backup.
- **psycopg 3, no ORM.** The app was already raw SQL in about 11 modules with roughly ten
  SQLite-specific spots. SQLAlchemy Core would have meant rewriting or `text()`-wrapping
  every query. `dict_row` keeps `row["col"]`. One connection per request, no pool.
- **Fresh schema, not a port of the migration scheme.** No Postgres database predates
  unit 4, so every `_ADDED_COLUMNS` entry folded into `CREATE TABLE` and the PRAGMA code
  went. Future columns use `ADD COLUMN IF NOT EXISTS`. Ids are `GENERATED BY DEFAULT`
  (not ALWAYS) so the cutover can keep old ids, and with them every `anki_note_id` link.
- **Flags stay INTEGER.** Moving to BOOLEAN would touch every `= 1` in SQL and the
  `bool(row[...])` conversions; the only cost of INTEGER is `int()` on incoming bools in
  `patch_book` (feeds already did this).
- **Local day computed in Python, not by the database.** First plan: set each session's
  `timezone` from `TZ` and use `CURRENT_DATE`. Rejected mid-unit: Python's
  `date.today()` (the stats streak) would still use the process zone, so on a machine
  without `TZ` the two disagree from midnight to 09:00 KST. Read days and word buckets
  now use process-local time, exactly as SQLite's `'localtime'` did; the rehearsal on
  live data reproduced the old buckets to the row. Docker gets `TZ` from `.env` (the
  slim image ships zoneinfo; checked).
- **`term_forms.id`** replaces SQLite's implicit `rowid`, which `_forms_for` ordered by.
- **Windows tray launcher deleted.** With Postgres in compose, the whole app runs there
  and `restart: unless-stopped` covers "starts at logon" (via Docker Desktop's own
  autostart). Teaching the tray to manage a database container would have kept two
  daily launchers. `start.ps1` stays for dev and now starts the compose db first.
- **Ports:** compose db on `127.0.0.1:5433`, since 5432 is held by an unrelated native
  Windows Postgres service. URLs use `127.0.0.1`: `localhost` tried IPv6 first and every
  connect stalled (the first full test run took 8+ minutes before this was found).
- **Tests:** one template database per session, `CREATE DATABASE … TEMPLATE` per test
  (the suite went from ~45 s to ~30 s once URLs were fixed). An autouse fixture points
  the default URL at a dead address with `connect_timeout=1`: the default is the live
  database, and a test that forgets `db_url` must fail, not write to it. Nine SQLite
  column-migration tests were deleted with the scheme they tested.
- **Image:** `postgres:18.6-trixie` pinned by digest (18.7 was a day old; the two-week
  rule). Volume mounts `/var/lib/postgresql`, the Postgres 18 image layout. Unit 5 will
  need pgvector, which means swapping the image then (same major, same volume).
- **Cutover script** (`scripts/sqlite_to_pg.py`) copies the columns both sides share, in
  a UTC session (SQLite timestamps were naive UTC), lets the old DB's feeds and vocab
  replace the fresh seeds, resets identity sequences, and refuses a non-empty target
  (never merge or clobber). Rehearsed on a copy of the live `reader.db` (483 books, 1,563
  terms, 2,004 back items, 3,390 krdict cache rows): all 11 table counts matched and
  every main endpoint returned 200.
- **Verified:** pytest 275 green against Postgres; `npm run lint` and `npm run build`
  clean; the image in a throwaway network on 8012 (book, read ping, term, ILIKE search,
  stats local day, zero tracebacks).

## 2026-11-16 — Unit 5: same-sense usage search (retrieval + local LLM)

- **Why this feature:** the roadmap said "RAG"; the user asked what it would do *for the
  app*. Answer: a popover button that finds the tapped word in other library sentences
  ranked by *sense* (타다 ride vs burn vs receive), then a local LLM names the sense
  from those sentences. Lemma search alone finds every sentence with the word; only
  embeddings separate senses; generation makes it full RAG. Q&A over the library and
  "example sentences for a term" were rejected: the first had no user need, the second
  is already solved by lemmas.
- **No paid API, no model in the app image.** The user dropped the Claude API, so the
  LLM is local. Each model gets its own container (user's call, to be revisited):
  `embed` (TEI CPU, bge-m3) and `ollama`. Weights live in volumes. The app image stayed
  at 617 MB; bge-m3 + torch in-process would have added ~3 GB.
- **Embedding model: bge-m3** (568M, Apache 2.0, 79.3 on the ko-embedding-leaderboard;
  Qwen3-Embedding-4B 81.4 and KURE-v1 80.8 score higher, the 27B/8B leaders do not fit a
  CPU). Pinned to revision `5617a9f61b028005a4858fdac845db406aefb181`. A Korean-only model
  is a one-line swap in compose plus a re-index if the eval says it matters.
- **LLM: `gemma4:e4b`** (Ollama id `dc35e8d9c606`). Checked against `qwen3:8b` and
  `exaone3.5:7.8b` on three polysemy prompts: gemma was right on all three and fastest
  (~2.5 s on CPU); qwen3 twice listed a "burn" example as "ride"; exaone was right but
  slower and ignored the format. The rejected models were removed from the volume.
- **GPU: not working, deferred.** Docker sees the RTX 3070 Ti (`nvidia-smi` runs in a
  container) but CUDA init fails inside Ollama (`cuInit failed: named symbol not
  found`), a WSL2 driver/shim mismatch. CPU latency (~3 s) is acceptable, so it runs
  on CPU; compose keeps the GPU reservation for when the host stack is fixed.
- **Eval** (`scripts/eval_usage.py`, 100 hand-written labeled sentences, 8 words, 2-4
  senses each; precision of same-sense hits, each lemma isolated to its own sentences):

  | | chance | keyword | vector | hybrid |
  |---|---|---|---|---|
  | precision@1 | 0.28 | 0.46 | **0.73** | 0.70 |
  | precision@3 | 0.28 | 0.40 | **0.61** | 0.60 |

  **Default method = `vector`.** Keyword (shared context lemmas) barely beats chance:
  short sentences share few words. Hybrid only helped 차다 (공/허리 as cues) and
  otherwise dilutes vector. Hybrid first lost to vector outright because all-zero
  keyword ties still voted in id order; zero-overlap rows now get no vote.
- **Where it fails:** whole-sentence embeddings capture topic and register as much as
  the target word's sense. Worst: 차다 (0.40 at k=1: "cold hands" sits near "full
  cup"), 배 (pear vs belly: both food/body contexts), 타다 ride vs receive (both short
  "X를 탔다" sentences). Strong: 걸리다, 눈, 다리 (1.00 at k=1). One sentence
  (스트레스가 풀려요) was skipped: the tokenizer gives 풀리다, not 풀다. In the e2e run
  the LLM named the right examples even when retrieval ranked wrong-sense ones first,
  so generation partly covers retrieval misses. Upgrade paths if needed: embed a window
  around the word instead of the sentence, a Korean model (KURE), or a reranker.
- **Indexing** is a background task in the app lifespan, not hooked into each of the
  six import/promote paths: one place, and it picks up promotions for free. Guarded,
  one book per pass, exponential backoff to 15 min, off when `EMBED_URL` is unset
  (tests, bare dev runs). Exact vector scan, no ANN index: candidates are one lemma's
  sentences.
- **Verified:** pytest 290 green; `npm run lint` and `npm run build` clean; e2e on a
  scratch database with the real services (book indexed by the background task, search,
  explain 3.3 s, cached 0.03 s); image builds at 617 MB. Pinned: pgvector
  `0.8.7-pg18-trixie`, TEI `cpu-1.9.3`, Ollama `0.40.15` (one release behind latest),
  all by digest.

## 2026-11-16 — Unit 6: Explain eval (swapped ahead of the router)

- **Swap (user's call):** the router (now unit 7) only has a job if the local model
  fails often, so the eval came first.
- **Method:** `scripts/eval_usage.py --explain`. Same scratch-DB setup as unit 5; for
  each of the 100 labeled sentences, the default retrieval (vector, top 5) feeds
  `usage.explain` with a fixed English sense list per lemma instead of krdict
  (reproducible, no key). Scored deterministically against the labels; no LLM judge,
  because the labels already are the ground truth for sense and example picks.
- **Results (`gemma4:e4b`, CPU, median 3.2 s, max 11.8 s):**

  | format | right sense | pick precision | pick recall | rejects wrong-sense examples |
  |---|---|---|---|---|
  | 0.98 | 0.96 | 0.93 | 0.85 | 0.95 |

  Of the 4 sense misses, 2 are real (both 차다: 이불을 찬다 and 컵에 가득 찼어요 read as
  "cold") and the other misses on 눈/다리 were right answers with a stray trailing quote or a
  second clause. Recall misses are the model citing fewer examples than it could:
  harmless on a card. Weakest word: 차다 (sense 0.87, precision 0.77), matching unit 5's
  retrieval weakness.
- **Fix from the eval:** `explain` keeps the first line and strips stray quotes (the
  quote would have landed on the Anki card).
- **Verdict for unit 7 (router): no-go on current evidence.** The cheap model names the
  right sense ~96-98% of the time; a stronger model could only win on 차다-like cases,
  ~2 sentences in 100. Revisit if real use shows wrong Explain lines, or the eval grows
  harder words. The roadmap row stays, marked as not justified.
- **PR deferred by the user:** committed on branch `unit-6-explain-eval`, not pushed, so
  the user can review at their own pace. Verified: pytest 299, build and lint clean.

## 2026-11-16 — Hardening pass: units 5-6

Evidence first, then code. Findings, each with what was done:

- **Logs read:** db 1,690 lines, 40 errors, all from the test suite (32 intended
  `source_ref` conflicts, 4 `terms_lemma_key` conflicts, 4 autovacuums killed by forced
  drops of test databases): no bug. embed 772 lines, 0 errors. ollama 14,962 lines, 0
  errors, 0 restarts on any service.
- **Unbounded growth (fixed):** Ollama logs ~115 lines per request and Docker's
  json-file driver never rotates. Every compose service now rotates at 10 MB × 3.
  Ollama volume: rejected candidate models removed in unit 5 (16 GB → 6.6 GB).
  `sentences` grows with the library and cascades on delete; explain cache rows are tiny.
- **Poison book (fixed):** a book that failed to index for its own reasons was retried
  forever and blocked every book behind it. `embed` now raises `Unavailable` only for
  transport errors and 5xx; `index_next` skips any other per-book failure (logged, stamped
  indexed, no sentences). Test added for both paths.
- **Trust boundary (fixed):** usage/explain inputs bounded (lemma 100, sentences 2,000
  chars, 10 examples).
- **First-run path exercised:** a database built by the pre-unit-5 schema (commit
  `ea01a01`) with a book in it: `init_db` adds the extension, column and table; the book
  shows as pending and is indexed once; a second `init_db` is a no-op. This is the path
  `mbxread` and the cutover will take.
- **Real data (read-only on the private `reader.db`):** 10 library books, 6,027 sentences,
  median 16 chars, longest 204: no unpunctuated transcript blobs. Embedding throughput 43
  sentences/s on CPU, so the cutover indexes the library in ~2.5 min.
- **Config drift (documented, ARCHITECTURE):** `gemma4:e4b` is pinned by tag only;
  deploy check compares ID `dc35e8d9c606`. Changing the embedding model leaves stale
  vectors; the re-index steps are written down.
- **Checked, solid:** index loop guarded with backoff to 15 min and cancelled on
  shutdown; per-pass connections closed by `with`; a failed `index_book` rolls back
  before its DELETE commits; images pinned by digest, bge-m3 by revision; no
  `exist_ok`-style overwrite paths (the per-book rebuild is intended); eval scripts use
  uuid scratch databases dropped in `finally`.
- **Not checked:** behaviour under a large library (only 10 books exist); GPU path.

## 2026-11-17 — Unit 8: blind audits + ponytail audit

Six fresh-context agents, each given only the repo path, its target and safety rules (no
session history, no design rationale), ran in parallel; `/ponytail-audit` ran in the main
session. The main session deduped, verified the top claims against the code, and wrote the
pick list: `docs/UNIT_8_AUDIT.md` (21 items + ponytail). No fixes in this unit.

- **Strongest signal:** Anki sync commits once at the end, so a mid-run crash orphans notes
  Anki already created (three agents found it independently). Two agents each found the
  missing `lemma` dirty trigger and the reseeding of deleted feeds (three for the feeds).
- **Lemma audit, borderline cases for the user** (137 sentences, 388 tokens): auxiliary
  absorbed into the main verb (도와줬어요 → 돕다, 물어봤어요 → 묻다, 지어졌다 → 짓다) while
  추워졌다 → 춥다 but 빨개졌어요 → 빨개지다 (kiwi lexicalizes some -아지다 only); separate
  VX tokens (보다, 있다, 주다) share a lemma with the VV; 그건 → 그거 but 그게 → 그것;
  거예요 → 거; numeral determiners (세 명) drop the numeral; homographs get one lemma.
  Irregulars, passives/causatives, honorifics, contractions: all correct.
- **Ponytail:** lean; four small cuts (one-backend translator registry, import CLIs,
  `scraper` CHECK value, `method` on `/api/usage`) and ebooklib → stdlib, merged with the
  EPUB zip-bomb fix.

**Incident: the fresh-setup agent wrote to the compose `mbxread` db (5433).** In its
clone, with no `DATABASE_URL` in `.env`, it ran `python -m scripts.sqlite_to_pg --help`;
the script took `--help` as a SQLite path, created an empty file, passed the "target is
empty" check and committed `DELETE FROM feeds` and `DELETE FROM vocab_levels` on the code
default URL. Checked after: books, terms, settings and sentences were already 0 (unit 4
cutover deferred, the daily app is still the private repo's tray on SQLite, PID traced,
`reader.db` untouched). Lost: the 15 seeded feeds and the NIKL vocab rows, both rebuilt by
`init_db` on the next app start against that db. Root causes, both now fix-list items: the
script has no existence check (item 3) and every tool's default URL is the live db.
Lesson for future blind agents: give each one its own `DATABASE_URL` explicitly and say
which commands may write; "don't touch 5433" was not enough because the default pointed
there silently.

**Which agents earned their keep** (trial of the audit tooling):
- Vulnerabilities: high value, unique findings (LAN exposure, EPUB bomb, Anki HTML), ~100k
  tokens.
- Lemma: high value per token (~70k), a domain nobody else covers, concrete wrapper fixes.
- Error handling, user mistakes, data integrity: each solid, but they overlapped heavily on
  Anki sync and seed feeds. The overlap was good corroboration; next time merge data
  integrity into error handling and keep user mistakes as the UI-facing one.
- Fresh setup: the slowest (~10 min) and the only one to break a rule, but it found real
  doc drift (README import section, ANKI.md note type, GPU requirement, `npm ci`) and
  caused, then reported, the item 3 footgun. Keep it, sandboxed harder.
- Ponytail audit: small yield on an already-pruned repo; cheap enough to keep.

## 2026-11-17 — Unit 9: audit fixes (items 1, 3-6 of `UNIT_8_AUDIT.md`)

User's picks from the unit 8 list. Units 8 and 9 ship as one PR: an audit-only PR has
nothing to review but a list of problems (deviation from one-PR-per-unit, user's call).

- **Item 2 (LAN exposure, no auth) → issue #8, deferred.** Remote access changes with the
  move off this PC; that decision comes with the deploy.
  No login for now, not a priority.
- **Lemma borderline (user):** auxiliary constructions keep the base verb (도와줬어요 →
  돕다, not 도와주다). The added meaning is grammatical, not a different verb. This is
  what the tokenizer already does; future lemma audits shouldn't flag it.
- **Anki sync (item 1):** commit after each added/updated note, so a crash loses at most
  the note in flight. Dirty is cleared only `WHERE updated` still equals the value read
  (both paths), so an edit made during sync is synced next time. `_invoke` maps a non-JSON
  reply to `AnkiError`; timeout 5 s → 15 s (Anki busy with its own sync). On AnkiConnect's
  "duplicate" error, `add_note_model` adopts the existing note: `findNotes` on this note
  type + exact `Korean` field (Anki specials `\ " * _` escaped), adopt only on exactly one
  hit, then push the current fields. This also repairs terms already stuck that way and
  a word deleted and saved again.
- **SPEC change:** `lemma` is now a dirty trigger. The old rule (and a test asserting a
  lemma edit stays clean) predates the two-way model, whose `Korean` field is built from
  the lemma. Test flipped.
- **Duplicate import (item 4):** a `SAVEPOINT` around the INSERT in `insert_book`, rolled
  back on `UniqueViolation`. A plain `conn.rollback()` (the audit's suggestion) would also
  discard the caller's uncommitted work, e.g. the feed fetch's score write for the
  previous candidate.
- **Cutover script (item 3):** refuses a missing source file before touching the target,
  opens SQLite `mode=ro` (no empty-file creation), takes the target URL as a required
  first argument (no `DATABASE_URL` fallback to the live db) and prints host/port/db
  before writing.
- **EPUB + uploads (item 6):** ebooklib replaced by stdlib `zipfile` + `ElementTree`
  (container.xml → package spine → documents). Only spine documents are decompressed,
  read with a bounded `read()` under a 50 MB running text cap, so a bomb hidden in the
  manifest is never inflated (test: 60 MB of zeros outside the spine). Non-zip or broken
  package → "Not a readable EPUB file." (502). Uploads capped at 100 MB per file (413;
  per-file `failed` entry in a subtitle batch). One runtime dependency fewer. The EPUB
  CLI `__main__` went with the rewrite (ponytail item; the in-app import covers it).
- **Verified:** 313 tests pass (13 new); every new test fails against the pre-unit-9
  code (15 failures, the two extra being the existing EPUB tests, whose hand-built fixture
  ebooklib didn't read). `npm run build` and `npm run lint` clean (no web changes).
- **Not verified:** duplicate adoption against a live Anki (the `findNotes` field search
  is mocked; whether Anki matches a `Korean` field that holds `<br>`-separated forms is
  untested, and a miss falls back to the old "duplicate" failure, no worse than before).
  The 100 MB cap stops reading into memory, but Starlette still spools an oversized
  upload to disk first. Container not rebuilt locally; CI's `image` job builds it
  without ebooklib.

## 2026-11-17 — Roadmap after unit 9: units 10-12, no paid hosting

- **No paid hosting or model serving (user).** A VPS with room for the models
  (bge-m3 + gemma4) costs roughly €15-25/month, and the small tiers can't hold them; the
  models already run free on the user's own hardware. So the app stays local.
- **Unit 10, the move:** compose becomes the daily app, published on `127.0.0.1` only,
  which settles issue #8 for this setup without a login (phone access dropped by the user;
  Tailscale's free plan can restore it later, still with no login). The unit 4 cutover
  happens on this PC so the later move is a tested dump/restore. Nightly `pg_dump`, 14
  kept. LICENSE. CSV export dropped from the plan: local Anki keeps syncing.
- **Unit 11, Pages demo** instead of a public live app: a public app would need a login,
  HTTPS and the audit's hardening list; a static demo needs none. Samples: two
  Claude-written texts designed to show the features (proofread by the user) and one
  credited Korean Wikipedia excerpt (CC BY-SA). Similar usage and Explain are seeded with
  real local-model output for a few words, labeled as not live (user's condition).
  Codespaces skipped: Pages covers visitors.
- **Unit 12, Terraform with the Docker provider:** infrastructure-as-code practice with no
  cloud, in its own environment so it never manages the daily compose stack; CI runs an
  apply/health/destroy cycle per PR. Roadmap ends here.
- **Oracle Always Free, deferred.** Checked 2026-11-17: 2 ARM OCPUs / 12 GB (halved in
  mid-2026), idle reclaim after 7 days under 20% CPU, network and memory. MbxRead's
  native wheels (kiwipiepy, PyMuPDF, psycopg) and pinned images have arm64 builds; TEI
  needs its separate `cpu-arm64` tag; CI would need a multi-arch build. If it comes back,
  private only (Tailscale, no public ports).

## 2026-11-17 — Unit 10: the move (compose is the daily app, local only)

- **Local only:** compose publishes the app on `127.0.0.1:8002`; `start.ps1` binds
  `127.0.0.1`. Checked: Docker shows `127.0.0.1:8002->8002`, and the PC's Tailscale
  address refuses the connection. Settles issue #8 for this setup; the issue stays open
  for any future remote access.
- **Cutover done on this PC.** The private repo's tray (5 processes, matched by repo path
  with the `restart-tray` dry run) stopped; its Startup shortcut moved to
  `C:\Personal\MbxRead\MbxRead tray.lnk.retired` rather than deleted. No SQLite WAL or
  journal files were pending. `sqlite_to_pg` into the compose db: books 483, pages 450,
  terms 1,563, term_forms 38, term_back_items 2,004, settings 5, read_days 17, feeds 15,
  vocab_levels 5,543, translate_cache 144, krdict_cache 3,390, each equal to a read-only
  count of the SQLite source (`krdict_state`, 0 rows, isn't copied). 1,551 terms keep
  their `anki_note_id`. The indexer filled `sentences` for the 10 library books in a few
  minutes, no tracebacks. `reader.db` stays untouched as a fallback.
- **Backups:** a `backup` compose service on the `db` image (so `pg_dump` matches the
  server), `pg_dump -Fc` to a `.tmp` then renamed, so a failed run never replaces a good
  dump; newest 14 kept; one log line per run; dumps on start and then every 24 h.
  `BACKUP_DIR` defaults to `./backups` (gitignored). The first dump (2 MB) restored into a
  scratch db with every table equal to the live one except `sentences`, which the
  indexer was still filling after the dump; scratch db dropped.
- **Docs:** README "Moving machines" runbook (db only, `pg_restore --clean`, then the
  rest); Tailscale phone steps replaced by a short "local only, on purpose" section.
  LICENSE: MIT, copyright line uses the GitHub handle.
- Docker Desktop already starts at sign-in (HKCU Run key), so nothing to change there.
- **Not verified:** the live Anki sync through Docker (Anki was closed; 12 learning terms
  have no note yet and would be added or adopted on the first sync). The restore runbook
  ran inside the backup container, not as the exact `docker compose cp` steps in the
  README.

## 2026-11-17 — Unit 10, follow-up: phone access back through tailscale serve

Dropping the phone bought almost nothing: issue #8 came from publishing on every
interface, not from the phone. Compose stays on `127.0.0.1`; `tailscale serve --bg
--http=8002 localhost:8002` forwards it to the tailnet, so the Tailscale sign-in is the
access control and the app still needs no login. Plain HTTP (user): the traffic is inside
Tailscale's WireGuard tunnel, and an HTTPS cert would put the machine's `ts.net` name in
public certificate-transparency logs. Plain-HTTP serve needed no admin-console switch
(HTTPS serve did). Verified: the app answers through the tailnet hostname (short and
full); a bare `100.x` IP gets serve's 404 (it routes by hostname); all three LAN
addresses refuse. Not verified from the phone itself. Docs use placeholders for the
machine and tailnet names.

## 2026-11-17 — Unit 10, after merge: live checks

- **Phone:** the user opened the app from the phone through the tailnet name.
- **Live Anki sync through Docker** (open since unit 2): the container reaches AnkiConnect
  at `host.docker.internal:8765`. Before: Anki held 144 "Korean Reader 2-way" notes,
  1,416 legacy hanja and 296 Basic; the DB's 1,551 linked terms = 135 two-way + 1,416
  hanja, and the 12 pending learning terms had no match in Anki. `POST /api/anki/sync`
  returned added 12, failed 0, promoted 0; Anki then held 156 two-way notes, no terms
  pending or dirty. The duplicate-adoption path (unit 9) was not exercised: nothing was
  a duplicate. Sync is triggered from any device; it runs on the server, so it needs
  Anki desktop open on the PC.

## 2026-11-17 — krdict flood, again (unit 11 demo data)

`scripts/build_demo_data.py` looked up krdict for every demo lemma back to back with no
delay, and on failure retried after clearing the app's 30-min pause in its scratch db.
Across four runs that was roughly 20 requests in a few minutes, several of them retries
into the timeout. krdict then refused connections from this PC (ConnectTimeout after 21 s,
also outside the app): most likely the IP block the 2026-10-02 entry describes. The rule
from then ("don't retry; tell the user") lived in the private repo's `/hanja` skill,
which Epic 32 removed, so nothing in this repo's instructions carried it. Now a hard rule
in `CLAUDE.md`. The script now paces krdict (3 s), never retries, stops at the first
failure, and reuses entries already recorded in `demo-data.json`, so a rerun only asks
for what is missing. Effect on the daily app: uncached dictionary lookups fail from this PC
until the block lifts; cached entries and DeepL still work. The demo data was written
without dictionary entries; the dictionary pass reruns only after the user confirms krdict
loads from this PC.

## 2026-11-17 — Unit 11: GitHub Pages demo (built; dictionary and deploy pending)

- **Samples:** `scripts/demo_samples/`: two Claude-written texts (user-proofread, no
  changes) built to show the features (가다 in six forms across both texts; 풀리다 vs 풀다;
  다리, 눈 and 풀리다 in two senses each; ㅂ/ㄷ/르 irregulars; 하다 verbs), checked through
  the real tokenizer first: 단팥빵, 시간쯤 and 하나씩 got wrong lemmas (known wrapper gaps) and
  were reworded. Third: the intro and 근·현대 section of Korean Wikipedia "김치", revision
  42547847, verbatim (two typos kept), credited CC BY-SA 4.0; its known misses (사용되기도 →
  사용하다, compound nouns) show real-world behaviour on purpose.
- **Recorded, not mocked:** `scripts/build_demo_data.py` records the app's own API
  responses from a scratch db, so the demo data has exactly the server's shapes. Similar
  usage and Explain are seeded for 풀리다, 다리 and 눈 (six sentences); the Explain lines
  are kept as the model produced them, misses included (user).
- **Demo layer:** one switch in `request()`; a browser-side term store rebuilds the
  reader's `terms` map so saving a word lights up its other forms with no server.
- **Bug found by the demo (fixed in the app too):** the reader's viewport had no
  `position: relative`, so token `offsetLeft` was measured from `<body>` and included the
  page's side margin; on a window where that margin exceeds half the column width, every
  token landed one column late (wrong page shown, progress 0% on the last page). One class.
- **Pinned:** actions/configure-pages v6.0.0, upload-pages-artifact v5.0.0, deploy-pages
  v5.0.1 (commit SHAs in ci.yml). The `web` job builds the demo variant on every PR.
- **Verified** in Chrome against the static build served under `/MbxRead-public/`:
  Library with scores, reader on page 1, translate, save 가다 and see 갈수록/가고 light up,
  seeded Similar usage + Explain with the not-live note, Terms list, Stats, no console
  errors. 315 tests (2 new), both builds, lint.
- **Pending:** the dictionary pass (krdict blocked this PC after the burst logged above;
  rerun when it loads, paced); Pages needs the repo public and Pages source set to GitHub
  Actions. Stats in the demo are the recorded empty snapshot.
- **Repo private for now (user):** Pages can't deploy and branch protection isn't enforced
  on a private repo on GitHub Free until it is public again.

## 2026-11-18 — Unit 11: dictionary pass, paced per request

The 2026-11-17 fix paced krdict per lemma, but one lookup is a `search` plus a `view` call
per entry (up to five, for examples), sent back to back: still a burst of up to six
requests every 3 s. `build_demo_data.py` now swaps `krdict`'s HTTP call for one that keeps
3 s between every request, and treats a tripped pause after a lookup as a failure (a failed
`view` call is swallowed into empty examples, so the lemma would otherwise be recorded
incomplete). The daily app is unchanged: one popover lookup has never tripped the block.
Run result: all 232 demo lemmas recorded, no failures; 227 with examples, 4 with no
krdict match.

## 2026-11-18 — Re-published with rewritten history

A sweep of every revision found a few doc sentences about the user rather than the code,
and one informal plan name. The GitHub repo is recreated under the same name from a
`git-filter-repo` rewrite (`--replace-text` only, no paths dropped): those sentences now
read as their current wording or a neutral equivalent, the plan is `term-forms-plan`, and
unit 13 says "project explainer". Authors are unchanged (all emails are the GitHub
noreply address). Old PRs #1-10, issue #8 and CI history are lost, as accepted on
2026-11-17; only `main` and `unit-11-pages-demo` carry over (the other branches were
merged).

## 2026-11-18 — Unit 12: Terraform with the Docker provider

- **Layout:** `infra/` root (provider, variables `prefix` / `app_port` / `enable_models`,
  output `app_url`) and one module `infra/stack/`. Provider `kreuzwerker/docker` 4.7.0
  exact, `.terraform.lock.hcl` committed with hashes for linux_amd64, windows_amd64 and
  darwin_arm64. Terraform 1.17.1 locally (winget) and in CI; `hashicorp/setup-terraform`
  pinned to v4.0.1's SHA.
- **Separate environment:** prefix `mbxread-tf`, app on `127.0.0.1:18002`, db not
  published, its own network and volumes. External images reuse compose's digests with
  `keep_locally`, so `destroy` leaves the images the daily stack runs on.
- **App image built by Terraform** from the checkout (not pulled from GHCR): a PR's
  image is never pushed, and the per-PR environment has to run the PR's code. The rebuild
  trigger is a hash of the files the Dockerfile copies (`__pycache__` excluded so a local
  test run does not force a rebuild).
- **No `.env`, fixed db password:** the db is reachable only on the private network and
  the stack holds no data worth protecting. Keys can be added later as a sensitive
  variable if the environment is ever used for more than up/health/down.
- **`enable_models` off by default:** with it on, the embed container downloads bge-m3
  (~2 GB) into a fresh volume on every apply (destroy deletes it) and ollama starts empty
  (gemma is a manual pull). CI runners have no GPU for ollama's `gpus = "all"`, and the
  per-PR check only needs app + db to prove the stack comes up.
- **CI job `infra`** on pull requests only: fmt, init, validate, apply, health, destroy
  (`if: always()`). Not a required check yet; add it to the ruleset once it has run green.
- **Verified on this PC:** `apply` (6 resources, ~43 s with a cached build) next to the
  running compose stack; `/api/health` ok on 18002; a second `plan` reports no changes;
  `destroy` removes all six, leaves no `tf` containers, volumes, networks or images
  (besides the shared pinned ones), and the daily app on 8002 stayed healthy throughout.
  `enable_models=true` checked by `plan` only (12 resources): applying it downloads
  ~2 GB of bge-m3 weights into a fresh volume. The CI run is not verified until the PR.

## 2026-11-18 — Unit 12: CI verified

The `infra` job ran green on PR #3 (apply, health, destroy in 1m19s on `ubuntu-24.04`),
which settles the "not verified until the PR" line above. It is not a required check on
`main` yet.

## 2026-11-18 — Unit 13: README and features doc, split

- **Split (user):** the roadmap row said one README doing both jobs. It is now two docs:
  `README.md` for someone who clones the repo (run, configure, develop, license) and
  `docs/FEATURES.md` for an engineer from another team (what it does, screenshots,
  diagrams, design notes). Each reader gets a short doc instead of one long one.
- **Screenshots from the public Pages demo**, captured with headless Chrome
  (puppeteer-core in a scratch folder, not a repo dependency): sample texts only, so no
  real library data can end up in the repo. Four kept (library, popover, Similar usage +
  Explain, highlights after saving); stats, terms and queue are empty in the demo and
  were left out.
- **Diagrams in Mermaid**, which GitHub renders natively: no image files to keep in sync.
- **README drops:** the YouTube/PDF CLI import steps (the app imports them itself since
  Epic 12), the SQLite migration note (one-off, still in ARCHITECTURE), and the personal
  daily-use notes. LICENSE (MIT) is linked from a License section.

## 2026-11-18 — Unit 14: Host and Origin checks (issue #1, part 2)

- **`infra` is a required check on `main`** (user): it runs in parallel and is faster than
  `test`, and it is the only check that proves the stack starts and answers health.
- **Fix:** Starlette's `TrustedHostMiddleware` plus an Origin check on writes, both from
  one list (`127.0.0.1`, `localhost`, env `ALLOWED_HOSTS`). Origin hostnames are compared,
  not full origins, so ports don't matter (`next dev` on 3000, the app on 8002, the
  Tailscale name on 8002). A missing `Origin` passes: browsers send it on every
  cross-site POST, and non-browser clients can't be attacked through a visitor's browser.
  Reads are not Origin-checked: a cross-site page can't read the response without CORS,
  which the app never grants, and the Host check stops rebinding.
- **Login stays deferred** (issue #1 keeps it): Tailscale already limits who can reach the
  app to the user's own devices.
- **Phone access needs the PC's short and full Tailscale names** in `ALLOWED_HOSTS`: the
  phone's Origin carries that name whether or not serve rewrites the Host. Set in `.env`
  only, never in the repo. Not yet checked from the phone.
- **Verified:** 11 new tests (foreign Host 400; allowed hosts 200; `evil.example`, `null`
  and a `127.0.0.1.evil.example` Origin refused on POST; no Origin, localhost:3000 and the
  extra host pass); full suite 326.

## 2026-11-18 — Unit 14: live check

Rebuilt the daily app from the unit 14 branch without `ALLOWED_HOSTS`: the phone and a
curl through the Tailscale name got "Invalid host header" (400), so Tailscale serve
passes the original Host through. With both Tailscale names in `.env`: 127.0.0.1, the
short and the full name answer 200, a foreign Host 400. Issue #1 now tracks the login only.

## 2026-11-26 — Unit 15: maintenance, audit items 8, 9, 11, 12

Maintenance-level unit: small fixes from `UNIT_8_AUDIT.md` that need no app usage to find
or verify. Tokenizer (item 10) and discard undo (item 7) left for their own units.

- **Seed feeds (item 9):** `_seed_feeds` runs only on an empty `feeds` table. Deleting
  every feed brings the seeds back on the next start; accepted, it reads as a reset.
- **Anki HTML (item 11):** every card field part goes through `html.escape(quote=False)`
  before the `<br>` joins. Cards already in Anki change only when their term is next
  synced dirty.
- **Lemma normalization (item 12):** `TermCreate`/`TermPatch.lemma` are NFC + strip via a
  pydantic `AfterValidator`; blank is 422. Forms and the by-lemma lookup use the same
  NFC. The rename UPDATE catches `UniqueViolation` as 409 (race past the pre-check).
- **One tap loses work (item 8):** Delete in the word popover is two-step ("Delete word
  and card" / "Keep"), inline rather than `window.confirm`. `Sheet` takes `dirty`; the
  popover, Add and Edit sheets ignore backdrop taps while they hold unsaved input, the X
  and Cancel still close. The popover's dirty is a JSON snapshot of its editable state
  against the one at open, so lookups (Translate adds a chip) count as work.
- **Verified:** 331 tests pass; the 5 new ones fail on the pre-unit code. `npm run
  build` and `lint` clean. In Chrome against a throwaway server (8012, scratch db,
  keys blanked, dropped after): Delete asks, Keep reverts, confirm deletes and the
  highlight goes; a popover with typed notes and an edited Edit-details sheet ignore
  the backdrop; untouched ones close on it.
- **Live Anki check (user):** daily app rebuilt from the branch; a test term with
  `<b>bold?</b>` in Notes synced and showed as literal text in Anki; term and note deleted.
- **Phone and desktop (user):** a popover with text stays open on a backdrop tap, an
  empty one closes.
- **Not verified:** the Add sheet's backdrop (same `dirty` path as Edit).

## 2026-12-17 — Unit 18: npm audit to zero

`npm audit` in `web/` showed 19 findings (9 moderate, 8 high, 2 critical). The two
critical: `next` (App Router middleware bypass, Server Action DoS) and `cross-spawn`
(Windows command injection, dev tooling).

- **`next` 16.2.10 → 16.5.3, `eslint-config-next` to match.** npm offered it only as
  `audit fix --force` because the versions are pinned exactly, not because it is a major
  bump. Kept exact pins. It also fixes `postcss` and `sharp` (both under `next`).
- **The rest** (`cross-spawn`, `zod`, `js-yaml`, `brace-expansion`, `minimatch`, `semver`,
  `browserslist`, `nanoid`, `source-map-js`, `typescript-eslint`, `baseline-browser-mapping`)
  came from a plain `npm audit fix`, lockfile only.
- **Exposure:** the app is a static export served by FastAPI, so the `next` server
  advisories never applied at runtime; the fix is hygiene and keeps `npm audit` a usable
  signal.
- **Verified:** `npm audit` 0 findings; `npm run lint`, `npm run build` and the demo build
  clean; 331 tests pass. The demo build, served locally under `/MbxRead-public/`: library
  loads, tapping 풀려서 opens 풀리다, Dictionary and Save work, 풀리는 highlights, no console
  errors.
- **Not verified:** the daily compose app is still on the old image until it is rebuilt.

## 2026-12-29 — Unit 16: tokenizer lemma fixes (audit item 10)

- **Fixed:** noun + suffix keeps the suffix (해결되다, 교육시키다, 사랑받다, 자연스럽다, 평화롭다),
  거절당하다, 잘하다/못하다, `MM` determiners and counters after digits are tappable, 씩/쯤
  are dropped.
- **Compounds not joined (user).** A dry run of joining adjacent nouns lost highlights of
  saved root nouns and built junk from missing spaces. The NIKL list holds almost none of
  the compounds, so it can't gate the join. 기자회견 still gives 기자.
- **드리다 keeps the noun (user):** it only adds politeness, same reasoning as auxiliaries.
- **Left as is (user):** 추워졌다/빨개지다, 그건/그게, 거예요 → 거.
- **Special cases:** 세대 and 저점 stay whole, 그걸로/이걸로 → 거. Keeping 세대 whole is wrong
  for 세 대 ("three hits") written together; accepted as niche (user).
- **Verified:** 357 tests; web build and lint. Read-only diff over the real library: 357
  distinct words (1,461 of 26,656 tokens) change, most of them newly tappable. 5 saved terms
  highlight less (all from the -스럽다/-롭다/-답다 fixes), 5 more.
- **Not verified:** the running compose app (not rebuilt); effect on difficulty scores.
- **Not done:** the live "Similar usage" index and the demo data still carry old lemmas.

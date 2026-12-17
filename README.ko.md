> 이 문서는 영어 원문을 AI의 도움을 받아 번역했으며, 한국어 사용자의 검토는 거치지 않았습니다. 내용이 다르면
> 영어판이 기준입니다. [English](README.md)

# MbxRead

MbxRead는 한국어 학습자를 위한 읽기 앱입니다. 실제 글(기사, 유튜브 자막, 책, 피드)을 읽다가 모르는 단어를
누르고, 단어마다 플래시카드를 만들어 Anki로 동기화합니다. 모든 단어는 **사전형(기본형)** 으로 저장되므로,
풀려서를 한 번 저장하면 모든 글에서 풀리다의 다른 활용형도 함께 표시됩니다. 앱은 Docker로 내 컴퓨터에서
돌아가고, 언어 모델도 로컬에서 실행되며, 유료 모델 API는 쓰지 않습니다.

**데모: [miobix.github.io/MbxRead-public](https://miobix.github.io/MbxRead-public/)**. 예문 글 세 편이 든 정적
빌드입니다. 실시간으로 돌아가는 부분은 없고, 저장한 단어는 내 브라우저에만 남습니다. 각 부분이 무엇인지는 아래
[데모 둘러보기](#데모-둘러보기)에 있습니다. 앱 화면은 영어입니다.

## 읽을 때 일어나는 일
1. **글 고르기.** 서재는 글을 열기 전에 *나를 기준으로* 점수를 매깁니다. 이미 아는 단어의 비율, 한 쪽마다
   나오는 새 단어 수, 그리고 국가 등급별 어휘 목록에 따른 일반 난이도를 함께 보여 줍니다.
2. **단어 누르기.** 형태소 분석기(kiwipiepy)가 이미 모든 단어를 사전형으로 바꿔 두었습니다. 단어를 누르면
   번역(DeepL), 사전 항목(한국어기초사전), 그리고 *Similar usage*(비슷한 용례)가 담긴 카드가 열립니다.
   비슷한 용례는 내 서재에서 그 단어가 같은 뜻으로 쓰인 다른 문장을 로컬 임베딩 모델로 순위를 매기고 로컬 LLM이
   설명해 줍니다.
3. **저장.** 단어는 기본형으로 저장되므로, 이후 모든 활용형이 표시됩니다.
4. **Anki 동기화.** 버튼 하나로 새 카드와 고친 카드를 Anki 데스크톱에 보냅니다. Anki에서 익숙해진 카드는
   *known*(아는 단어)으로 돌아옵니다.

## 데모 둘러보기
데모는 **Library**(서재)에서 시작합니다. 카드마다 그 글의 점수가 있습니다. *67% known, 26 new/pg*는 단어의
3분의 1이 새 단어이고 한 쪽마다 약 26개가 나온다는 뜻입니다. *general: easy*는 등급별 목록에 따른 난이도로,
누구에게나 같습니다.

![서재: 읽는 사람을 기준으로 점수를 매긴 글](docs/img/library.png)

읽기 화면에서 단어를 누르면 열립니다. 여기서는 풀려서가 원래 문장과 함께 **풀리다**로 열립니다. *Dictionary*는
한국어기초사전의 뜻풀이를 보여 주고, 하나를 누르면 카드에 들어갑니다(초록색 칩, 카드의 뒷면). *Translate*는
DeepL에 단어 번역을 요청합니다. *Examples*와 *Add your own*으로 카드의 나머지를 채웁니다.

![단어 카드: 기본형, 사전 뜻풀이, 카드 항목](docs/img/popover.png)

**Save**(저장)를 누르면 그 단어가 어떤 형태로 나오든 표시됩니다. 첫 문단의 풀려서를 저장하면 셋째 문단의
풀리는도 표시됩니다.

![저장 후: 풀리다의 두 형태가 모두 표시됨](docs/img/highlights.png)

**Similar usage**(비슷한 용례)는 사전이 답하지 못하는 질문, 즉 여기서는 어느 뜻인가에 답합니다. 내 서재에서 그
단어가 나오는 다른 문장을 찾아 뜻에 따라 순위를 매기고, 로컬 LLM(gemma4)이 뜻을 말하고 어느 문장이 같은 뜻인지
알려 줍니다. 여기서는 *be relieved*(풀리다: 마음이 누그러지다)로, 스트레스가 다 풀리는과 같은 뜻입니다.
*Add to back*을 누르면 그 줄이 카드에 들어갑니다. 데모의 이 답은 앱을 실제로 돌린 결과를 녹화한 것입니다.

![비슷한 용례: 같은 뜻으로 쓰인 같은 단어, 로컬 LLM이 뜻을 말함](docs/img/usage.png)

각 부분, 측정 결과, 아키텍처, 배포 파이프라인은 [docs/FEATURES.ko.md](docs/FEATURES.ko.md)에 있습니다.

## 실행하기
**필요한 것:** Compose가 포함된 Docker, git.

```
git clone https://github.com/miobix/MbxRead-public.git
cd MbxRead-public
cp .env.example .env      # 가진 키를 채워 넣습니다 (설정 참고)
docker compose up -d --build
```

`http://localhost:8002`를 엽니다. 상태는 `/api/health`에서, 로그는 `docker compose logs -f mbxread`로 봅니다.
변경 사항을 받은 뒤에는 `docker compose up -d --build`를 다시 실행합니다. 모든 서비스에
`restart: unless-stopped`가 있어서, Docker가 시작될 때마다 앱도 다시 올라옵니다.

### 설정 (`.env`)

| 변수 | 쓰이는 곳 | |
|---|---|---|
| `DEEPL_API_KEY` | Translate | https://www.deepl.com/pro-api 에서 무료 (월 50만 자) |
| `KRDICT_API_KEY` | Dictionary, 예문 | https://krdict.korean.go.kr/openApi/openApiInfo 에서 무료 |
| `TZ` | 통계 | IANA 시간대 (예: `Asia/Seoul`): 읽은 날을 어느 날로 셀지 |
| `POSTGRES_PASSWORD` | 선택 | 기본값 `mbxread`; DB는 `127.0.0.1`에서만 열림 |
| `ALLOWED_HOSTS` | 휴대폰 접속 | 앱이 응답할 추가 호스트 이름, 쉼표로 구분 |
| `BACKUP_DIR` | 선택 | 매일 밤 덤프가 저장될 곳 (기본 `./backups`) |

키가 없어도 앱은 돌아갑니다. Translate는 DeepL 키가 없다고 알려 주고, Dictionary는 비어 있습니다. 고친 뒤에는
`docker compose up -d`로 다시 시작합니다.

### 선택 기능

- **Anki 동기화:** AnkiConnect 애드온(코드 `2055492159`)을 설치한 Anki 데스크톱을 같은 컴퓨터에서 열어 둡니다.
  compose는 `host.docker.internal:8765`로 접속합니다. Linux에서는 AnkiConnect의 `webBindAddress`를
  `0.0.0.0`으로 바꿉니다(기본값은 컨테이너의 접속을 거부합니다). 자세한 안내: [ANKI.md](ANKI.md) (영어).
- **비슷한 용례:** compose가 `embed`(처음 시작할 때 bge-m3 가중치 약 2 GB를 내려받음)와 `ollama`를 시작합니다.
  LLM은 한 번 받아 둡니다: `docker compose exec ollama ollama pull gemma4:e4b`. 서재의 글은 백그라운드에서
  색인됩니다. 이 서비스가 없어도 앱의 나머지는 그대로 동작합니다.
- **휴대폰 접속:** 앱에는 로그인이 없으므로 `127.0.0.1`에만 열려 있습니다. 내 기기에서 접속하려면 Tailscale을
  씁니다. 컴퓨터와 휴대폰에 설치하고(같은 계정), 컴퓨터에서 `tailscale serve --bg --http=8002 localhost:8002`를
  한 번 실행하고, 컴퓨터의 Tailscale 이름을 `.env`에 넣고
  (`ALLOWED_HOSTS=<computer-name>,<computer-name>.<tailnet>.ts.net`) 다시 시작한 뒤, 휴대폰에서
  `http://<computer-name>:8002`를 엽니다. `tailscale funnel`은 절대 쓰지 마세요. 앱이 공개됩니다.
- **Host와 Origin 검사:** 앱은 `127.0.0.1`, `localhost`, `ALLOWED_HOSTS`에만 응답하고, 다른 사이트의 페이지에서
  보낸 쓰기 요청(POST/PUT/PATCH/DELETE)은 거부합니다. `Origin` 헤더가 없는 요청(curl, 스크립트)은 그대로
  동작합니다.

### 백업과 컴퓨터 옮기기

`backup` 서비스가 매일 `mbxread-<date>.dump`(`pg_dump -Fc`)를 `BACKUP_DIR`에 쓰고 최신 14개를 남깁니다
(`docker compose logs backup`에 실행 기록이 나옵니다).

새 컴퓨터에서 복원하려면 저장소를 받고 `.env`를 복사한 뒤

```
docker compose up -d --wait db
docker compose cp mbxread-2026-11-17.dump db:/tmp/restore.dump
docker compose exec db pg_restore -U mbxread -d mbxread --clean --if-exists /tmp/restore.dump
docker compose up -d --build
```

을 실행하고, LLM을 다시 받습니다(선택 기능 참고).

### 개발

```
python -m venv .venv
.venv/bin/pip install -r requirements-dev.txt     # Windows: .venv\Scripts\pip
docker compose up -d db                            # 테스트와 개발 실행에 씀 (127.0.0.1:5433)
.venv/bin/python -m pytest server/tests -q         # 오프라인: 외부 서비스는 모두 모의(mock) 처리
cd web && npm ci && npm run lint && npm run build
```

- 테스트는 테스트마다 버리는 데이터베이스를 만들므로 내 데이터에는 손대지 않습니다.
- 개발 서버: compose 앱을 멈추고(`docker compose stop mbxread`), 저장소 루트에서
  `uvicorn server.main:app --port 8002`를 실행합니다. `web/out`을 서비스합니다. Windows에서는 `start.ps1`이
  이 일을 하고, `web/`이 오래됐으면 먼저 다시 빌드합니다.
- 이미지가 설치하는 것은 `requirements.txt`이고, 테스트 전용 의존성은 `requirements-dev.txt`에 넣습니다.

### Terraform

`infra/`는 Terraform과 Docker 프로바이더로 스택의 두 번째, 일회용 사본을 정의합니다(컨테이너 `mbxread-tf-*`,
앱은 `http://127.0.0.1:18002`, 빈 데이터베이스). compose 스택에는 손대지 않습니다.

```
cd infra
terraform init
terraform apply      # -var enable_models=true 를 주면 embed + ollama 추가 (모델 가중치를 내려받음)
terraform destroy
```

CI는 모든 풀 리퀘스트에서 같은 apply, 상태 확인, destroy를 실행합니다.

## 결과
측정 방법은 [docs/FEATURES.ko.md](docs/FEATURES.ko.md#비슷한-용례-같은-단어-같은-뜻)에 있습니다.

| 무엇 | 결과 |
|---|---|
| 비슷한 용례, 직접 뜻을 단 문장 100개(단어 8개, 단어마다 뜻 2~4개): 같은 뜻의 문장이 1위 | bge-m3 벡터로 73%, 키워드 겹침 46%, 우연 28% |
| 로컬 LLM(gemma4:e4b)이 말한 뜻 | 96% 정답. 그래서 싼 모델/강한 모델 라우터는 만들지 않음 |
| 테스트 | 331개, 오프라인, 외부 서비스는 모두 모의 처리, 테스트마다 버리는 Postgres 데이터베이스 |

## 구조

```
server/          FastAPI 앱: API 라우트, Postgres 스키마, 형태소 분석, 용례 검색
web/             Next.js 프런트엔드, web/out으로 빌드되어 앱이 서비스
translate_svc/   DeepL, 한국어기초사전과 그 캐시, 라이브러리로 사용
import_tools/    유튜브 자막과 PDF 텍스트 추출 (CLI로도 사용 가능)
scripts/         일회성·평가 스크립트 (데모 데이터, 용례 평가, SQLite 이전)
infra/           Terraform: 일회용 스택, CI에서도 실행
docs/            기능, 아키텍처, 명세, 결정 기록, 현재 상태
compose.yaml     앱 + Postgres + embed + ollama + backup
Dockerfile       앱 이미지 (API + 웹); .dockerignore는 허용 목록
```

## 문서
`docs/FEATURES.ko.md`(각 부분의 작동 방식, 측정, 아키텍처). 나머지는 영어입니다: `docs/STATUS.md`(현재 상태),
`docs/SPEC.md`(만든 것), `docs/ARCHITECTURE.md`(스키마와 API), `docs/DECISIONS.md`(이유). 각 문서의 용도는
`docs/README.md`에 있습니다.

## 라이선스
MIT, [LICENSE](LICENSE) 참고. 데모에 든 한국어 위키백과 발췌는 CC BY-SA이며, 데모 안에 출처를 밝혔습니다.

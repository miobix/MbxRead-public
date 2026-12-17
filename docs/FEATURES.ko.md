> 이 문서는 영어 원문을 AI의 도움을 받아 번역했으며, 한국어 사용자의 검토는 거치지 않았습니다. 내용이 다르면
> 영어판이 기준입니다. [English](FEATURES.md)

# MbxRead: 기능과 작동 방식

*참고 문서: 프로젝트 설명서. 설치와 실행은 [README](../README.ko.md)에 있고, 구현 세부는
[ARCHITECTURE.md](ARCHITECTURE.md), 각 선택의 이유는 [DECISIONS.md](DECISIONS.md)에 있습니다(둘 다 영어).*

MbxRead는 한국어 학습자를 위한 읽기 앱입니다. 실제 글을 읽다가 모르는 단어를 누르고, 단어마다 플래시카드를
만들어 Anki로 동기화합니다. Docker로 내 컴퓨터에서 돌아가고, 언어 모델도 로컬에서 실행되며, 유료 API는 쓰지
않습니다.

**써 보기:** [라이브 데모](https://miobix.github.io/MbxRead-public/) (정적 빌드, 예문 글, 저장한 단어는 내
브라우저에만 남음).

## 핵심 흐름

글 고르기, 단어 누르기, 기본형으로 저장하기, Anki로 동기화하기: README의
[데모 둘러보기](../README.ko.md#데모-둘러보기)가 스크린샷과 함께 보여 줍니다. 거기서 빠진 두 가지:

- 카드는 구조가 있습니다: 앞면(기본형), 뒷면(뜻 칩), 예문. 한국어기초사전의 뜻풀이는 누르기만 하면 뒷면에
  들어갑니다.
- Anki 동기화는 AnkiConnect를 거치며, 기존 노트를 중복으로 만들지 않고 고칩니다. Anki에서 익숙해진 카드는
  *known*(아는 단어)으로 돌아옵니다(읽기 화면에서 점선 밑줄).

## 비슷한 용례: 같은 단어, 같은 뜻

한국어 단어는 뜻이 여럿인 경우가 많습니다. 타다는 탈것에 타다, 불에 타다, 상을 타다이고, 눈은 신체의 눈이기도
하고 하늘에서 오는 눈이기도 합니다. *Similar usage*(비슷한 용례)는 누른 단어를 내 서재의 다른 문장에서 찾아
**뜻**에 따라 순위를 매기고, 로컬 LLM이 뜻을 말하고 어느 예문이 같은 뜻인지 알려 줍니다.

![비슷한 용례와 설명](img/usage.png)

```mermaid
flowchart LR
  T[누른 단어 + 그 문장] --> F[같은 기본형이 든 서재의 문장]
  F --> R[bge-m3 임베딩 유사도로 순위, pgvector]
  R --> E[Ollama의 gemma4: 뜻을 말하고 같은 뜻의 예문을 나열]
  K[한국어기초사전 뜻풀이] --> E
  E --> C[한 줄, 카드 뒷면에 추가 가능]
```

- 검색은 먼저 기본형으로 거르고(문장의 기본형 배열에 GIN 인덱스), 코사인 거리로 순위를 매깁니다. 후보가 한
  단어의 문장뿐이라 전체 비교로 충분하며, ANN 인덱스는 쓰지 않습니다.
- 직접 뜻을 단 문장 100개(단어 8개, 단어마다 뜻 2~4개)로 측정했습니다. 벡터 순위는 같은 뜻의 문장을 73%의 경우에
  1위에 둡니다(키워드 겹침 46%, 우연 28%). LLM이 말한 뜻은 96% 맞습니다. 그래서 싼 모델/강한 모델 라우터는
  만들지 않았습니다. 작은 로컬 모델로 이미 충분합니다.
- 새로 들어온 글은 백오프가 있는 백그라운드 작업이 색인합니다. 모델 서비스가 돌고 있지 않으면 이 기능은 깔끔하게
  꺼집니다.

## 글 가져오기

- **직접 가져오기:** 붙여넣기, `.txt`, 기사 URL(trafilatura), 유튜브 자막(yt-dlp), PDF(PyMuPDF), EPUB, 자막
  파일(`.srt/.vtt/.smi/.ass/.ttml`, 여러 개 한꺼번에).
- **피드와 대기열(Queue):** RSS와 유튜브 피드 목록이 요청할 때 후보를 가져와 검토용 대기열에 넣습니다. 이미 점수가
  매겨져 있어서 출처, 길이, 난이도로 정렬하고 거를 수 있습니다. 읽을 글은 서재로 올리고, 나머지는 정한 날짜가
  지나면 사라집니다.
- **통계:** 읽은 날, 연속 기록, 익힌 단어, 등급별 기준 어휘를 얼마나 아는지, 어느 피드의 글을 실제로 읽는지.

## 아키텍처

```mermaid
flowchart LR
  B[브라우저<br>Next.js 정적 빌드] -->|/api| A[FastAPI 앱<br>kiwipiepy 형태소 분석기]
  A --> P[(Postgres + pgvector)]
  A --> EM[embed<br>TEI, bge-m3]
  A --> O[ollama<br>gemma4:e4b]
  A --> D[DeepL API]
  A --> KR[한국어기초사전 API]
  A --> AK[AnkiConnect<br>호스트의 Anki 데스크톱]
```

- **앱 컨테이너 하나**가 API와 빌드된 프런트엔드를 한 포트에서 함께 서비스합니다. Postgres, 임베딩 서버, Ollama는
  별도의 compose 서비스이고, 모델 가중치는 볼륨에 있어서 앱 이미지는 약 600 MB로 유지됩니다.
- **기본형 중심 데이터 모델:** 단어는 기본형을 키로 저장하고, 형태소 분석기가 틀리는 경우를 위해 추가 형태를
  선택으로 붙일 수 있습니다. 표시는 각 토큰의 기본형을 찾아보는 일이므로, 읽기 화면, 통계, 점수 계산이 같은
  규칙을 씁니다.
- **외부 호출은 캐시하고 예의 바르게:** 번역과 사전 항목은 Postgres에 캐시합니다. 사전 API는 간격을 두고 부르며,
  차단되면 다시 시도하지 않고 30분 동안 쉽니다.
- **설계상 로컬 전용:** 앱에는 로그인이 없으므로 compose는 `127.0.0.1`에만 엽니다. 원격 접속은 공개 포트가 아니라
  사설 네트워크(Tailscale)를 거치게 되어 있습니다.

## 배포

```mermaid
flowchart LR
  PR[풀 리퀘스트] --> TE[test: Postgres 위의 pytest]
  PR --> WE[web: lint + build, 앱과 데모]
  PR --> IN[infra: Terraform apply, 상태 확인, destroy]
  TE --> IM[image: Docker 빌드]
  WE --> IM
  M[main에 push] --> IM2[image: GHCR에 push]
  M --> PG[pages: 데모 배포]
```

- **테스트**는 오프라인으로 돌며, 외부 서비스는 모두 모의 처리하고 테스트마다 버리는 Postgres 데이터베이스를
  씁니다(테스트 331개).
- **모든 것을 고정(pin):** 베이스 이미지는 `sha256` 다이제스트로, GitHub Actions는 커밋 SHA로, 모델 가중치는
  리비전으로, Terraform 프로바이더는 정확한 버전과 lock 파일로.
- **Terraform**(`infra/`, Docker 프로바이더)은 스택의 두 번째, 일회용 사본을 정의합니다. CI는 모든 풀 리퀘스트에서
  그 PR의 코드로 사본을 만들고, 상태를 확인하고, 지웁니다. 매일 앱을 돌리는 방식은 그대로 compose입니다.
- **백업:** compose 서비스가 매일 밤 `pg_dump`를 쓰고 최신 14개를 남깁니다. 임시 데이터베이스로 복원해 행 수가
  맞는지 확인했습니다.

## 스택

Python 3.14, FastAPI, psycopg, kiwipiepy · Next.js, TypeScript, Tailwind · Postgres 18 + pgvector · Hugging Face
TEI (bge-m3), Ollama (gemma4:e4b) · Docker compose, Terraform, GitHub Actions, GHCR, GitHub Pages.

# Singrow API

노래 녹음을 AI로 분석해 음정과 박자를 피드백하는 보컬 트레이닝 앱 **Singrow**의 백엔드입니다.
3인 팀 캡스톤디자인 프로젝트이며, 2026년 6월 소프트웨어융합대학장상을 받았습니다.

## 담당 역할 (임혜성)

- 백엔드 및 API 설계·개발
- Google 로그인, JWT 인증, 데이터베이스 설계
- 팀원이 만든 음성 분석 엔진을 API에 연결
- Docker 실행 환경 구성, 테스트와 API 문서 작성

앱 화면과 음성 분석 엔진은 팀원이 개발했습니다.

## 해결한 문제

### 1. 분석이 끝날 때까지 응답이 막히던 문제

음성 분석이 끝나야 응답이 나가서 사용자가 10초 동안 기다려야 했습니다.
접수를 먼저 응답하고 분석은 뒤에서 실행하도록 나눠, 사용자는 진행 상태를 보며 결과를 기다릴 수 있습니다.

```mermaid
sequenceDiagram
    participant App as 앱
    participant API as FastAPI
    participant Job as BackgroundTasks
    App->>API: 녹음 업로드
    API-->>App: 접수 완료 (challengeId)
    API->>Job: 분석 시작
    App->>API: 진행 상태 조회
    API-->>App: 대기 / 진행 / 완료 / 실패
    App->>API: 결과 조회
    API-->>App: 점수와 피드백
```

FastAPI에 포함된 `BackgroundTasks`를 써서 별도 서버 없이 적용했습니다.
이용자가 늘면 작업 큐로 옮기는 것이 다음 개선 과제입니다.

### 2. 분석 엔진 없이는 API를 시험할 수 없던 문제

`ANALYSIS_ENGINE_MODE` 값으로 연결할 엔진을 고르는 어댑터를 두었습니다.

| 값 | 동작 |
| :--- | :--- |
| `stub` | 정해진 응답을 바로 반환 (개발·테스트용) |
| `local` | 실제 음성 분석 엔진 실행 |

둘 다 같은 형식으로 결과를 돌려주므로 API 코드를 바꾸지 않고 전환할 수 있습니다.

## 기술 스택

| 구분 | 사용 기술 |
| :--- | :--- |
| API | Python 3.12, FastAPI, Pydantic |
| 데이터 | PostgreSQL (AWS RDS), SQLAlchemy, Alembic |
| 인증 | Google OAuth, JWT |
| 실행 환경 | Docker, Docker Compose |
| 테스트 | Pytest |
| AI 피드백 | Gemini API |

## 실행 방법

```bash
cp .env.example .env
# .env의 JWT_SECRET_KEY를 채웁니다. (openssl rand -hex 32)
docker compose up --build
```

- API 문서: http://localhost:8000/docs
- 상태 확인: http://localhost:8000/api/v1/health

테스트 실행:

```bash
docker compose --profile test run --rm test
```

## 주요 API

모든 경로는 `/api/v1`로 시작합니다.

| 메서드 | 경로 | 설명 |
| :--- | :--- | :--- |
| GET | `/songs` | 노래 목록 조회와 검색 |
| POST | `/songs/{songId}/challenges` | 녹음 업로드, 분석 접수 |
| GET | `/challenges/{challengeId}/status` | 분석 진행 상태 |
| GET | `/challenges/{challengeId}/feedback` | 점수와 피드백 |
| GET | `/history/songs/{songId}/scores` | 노래별 점수 변화 |

자세한 명세는 [docs/API_SPEC.md](docs/API_SPEC.md)에 있습니다.

## 폴더 구조

```text
app/
  routers/    API 경로
  services/   업무 로직
  analysis/   분석 엔진 어댑터 (stub, local)
  db/         모델과 세션
alembic/      데이터베이스 변경 이력
tests/        Pytest 테스트
docs/         API 명세
```

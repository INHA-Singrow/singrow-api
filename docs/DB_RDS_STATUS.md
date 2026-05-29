# DB/RDS 설정 및 테이블 구성 확인

작성일: 2026-05-29

## 1. 작업 요약

확인/반영한 레포:

- `singrow-api`
- `singrow-backend`
- `singrow-frontend`

현재 운영 반영 결과:

| 항목 | 최신 상태 |
| --- | --- |
| RDS 설정 | 기존 RDS `singrow-db-1` 사용 결정 및 연결 테스트 완료 |
| DB name | `singrow` |
| DB user | `singrow` |
| RDS endpoint | `singrow-db-1.c054eoe2obxd.us-east-1.rds.amazonaws.com` |
| DATABASE_URL | RDS PostgreSQL 기준으로 서버 환경변수에서 관리 |
| Docker prod | 서버 환경변수의 `DATABASE_URL` 사용 |
| PostgreSQL driver | `psycopg[binary]` 추가 |
| Alembic migration | RDS에 실행 완료 |
| 생성 확인된 테이블 | 8개 migration 테이블 + 2개 legacy/backup 테이블 |
| 기존 songs 데이터 | 301개 보존 및 신규 `songs`로 이관 완료 |
| 실제 DB 접속/수정 | 이번 문서 작업에서는 하지 않음. 완료 상태는 전달받은 운영 작업 결과 기준 |

핵심 결론: 이전 문서의 “RDS 적용 여부 확인 불가/SQLite 사용” 상태는 더 이상 현재 운영 상태가 아니다. 현재는 `singrow-api`가 기존 RDS `singrow-db-1`의 PostgreSQL DB `singrow`에 연결되도록 배포 설정이 변경되었고, Alembic migration과 기존 songs 301개 데이터 이관까지 완료된 상태다.

## 2. RDS/DB 연결 설정 위치

| 레포 | 파일 경로 | 설정 항목 | 설명 | 비고 |
| --- | --- | --- | --- | --- |
| `singrow-api` | 서버 환경변수 | `DATABASE_URL` | 운영 RDS PostgreSQL URL | `.env` 내용/전체 값/비밀번호 노출 금지 |
| `singrow-api` | `app/config.py` | `database_url` | Pydantic Settings가 `DATABASE_URL`을 읽음 | 코드 구조상 env 기반 |
| `singrow-api` | `app/db/session.py` | `create_engine`, `SessionLocal` | SQLAlchemy engine/session 생성 | PostgreSQL/RDS 연결에 사용 |
| `singrow-api` | `docker-compose.prod.yml` | `DATABASE_URL=${DATABASE_URL}` | prod 컨테이너가 서버 환경변수의 DB URL 사용 | SQLite 고정값 제거 완료 |
| `singrow-api` | `requirements.txt` | `psycopg[binary]` | PostgreSQL driver | 추가 완료 |
| `singrow-api` | `alembic/env.py` | `get_settings().database_url` | Alembic migration이 동일 DB URL 사용 | RDS migration 실행 완료 |
| `singrow-api` | `alembic/versions/0001_initial.py` | `is_mastered` default | PostgreSQL boolean default 호환 수정 | `false`로 변경 |
| `singrow-backend` | `song_search_api.py` | `DATABASE_URL` | 독립 PostgreSQL song-search API 설정 | 현재 메인 운영 DB와 통합 여부는 별도 확인 |
| `singrow-frontend` | `src/*`, `vite.config.ts`, `package.json` | 없음 | DB/RDS 직접 접근 없음 | API baseURL 연동 별도 필요 |

마스킹된 DATABASE_URL 표기:

```text
DATABASE_URL=postgresql+psycopg://singrow:***@singrow-db-1.c054eoe2obxd.us-east-1.rds.amazonaws.com:5432/singrow
```

절대 문서에 쓰면 안 되는 값:

- DB password
- 전체 `DATABASE_URL`
- JWT secret
- Google client secret
- 기타 access token/secret

## 3. 현재 DB 연결 방식

| 항목 | 현재 상태 | 비고 |
| --- | --- | --- |
| DB 종류 | AWS RDS PostgreSQL | 기존 RDS `singrow-db-1` |
| DB name | `singrow` | 확인 완료 |
| DB user | `singrow` | password는 문서화 금지 |
| 연결 방식 | SQLAlchemy `create_engine(settings.database_url)` | `singrow-api/app/db/session.py` |
| 환경변수 | `DATABASE_URL` | 서버 환경변수에서 RDS URL 사용 |
| Docker prod | `DATABASE_URL=${DATABASE_URL}` | 서버 환경변수 값 전달 |
| Migration | Alembic | RDS 적용 완료 |
| 컨테이너 상태 | healthy | FastAPI 정상 동작 |

이전 상태와 변경점:

| 항목 | 기존 | 현재 |
| --- | --- | --- |
| prod DB URL | `sqlite:////app/data/voicerecom.db` 고정 | 서버 환경변수의 RDS `DATABASE_URL` 사용 |
| DB driver | SQLite 중심 | PostgreSQL용 `psycopg[binary]` 추가 |
| migration 대상 | 로컬/SQLite 기준 가능 | RDS PostgreSQL 적용 완료 |
| RDS 적용 여부 | 확인 불가 | 연결/이관 완료 |

## 4. 테이블 목록

| 테이블명 | 생성/보존 방식 | 용도 | 현재 상태 | 비고 |
| --- | --- | --- | --- | --- |
| `users` | Alembic migration | Google OAuth 사용자 | RDS 생성 완료 | 신규 구조 |
| `songs` | Alembic migration 후 데이터 이관 | 신규 API용 노래 메타 | RDS 생성 및 301개 이관 완료 | 신규 구조 |
| `song_sections` | Alembic migration | 노래 구간 정보 | RDS 생성 완료 | 데이터 여부는 추가 확인 |
| `challenges` | Alembic migration | 챌린지/분석 상태/점수 | RDS 생성 완료 | `is_mastered` default 수정 반영 |
| `feedbacks` | Alembic migration | 챌린지별 피드백 | RDS 생성 완료 | 신규 구조 |
| `badges` | Alembic migration | 배지 정의 | RDS 생성 완료 | API 사용 여부 추가 확인 |
| `user_badges` | Alembic migration | 사용자-배지 연결 | RDS 생성 완료 | API 사용 여부 추가 확인 |
| `alembic_version` | Alembic | migration 버전 관리 | RDS 생성 확인 | migration 성공 증거 |
| `songs_backup_20260529` | 기존 songs 보존 | 기존 테이블 백업 | RDS 보존 완료 | 삭제하지 않음 |
| `songs_legacy_20260529` | 기존 songs legacy 보존 | 이관 원본 | 301개 보존 완료 | 신규 songs 이관 원본 |

## 5. 마이그레이션 상태

| 항목 | 상태 |
| --- | --- |
| Alembic 사용 여부 | 사용 |
| migration 파일 | `alembic/versions/0001_initial.py` |
| migration 실행 대상 | RDS PostgreSQL |
| migration 실행 결과 | 성공 |
| `alembic_version` | RDS에 생성 확인 |
| Boolean default 문제 | 해결 완료 |

Boolean default 수정:

| 컬럼 | 기존 | 변경 |
| --- | --- | --- |
| `challenges.is_mastered` | `server_default=sa.text("0")` | `server_default=sa.text("false")` |

생성된 migration 테이블:

- `users`
- `songs`
- `song_sections`
- `challenges`
- `feedbacks`
- `badges`
- `user_badges`
- `alembic_version`

주의: 이번 문서 작업에서는 migration을 실행하지 않았다. 위 내용은 완료된 운영 작업 결과를 문서에 반영한 것이다.

## 6. 레포별 판단

### `singrow-api`

- 현재 메인 API 서버다.
- 운영 DB는 RDS PostgreSQL로 연결되었다.
- SQLAlchemy 모델과 Alembic migration 구조를 가진다.
- RDS에 migration이 적용되었고 신규 테이블이 생성되었다.
- 기존 songs 301개 데이터가 신규 `songs` 구조로 이관되었다.
- Swagger/ngrok도 정상 복구되었다.

### `singrow-backend`

- 분석/노래검색/Gemini 피드백용 독립 스크립트/보조 API 성격이다.
- `song_search_api.py`에는 별도 PostgreSQL 연결 코드와 독립 `songs` SQL schema가 있다.
- 현재 `singrow-api` RDS 신규 `songs` 구조와 legacy songs 구조가 정리되었으므로, `singrow-backend`가 계속 별도 DB/테이블을 볼지 통합할지 결정이 필요하다.

### `singrow-frontend`

- DB/RDS 직접 접근 코드가 없다.
- 현재 API 호출부도 아직 없다.
- 최종적으로 RDS가 아니라 `singrow-api`의 HTTP API를 호출하는 구조가 되어야 한다.
- 프론트용 API baseURL, OAuth redirect URL, CORS origin 결정이 필요하다.

## 7. 현재 확인된 리스크/주의사항

1. DB 비밀번호와 전체 `DATABASE_URL`은 절대 Notion/GitHub/카카오톡에 쓰지 않는다.
2. 기존 `songs` 데이터는 301개 이관됐지만 일부 신규 필드는 기본값/임시값이다.
3. `duration_sec`는 현재 0으로 이관되어 실제 곡 길이 보정이 필요하다.
4. `mfcc_fingerprint`는 empty bytea로 이관되어 실제 추천/분석용 데이터 보정이 필요하다.
5. `genre`는 `gender_key` 또는 `difficulty`, 없으면 `legacy`로 임시 매핑되어 서비스 정책에 맞게 재정리 필요하다.
6. `guide_npz_path`는 기존 `ref_npz_path`를 사용했으므로 실제 파일 경로 유효성 확인이 필요하다.
7. ngrok 프로세스가 꺼지면 Swagger 주소가 다시 offline 될 수 있다.
8. 장기 운영에는 ngrok 대신 고정 도메인/ALB/HTTPS 구성이 필요할 수 있다.
9. 프론트 API 호출부는 아직 없어 RDS/API 연동 후에도 프론트 연동 작업은 별도다.
10. 운영 DB schema 변경 시 Alembic으로 이력 관리해야 한다.

## 8. 팀원에게 확인해야 할 질문

1. 이관된 songs의 `duration_sec`는 언제 실제 값으로 채우나요?
2. `mfcc_fingerprint`는 실제 추천 기능에 필요한가요? 필요하면 생성 배치가 있나요?
3. `guide_npz_path`의 경로가 실제 분석 파일 위치와 모두 일치하나요?
4. `genre` 임시 매핑값을 서비스용 장르로 다시 정리할까요?
5. 프론트가 사용할 최종 API baseURL은 ngrok 주소인가요, 별도 운영 도메인인가요?
6. OAuth redirect URL은 어떤 프론트 URL로 설정할까요?
7. ngrok 대신 고정 도메인/ALB/HTTPS를 붙일 계획이 있나요?
8. 운영 DB 비밀번호 교체가 필요한가요?
9. `songs_backup_20260529`, `songs_legacy_20260529`는 언제까지 보존할까요?
10. 앞으로 운영 migration 실행 담당/절차는 어떻게 정하나요?

## 9. Notion용 짧은 결론

현재 `singrow-api`는 기존 RDS `singrow-db-1`의 PostgreSQL DB `singrow`에 연결 완료된 상태다. `DATABASE_URL`은 RDS 기준으로 서버 환경변수에서만 관리하고, `docker-compose.prod.yml`도 SQLite 고정값 대신 서버 환경변수 값을 사용하도록 변경됐다. PostgreSQL 연결을 위해 `psycopg[binary]`가 추가되었고, Alembic migration도 RDS에 성공적으로 적용되어 `users`, `songs`, `song_sections`, `challenges`, `feedbacks`, `badges`, `user_badges`, `alembic_version` 테이블이 생성됐다. 기존 구조의 `songs` 301개는 `songs_backup_20260529`, `songs_legacy_20260529`로 보존한 뒤 신규 `songs` 테이블로 301개 모두 이관했다. 다만 `duration_sec`, `mfcc_fingerprint`, `genre`, `guide_npz_path`는 기본값/매핑값 기반이라 후속 보정이 필요하다. Swagger는 ngrok v3 설치 후 정상 복구되어 `/docs`와 `/openapi.json` 접속이 가능하다.

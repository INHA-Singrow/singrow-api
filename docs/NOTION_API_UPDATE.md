# Singrow API 및 DB/RDS 연동 최종 정리

작성일: 2026-05-29

## 1. 작업 요약

이번 정리는 `singrow-api` 운영 배포 기준으로 API 문서화, Swagger 확인, RDS 연결, Alembic migration, 기존 `songs` 데이터 이관, Swagger/ngrok 복구 결과를 한 번에 볼 수 있도록 정리한 Notion용 문서다.

각 API별 Request/Response 상세 내용은 `docs/NOTION_API_DETAIL_PAGES.md` 기준으로 Notion API 페이지에 반영하면 됩니다.

완료된 작업:

- API 문서화 및 Swagger `/openapi.json` 기준 검증
- 기존 RDS `singrow-db-1` 사용 결정
- EC2에서 RDS PostgreSQL 접속 테스트 완료
- `singrow-api` 서버 환경변수의 `DATABASE_URL`을 RDS PostgreSQL 기준으로 관리
- `docker-compose.prod.yml`에서 SQLite 고정 `DATABASE_URL` 제거 후 서버 환경변수 값 사용
- PostgreSQL driver `psycopg[binary]` 추가
- Docker 이미지 `--no-cache` 재빌드 및 컨테이너 재시작
- Alembic migration 실행 완료
- PostgreSQL Boolean default 호환 문제 수정 후 migration 성공
- RDS에 신규 테이블 생성 확인
- 기존 구조의 `songs` 301개 데이터 백업/legacy 보존 후 신규 `songs` 테이블로 이관
- FastAPI 컨테이너 healthy 확인
- ngrok v3 설치 및 Swagger `/docs`, `/openapi.json` 접속 복구

## 2. 현재 최종 상태

| 항목 | 상태 | 비고 |
| --- | --- | --- |
| API 서버 | 정상 동작 | FastAPI 컨테이너 healthy |
| Swagger | 정상 접속 가능 | `https://duh-tabasco-status.ngrok-free.dev/docs` |
| OpenAPI JSON | 정상 접속 가능 | `https://duh-tabasco-status.ngrok-free.dev/openapi.json` |
| RDS | 연결 완료 | 기존 RDS `singrow-db-1` 사용 |
| DATABASE_URL | RDS PostgreSQL 기준 적용 | 전체 URL/비밀번호는 공유 금지 |
| Docker | prod compose가 서버 환경변수의 `DATABASE_URL` 사용 | 기존 SQLite 고정값 제거 완료 |
| Alembic | migration 실행 완료 | RDS에 `alembic_version` 생성 확인 |
| 기존 songs 데이터 | 301개 확인 | 기존 구조가 신규 migration 구조와 달랐음 |
| 데이터 이관 | 301개 이관 완료 | 새 `songs` count 301, legacy count 301 |
| Swagger 복구 | 완료 | ngrok v3 설치 후 재실행 |
| 프론트 API 호출부 | 아직 없음 | 프론트 연동은 별도 작업 필요 |

## 3. RDS/DB 연결 결과

사용 중인 RDS:

| 항목 | 값 |
| --- | --- |
| RDS 식별자 | `singrow-db-1` |
| DB name | `singrow` |
| DB user | `singrow` |
| RDS endpoint | `singrow-db-1.c054eoe2obxd.us-east-1.rds.amazonaws.com` |
| password | 문서에 절대 표시하지 않음 |

마스킹된 DATABASE_URL 예시:

```text
DATABASE_URL=postgresql+psycopg://singrow:***@singrow-db-1.c054eoe2obxd.us-east-1.rds.amazonaws.com:5432/singrow
```

주의:

- 실제 `DATABASE_URL` 전체 문자열은 Notion, GitHub, 카카오톡에 공유하지 않는다.
- DB password, JWT secret, Google secret도 문서나 채팅에 쓰지 않는다.
- 실제 운영 환경변수 값은 서버에서만 관리하고 문서에는 마스킹 형태만 남긴다.

## 4. 테이블 생성 결과

| 테이블명 | 용도 | 현재 상태 |
| --- | --- | --- |
| `users` | Google OAuth 사용자 정보 | Alembic migration으로 RDS 생성 완료 |
| `songs` | 신규 API용 노래 메타/가이드 정보 | 생성 완료, legacy 데이터 301개 이관 완료 |
| `song_sections` | 노래 구간 정보 | Alembic migration으로 RDS 생성 완료 |
| `challenges` | 챌린지/분석 상태/점수 | Alembic migration으로 RDS 생성 완료 |
| `feedbacks` | 챌린지별 분석 피드백 | Alembic migration으로 RDS 생성 완료 |
| `badges` | 배지 정의 | Alembic migration으로 RDS 생성 완료 |
| `user_badges` | 사용자-배지 매핑 | Alembic migration으로 RDS 생성 완료 |
| `alembic_version` | Alembic migration 적용 버전 | migration 성공 후 생성 확인 |
| `songs_backup_20260529` | 기존 `songs` 보존용 백업 | 기존 테이블 삭제 대신 보존 |
| `songs_legacy_20260529` | 기존 songs 301개 legacy 보존 | 이관 원본 데이터 보존 |

## 5. 기존 songs 데이터 이관 결과

이관 배경:

- 기존 RDS에는 이미 구조가 다른 `songs` 테이블이 있었다.
- 기존 `songs`에는 데이터 301개가 있었다.
- 신규 Alembic migration의 `songs` 테이블은 `duration_sec`, `mfcc_fingerprint`, `genre`, `guide_npz_path` 등 신규 API용 컬럼을 가진다.
- 기존 `songs` 구조와 신규 `songs` 구조가 달라 직접 그대로 사용할 수 없어 이관이 필요했다.

보존 방식:

- 기존 테이블은 삭제하지 않았다.
- 기존 데이터를 아래 테이블로 보존했다.
  - `songs_backup_20260529`
  - `songs_legacy_20260529`

이관 결과:

| 항목 | 결과 |
| --- | ---: |
| 기존 songs 데이터 | 301개 |
| `songs_legacy_20260529` count | 301개 |
| 신규 `songs` count | 301개 |
| count 검증 | 완료 |

신규 필드 처리:

| 신규 컬럼 | 이관 처리 방식 | 후속 보정 필요 여부 |
| --- | --- | --- |
| `duration_sec` | `0` 기본값 | 실제 곡 길이로 보정 필요 |
| `mfcc_fingerprint` | empty bytea | 실제 추천/분석용 fingerprint 보정 필요 |
| `guide_npz_path` | 기존 `ref_npz_path` 값 사용 | 경로 실제 존재 여부 확인 필요 |
| `genre` | 기존 `gender_key` 또는 `difficulty`, 없으면 `legacy` | 서비스용 장르 체계 재정의 필요 |

후속 보정 필요 항목:

- `duration_sec`가 0인 곡의 실제 길이 채우기
- `mfcc_fingerprint` 실제 생성/저장 여부 결정
- `guide_npz_path`가 실제 분석 파일 경로와 맞는지 검증
- `genre`에 임시로 들어간 `gender_key`/`difficulty`/`legacy` 값을 서비스 정책에 맞게 재정리
- 신규 `songs.id`와 프론트/분석 쪽에서 사용할 song id 체계 최종 확인

## 6. 수정된 설정/코드성 파일

아래 파일들은 운영 RDS 연결과 migration 성공을 위해 수정된 것으로 확인된다. 문서에는 secret 값을 남기지 않는다.

| 파일 | 변경 내용 | 비고 |
| --- | --- | --- |
| 서버 환경변수 | `DATABASE_URL`을 RDS PostgreSQL 기준으로 관리 | `.env` 내용과 전체 값/비밀번호는 커밋/공유 금지 |
| `docker-compose.prod.yml` | `DATABASE_URL=${DATABASE_URL}` 사용 | 기존 `sqlite:////app/data/voicerecom.db` 고정 제거 |
| `requirements.txt` | `psycopg[binary]` 추가 | PostgreSQL 연결용 |
| `alembic/versions/0001_initial.py` | `is_mastered` default를 PostgreSQL 호환값으로 수정 | `server_default=sa.text("false")` |
| `docs/*.md` | API/RDS/migration/songs 이관/Swagger 복구 결과 문서화 | Notion 공유용 포함 |

Boolean default 수정:

| 항목 | 기존 | 변경 |
| --- | --- | --- |
| `challenges.is_mastered` server default | `sa.text("0")` | `sa.text("false")` |

## 7. Swagger 복구 결과

복구 내용:

- EC2에 ngrok이 설치되어 있지 않아 Swagger가 잠시 offline 상태였다.
- ngrok v3 설치 후 재실행했다.
- FastAPI `/docs` 접속이 정상 복구되었다.
- `/openapi.json`도 접속 가능하다.

현재 Swagger 주소:

- `https://duh-tabasco-status.ngrok-free.dev/docs`
- `https://duh-tabasco-status.ngrok-free.dev/openapi.json`

ngrok 실행 관련 주의:

- 기존 `--domain` 옵션은 deprecated 경고가 있었다.
- 추후에는 `--url` 사용 권장.

권장 실행 명령:

```bash
ngrok http --url=duh-tabasco-status.ngrok-free.dev 8000
```

## 8. 남은 주의사항

1. DB 비밀번호는 Notion, GitHub, 카카오톡에 절대 노출하지 않는다.
2. `DATABASE_URL` 전체 문자열도 공유하지 않는다.
3. 문서에는 반드시 마스킹된 URL만 사용한다.
4. 기존 songs 이관 시 `duration_sec`는 `0` 기본값이므로 추후 보정이 필요하다.
5. 기존 songs 이관 시 `mfcc_fingerprint`는 empty bytea이므로 실제 추천/분석에 쓰려면 보정이 필요하다.
6. `guide_npz_path`는 기존 `ref_npz_path`를 사용했으므로 실제 파일 경로 유효성 검증이 필요하다.
7. `genre`는 임시 매핑값이므로 서비스 표시용으로 재정리해야 할 수 있다.
8. ngrok 프로세스가 꺼지면 Swagger 주소도 다시 offline 될 수 있다.
9. 프론트 API 호출부가 아직 없으면 프론트 연동은 별도 작업이 필요하다.
10. 운영에서는 장기적으로 ngrok 대신 고정 도메인/ALB/HTTPS 구성이 필요할 수 있다.

## 9. 팀원 확인 필요 항목

1. 이관된 songs의 기본값 필드(`duration_sec`, `mfcc_fingerprint`, `genre`)를 언제/어떻게 보정할지.
2. 프론트가 사용할 최종 API baseURL을 ngrok 주소로 둘지, 별도 운영 도메인으로 둘지.
3. OAuth redirect URL을 현재 프론트 주소에 맞게 바꿀지.
4. ngrok 대신 고정 도메인/ALB/HTTPS를 붙일지.
5. 운영 DB 비밀번호 교체가 필요한지.
6. `guide_npz_path` 값이 실제 분석 파일 경로와 모두 맞는지.
7. 기존 `songs_legacy_20260529`와 `songs_backup_20260529`를 언제까지 보존할지.
8. 프론트 연동 전 `/api/v1/user/me` 같은 사용자 정보 API를 추가할지.

## 10. Notion에 붙일 최종 요약

현재 `singrow-api`는 기존 RDS `singrow-db-1`의 PostgreSQL DB `singrow`에 연결되도록 운영 설정이 변경되었고, EC2에서 RDS 접속 테스트까지 완료된 상태다. `docker-compose.prod.yml`은 더 이상 SQLite 고정값을 쓰지 않고 서버 환경변수의 `DATABASE_URL`을 사용한다. PostgreSQL 연결을 위해 `psycopg[binary]`가 추가되었고, Boolean default 문제를 수정한 뒤 Alembic migration이 RDS에 성공적으로 적용되었다. RDS에는 `users`, `songs`, `song_sections`, `challenges`, `feedbacks`, `badges`, `user_badges`, `alembic_version` 테이블이 생성되었다. 기존 구조의 `songs` 301개 데이터는 삭제하지 않고 `songs_backup_20260529`, `songs_legacy_20260529`로 보존한 뒤 신규 `songs` 테이블로 301개 모두 이관했다. 다만 `duration_sec`, `mfcc_fingerprint`, `genre` 등 신규 필드는 기본값/임시 매핑값이므로 후속 보정이 필요하다. Swagger는 ngrok v3 설치 후 `https://duh-tabasco-status.ngrok-free.dev/docs`와 `/openapi.json`에서 정상 접속 가능하다.

## 11. Notion API 문제점 구현 완료 정리

점검 기준: 2026-05-29 현재 `singrow-api` 코드와 Swagger/OpenAPI schema 기준.

| 문제점 | 현재 상태 | 판정 | 후속 |
| --- | --- | --- | --- |
| 노래 정보 반환 API에 이미지 URL 누락 | `songs.cover_image_url` 컬럼과 `SongPublic.cover_image_url` 추가. 목록/상세/추천/last-practice/history song 객체에 반영 | 완료 | 실제 이미지 값 품질 보정 필요 |
| 음성 기반 추천 결과에 추천 이유 누락 | 추천 item에 `score`, `reason`, `match_reason`, `pitch_range_match`, `difficulty_match`, `analysis_status` 추가 | 완료 | 실제 알고리즘은 아직 `stub` |
| 마지막 연습곡 조회 API | `GET /api/v1/songs/last-practice` 구현됨. `HTTPBearer` 인증 필요. `song.cover_image_url` 포함 | 완료 | 프론트 호출 구현 필요 |
| 업로드 field명 | 추천/챌린지 모두 multipart key를 `voice_file`로 통일 | 완료 | 프론트 FormData도 동일 key 사용 |
| 프론트 실제 호출 여부 | `singrow-frontend` API 호출부는 아직 없음 | 프론트 확인 필요 | 별도 구현 필요 |

### 노래 API 200 response 예시

`GET /api/v1/songs`

```json
{
  "items": [
    {
      "id": 1,
      "title": "song title",
      "artist": "artist name",
      "youtube_video_id": "AXx3pu6YQmQ",
      "cover_image_url": "https://img.youtube.com/vi/AXx3pu6YQmQ/hqdefault.jpg",
      "duration_sec": 0,
      "genre": "legacy"
    }
  ],
  "pagination": {
    "page": 1,
    "size": 20,
    "total": 301,
    "has_next": true
  }
}
```

`POST /api/v1/songs/recommend`

```json
{
  "items": [
    {
      "song": {
        "id": 1,
        "title": "song title",
        "artist": "artist name",
        "youtube_video_id": "AXx3pu6YQmQ",
        "cover_image_url": "https://img.youtube.com/vi/AXx3pu6YQmQ/hqdefault.jpg",
        "duration_sec": 0,
        "genre": "legacy"
      },
      "score": 0.82,
      "reason": "업로드한 음성과 곡의 음역/난이도 특성이 유사하여 추천되었습니다.",
      "match_reason": "voice_stub_match",
      "pitch_range_match": "unknown",
      "difficulty_match": "legacy",
      "analysis_status": "stub"
    }
  ],
  "method": "stub"
}
```

`GET /api/v1/songs/{song_id}`

```json
{
  "id": 1,
  "title": "song title",
  "artist": "artist name",
  "youtube_video_id": "AXx3pu6YQmQ",
  "cover_image_url": "https://img.youtube.com/vi/AXx3pu6YQmQ/hqdefault.jpg",
  "duration_sec": 0,
  "genre": "legacy",
  "sections": [
    {
      "id": 1,
      "start_time_sec": 0,
      "end_time_sec": 30,
      "label": "verse"
    }
  ]
}
```

`GET /api/v1/songs/last-practice`

```json
{
  "song": {
    "id": 1,
    "title": "song title",
    "artist": "artist name",
    "youtube_video_id": "AXx3pu6YQmQ",
    "cover_image_url": "https://img.youtube.com/vi/AXx3pu6YQmQ/hqdefault.jpg",
    "duration_sec": 0,
    "genre": "legacy"
  },
  "last_challenge_id": 10
}
```

마지막 연습곡이 없으면 `song`, `last_challenge_id`는 `null`일 수 있다.

### FormData key

추천과 챌린지 업로드 모두 Swagger 기준 multipart key는 `voice_file`이다.

```ts
const formData = new FormData();
formData.append("voice_file", file);
```

### response key 의미

| key | 의미 | 프론트 사용 가능 여부 |
| --- | --- | --- |
| `id` | 신규 `songs` 테이블의 정수 PK | 사용 가능 |
| `title` | 노래 제목 | 사용 가능 |
| `artist` | 아티스트명 | 사용 가능 |
| `youtube_video_id` | 유튜브 iframe/player 구성에 사용할 video id. 추출 실패 시 `null` | 사용 가능 |
| `cover_image_url` | 노래 카드/상세 화면 커버 이미지 URL. 없으면 `null` | 사용 가능, 값 보정 필요 |
| `duration_sec` | 곡 길이 초 단위. 이관 데이터는 현재 0 기본값 | 부분 사용 가능, 보정 필요 |
| `genre` | 장르/legacy 매핑값. 이관 시 `gender_key` 또는 `difficulty`, 없으면 `legacy` | 부분 사용 가능, 정책 정리 필요 |
| `sections` | 노래 상세의 구간 목록 | 사용 가능 |
| `pagination` | 목록 pagination 정보 | 사용 가능 |
| `method` | 추천 알고리즘 식별자. 현재 `stub` | 디버그용 사용 가능 |
| `score` | 추천 매칭 점수. 현재 stub 산출값 | 표시 가능, 실제 알고리즘 연결 필요 |
| `reason` | 사용자에게 보여줄 추천 이유 | 표시 가능, 현재 stub 문구 |
| `match_reason` | 추천 근거 코드 | 사용 가능 |
| `pitch_range_match` | 음역대 매칭 상태 | 사용 가능, 현재 `unknown` |
| `difficulty_match` | 난이도 매칭 상태 | 사용 가능, 현재 `genre` 또는 `legacy` |
| `analysis_status` | 추천 분석 상태 | 현재 `stub` |
| `last_challenge_id` | 사용자의 마지막 챌린지 id | 이어하기 버튼 등에 사용 가능 |

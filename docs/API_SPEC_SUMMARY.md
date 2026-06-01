# API Spec Summary

작성일: 2026-05-29

## 빠른 결론

운영/ngrok Swagger `/openapi.json` 기준으로 `singrow-api` 핵심 API 15개를 재검증했다. 기존 문서의 endpoint 목록과 모두 일치하며, 새로 추가된 Swagger API는 없다. `singrow-backend`는 분석/노래 검색/Gemini 피드백용 독립 FastAPI 스크립트와 실험 코드 묶음이라 `singrow-api` Swagger에는 포함되지 않는다. `singrow-frontend`는 아직 API 호출이 전혀 없어 실제 연동 상태는 0%에 가깝다.

DB/RDS 상태도 최신화되었다. 현재 `singrow-api`는 기존 RDS `singrow-db-1`의 PostgreSQL DB `singrow`에 연결되었고, Alembic migration과 기존 `songs` 301개 데이터 이관이 완료된 상태다. Swagger도 ngrok v3 재실행 후 `/docs`, `/openapi.json` 접속이 정상 복구되었다.

## Swagger 검증 결과

| 항목 | 결과 |
| --- | ---: |
| Swagger 기준 전체 API | 15개 |
| 기존 문서와 일치한 API | 15개 |
| 새로 추가한 Swagger API | 0개 |
| Swagger에는 없지만 코드 기준 문서에 남긴 API | `singrow-backend` 독립 endpoint 8개 |
| request/response 보정 항목 | `cover_image_url`, 추천 metadata, multipart `voice_file`, OAuth `200 {}` vs runtime redirect |
| Swagger `/docs` 접속 | 정상 |
| Swagger `/openapi.json` 접속 | 정상 |

## DB/RDS 연동 결과

| 항목 | 상태 |
| --- | --- |
| RDS | 기존 `singrow-db-1` 사용 |
| DB name | `singrow` |
| DB user | `singrow` |
| DATABASE_URL | RDS PostgreSQL 기준 적용 완료. 전체 값/비밀번호 문서화 금지 |
| 마스킹 예시 | `postgresql+psycopg://singrow:***@singrow-db-1.c054eoe2obxd.us-east-1.rds.amazonaws.com:5432/singrow` |
| Docker prod | 서버 환경변수의 `DATABASE_URL` 사용 |
| PostgreSQL driver | `psycopg[binary]` 추가 |
| Alembic migration | RDS 적용 완료 |
| 생성 확인 테이블 | `users`, `songs`, `song_sections`, `challenges`, `feedbacks`, `badges`, `user_badges`, `alembic_version` |
| 기존 songs 보존 | `songs_backup_20260529`, `songs_legacy_20260529` |
| songs 이관 | 기존 301개를 신규 `songs`로 이관 완료 |

## 레포별 현재 상태

| 레포 | 상태 |
| --- | --- |
| `singrow-frontend` | React/Vite 템플릿. API 호출, env, 로그인 callback, token 처리 없음 |
| `singrow-api` | FastAPI 통합 서버. OAuth/JWT, songs, challenges, history, stats 제공 |
| `singrow-backend` | 독립 분석/검색/피드백 API와 음성 분석 파이프라인. 통합 서버와 endpoint/field가 다름 |

## 핵심 기능별 endpoint

| 기능 | 현재 사용 가능한 endpoint | 인증 | 상태 |
| --- | --- | --- | --- |
| 로그인 | `GET /api/v1/oauth2/authorization/google` | No | 백엔드 있음, 프론트 없음 |
| OAuth callback | `GET /api/v1/oauth2/callback/google` | No | token을 URL fragment로 전달 |
| 로그아웃 | `POST /api/v1/auth/logout` | Yes | 서버 token 폐기 아님 |
| 사용자 정보 | 없음 | Yes | API 누락 |
| 사용자 통계 | `GET /api/v1/user/stats` | Yes | 있음. `total_practice_time_sec`는 0 |
| 노래 목록/검색 | `GET /api/v1/songs` | No | 있음 |
| 노래 상세 | `GET /api/v1/songs/{song_id}` | No | 있음 |
| 노래 추천 | `POST /api/v1/songs/recommend` | No | 있음. 현재 stub. FormData field는 `voice_file`, 응답에 추천 metadata 포함 |
| 챌린지 생성/업로드 | `POST /api/v1/songs/{song_id}/challenges` | Yes | 있음. FormData field는 `voice_file` |
| 분석 상태 조회 | `GET /api/v1/challenges/{challenge_id}/status` | Yes | 있음 |
| 분석 결과 조회 | `GET /api/v1/challenges/{challenge_id}/feedback` | Yes | 있음. 결과와 피드백 통합 |
| 피드백 조회 | `GET /api/v1/challenges/{challenge_id}/feedback` | Yes | 있음 |
| 히스토리 | `GET /api/v1/history/songs` | Yes | 있음 |
| 곡별 피드백 이력 | `GET /api/v1/history/songs/{song_id}/feedbacks` | Yes | 있음 |
| 곡별 점수 추이 | `GET /api/v1/history/songs/{song_id}/scores` | Yes | 있음 |

## OAuth 요약

- 프론트 로그인 버튼이 호출해야 할 endpoint: `GET /api/v1/oauth2/authorization/google`.
- 백엔드 Google OAuth 시작 endpoint: 동일.
- Google callback endpoint: `GET /api/v1/oauth2/callback/google`.
- Swagger response: OAuth 시작/callback 모두 `200` 빈 schema.
- 로그인 성공 redirect URL: `FRONTEND_REDIRECT_URL`, 기본 `http://localhost:8080/auth/callback`.
- access token: 발급함.
- refresh token: 발급하지 않음.
- token 전달 위치: response body/query/cookie가 아니라 URL fragment.
- token key: `token`, `token_type`, `expires_in`.
- Authorization header: `Bearer <token>`.
- 프론트 token 읽기/저장: 구현 없음.
- 로그인 실패 처리: 프론트 없음. 백엔드는 OAuthError를 401, OAuth 미설정을 503으로 반환.

## 숫자 요약

| 항목 | 개수 |
| --- | ---: |
| 프론트에서 발견한 API 호출 | 0 |
| Swagger 기준 `singrow-api` API | 15 |
| `singrow-backend`에서 발견한 독립 API | 8 |
| 백엔드/API 전체 발견 API | 23 |
| 프론트 실제 호출 기준 일치 API | 0 |
| 프론트 실제 호출 기준 누락 API | 0 |
| 프론트 미구현으로 미사용 상태인 백엔드/API | 23 |

## 담당별 우선 작업

| 담당 | 우선 작업 |
| --- | --- |
| frontend | `apiClient`, `VITE_API_BASE_URL`, OAuth callback route, token 저장, Bearer header 적용 |
| api | CORS origin 확인, `/user/me` 추가 여부 결정, stats 연습시간 구현 여부 결정 |
| backend | 독립 분석 API를 계속 운영할지, `singrow-api` vendor/integration만 유지할지 결정 |
| 확인필요 | 프론트 dev port, 운영 URL, OAuth redirect URL, refresh token 필요 여부 |

## 오늘 바로 확인해야 할 핵심 이슈

1. 이관된 songs의 `duration_sec`, `mfcc_fingerprint`, `genre`, `guide_npz_path` 후속 보정 범위.
2. 프론트 baseURL/env를 현재 ngrok 주소로 둘지, 고정 운영 도메인으로 둘지.
3. 로그인 성공 redirect URL이 실제 프론트 주소와 맞는지.
4. CORS에 실제 프론트 origin이 포함되어 있는지.
5. token 전달 방식을 URL fragment로 유지할지.
6. 챌린지 생성/업로드 API의 multipart field명은 `voice_file`로 통일됐다.
7. 분석 결과 조회와 피드백 조회를 모두 `/api/v1/challenges/{challenge_id}/feedback`으로 쓸지.
8. `/api/v1/user/me` 같은 사용자 정보 API를 추가할지.
9. ngrok 대신 고정 도메인/ALB/HTTPS를 붙일지.
10. 운영 DB 비밀번호 교체가 필요한지.

## Swagger 검증 후 핵심 변경사항

1. `/openapi.json` 기준 endpoint 15개가 기존 문서와 모두 일치함을 반영했다.
2. Swagger에 새로 나타난 API는 없다.
3. 기존 문서의 `singrow-api` API 중 Swagger 미노출 API도 없다.
4. `singrow-backend` endpoint 8개는 Swagger 미노출이지만 별도 앱 코드 기준 참고 항목으로 유지한다.
5. 추천/챌린지 multipart request field를 코드와 Swagger 모두 `voice_file`로 통일했다.
6. Google OAuth endpoint는 Swagger상 `200` 빈 schema이나 코드 기준 redirect/token fragment flow라는 점을 명시했다.
7. RDS PostgreSQL 연결, Alembic migration, songs 301개 이관 완료 상태를 반영했다.
8. Swagger `/docs`, `/openapi.json` 복구 완료 상태를 반영했다.

## Notion API 이슈 재점검 요약

점검 기준: 2026-05-29 운영 ngrok `/openapi.json`과 현재 코드 기준.

| 항목 | 판정 | 근거 | 다음 조치 |
| --- | --- | --- | --- |
| 노래 이미지 URL | 완료 | `SongPublic`에 `cover_image_url` 추가. 목록/상세/추천/last-practice/history의 song 객체에 공통 반영 | 기존 데이터 값 보정 필요 |
| 추천 이유/점수 | 완료 | `SongRecommendationItem`에 `score`, `reason`, `match_reason`, `pitch_range_match`, `difficulty_match`, `analysis_status` 추가 | 실제 알고리즘은 아직 stub |
| 마지막 연습곡 API | 해결 완료 | `GET /api/v1/songs/last-practice`, `HTTPBearer`, `LastPracticeResponse` 확인 | 프론트 호출 구현 필요 |
| 프론트 실제 호출 | 프론트 확인 필요 | `singrow-frontend` API 호출부 0개 | API client 구현 필요 |
| Swagger 성공 응답 | 해결 완료 | songs 관련 200 response schema 확인 완료 | Notion 공유 가능 |

### songs 관련 성공 응답 핵심

| API | 200 response key | 부족한 key |
| --- | --- | --- |
| `GET /api/v1/songs` | `items[].id`, `title`, `artist`, `youtube_video_id`, `cover_image_url`, `duration_sec`, `genre`, `pagination` | 프론트에는 URL 대신 video id 제공 |
| `POST /api/v1/songs/recommend` | `items[].song`, `score`, `reason`, `match_reason`, `pitch_range_match`, `difficulty_match`, `analysis_status`, `method` | 실제 분석은 아직 `stub` |
| `GET /api/v1/songs/{song_id}` | `id`, `title`, `artist`, `youtube_video_id`, `cover_image_url`, `duration_sec`, `genre`, `sections[]` | 프론트는 `youtube_video_id`로 iframe/player 구성 |
| `GET /api/v1/songs/last-practice` | `song.cover_image_url`, `last_challenge_id` | 프론트 호출 구현 필요 |

### 완료 및 후속 보정

1. `songs.cover_image_url` nullable 컬럼과 `SongPublic.cover_image_url` response key를 추가했다.
2. 새 migration `0002_add_cover_image_url_to_songs.py`에서 YouTube video id 추출이 가능한 행은 `https://img.youtube.com/vi/{video_id}/hqdefault.jpg`로 채운다.
3. 추천 응답을 `items: [{ song, score, reason, match_reason, pitch_range_match, difficulty_match, analysis_status }]` 형태로 확장했다.
4. 실제 추천 알고리즘은 아직 `stub`이므로 `analysis_status: "stub"`과 `method: "stub"`로 표시한다.
5. 프론트는 `last-practice`를 홈/마이페이지의 “최근 연습 이어하기”에 사용할 수 있으나 현재 호출 구현은 없다.
6. Swagger 응답 스키마에서 노래 객체는 `youtube_url` 대신 `youtube_video_id`를 반환하도록 정리했다.
7. 챌린지 피드백 상세 응답은 `scores.overall/pitch/rhythm/breath`, `feedback.singrow_point`, `feedback.section_feedbacks[].category`, `pitch_graph`, `previous_comparison.overall/categories` 기준으로 정리했다.

# Frontend/Backend API Cross Check

작성일: 2026-05-29

## 요약

- 프론트 실제 API 호출: 0개.
- Swagger 기준 `singrow-api` API: 15개.
- `singrow-backend` 독립 FastAPI endpoint: 8개.
- 프론트 실제 호출 기준 일치 API: 0개.
- 프론트 실제 호출 기준 누락 API: 0개. 단, 이는 프론트 호출부가 없어서 비교 대상이 없다는 의미다.
- 제품 핵심 기능 기준으로는 프론트 구현이 전반적으로 비어 있고, 백엔드/API 구현과 연결되지 않았다.

Swagger `/openapi.json` 재검증 결과 기존 문서의 `singrow-api` endpoint 15개와 모두 일치했다. 새로 추가된 Swagger API는 없고, 문서에 있던 `singrow-api` API 중 Swagger 미노출 API도 없다.

## 레포별 역할 대조

| 레포 | 확인된 역할 | 주요 파일 | 비고 |
| --- | --- | --- | --- |
| `singrow-frontend` | 아직 UI/API 연동 미구현 | `src/App.tsx` | API 호출부 0개 |
| `singrow-api` | 통합 FastAPI 서버 | `app/main.py`, `app/routers/*`, `app/schemas/*` | 인증, 노래, 챌린지, 히스토리, 통계 |
| `singrow-backend` | 분석/검색/피드백 실험 또는 보조 API | `singrow_analysis_api.py`, `song_search_api.py`, `gemini_feedback_api.py` | `singrow-api`와 별도 앱. 일부 분석 코드는 vendor로 흡수된 것으로 보임 |

## 기능별 프론트 요구와 API 구현 대조

| 기능 | 프론트 파일 | 프론트 기대 endpoint | 프론트 기대 request | 프론트 기대 response key | 백엔드 실제 endpoint | 백엔드 실제 response key | 일치 여부 | 문제점 | 수정 필요 담당 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 로그인 시작 | 없음 | 추가 확인 필요 | 없음 | redirect | `GET /api/v1/oauth2/authorization/google` | Google redirect | 비교 불가 | 프론트 버튼/호출 없음 | frontend |
| OAuth callback | 없음 | `/auth/callback` 가능성 | URL fragment | `token`, `token_type`, `expires_in` | `GET /api/v1/oauth2/callback/google` 후 `FRONTEND_REDIRECT_URL#...` | `token`, `token_type`, `expires_in` | 불일치 | 프론트 callback route 없음. redirect 기본 포트 8080 | frontend/api |
| 로그아웃 | 없음 | 추가 확인 필요 | Bearer token | `status`, `user_id` | `POST /api/v1/auth/logout` | `status`, `user_id` | 비교 불가 | 프론트 호출 없음. refresh token 폐기 아님 | frontend/확인필요 |
| 사용자 정보 | 없음 | 추가 확인 필요 | Bearer token | `id`, `email`, `nickname`, `profile_image_url` | 없음 | 없음 | 누락 | `UserPublic` schema는 있으나 `/user/me` 라우터 없음 | api |
| 사용자 통계 | 없음 | 추가 확인 필요 | Bearer token | 통계 key | `GET /api/v1/user/stats` | `total_challenges`, `total_practice_time_sec`, `mastered_songs_count`, `attempting_songs_count`, `current_streak_days`, `best_total_score`, `average_total_score` | 비교 불가 | 프론트 호출 없음. practice time은 항상 0 | frontend/api |
| 노래 목록/검색 | 없음 | 추가 확인 필요 | `q`, `page`, `size` | `items`, `pagination` | `GET /api/v1/songs` | `items`, `pagination` | 비교 불가 | 프론트 호출 없음 | frontend |
| 노래 상세 | 없음 | 추가 확인 필요 | `song_id` | `sections` 포함 song detail | `GET /api/v1/songs/{song_id}` | `id`, `title`, `artist`, `youtube_video_id`, `cover_image_url`, `duration_sec`, `genre`, `sections` | 비교 불가 | 프론트 호출 없음 | frontend |
| 노래 추천 | 없음 | 추가 확인 필요 | multipart `voice_file` | `items`, `method` | `POST /api/v1/songs/recommend` | `items`, `method` | 비교 불가 | Swagger 기준 field는 `voice_file`. 백엔드 추천은 stub. 인증 불필요 | frontend/api |
| 마지막 연습곡 | 없음 | 추가 확인 필요 | Bearer token | `song`, `last_challenge_id` | `GET /api/v1/songs/last-practice` | `song`, `last_challenge_id` | 비교 불가 | 프론트 호출 없음 | frontend |
| 챌린지 생성/업로드 | 없음 | 추가 확인 필요 | multipart `voice_file`, `mode` | `challenge_id`, `status`, `attempt_no` | `POST /api/v1/songs/{song_id}/challenges` | `challenge_id`, `status`, `attempt_no` | 비교 불가 | Swagger 기준 field는 `voice_file`. 코드 alias 의도 `voiceFile`과 실제 노출값 확인 필요 | frontend/api |
| 분석 상태 조회 | 없음 | 추가 확인 필요 | `challenge_id` | `status`, `progress_percent`, `step_message`, `fail_reason` | `GET /api/v1/challenges/{challenge_id}/status` | 동일 | 비교 불가 | 프론트 polling 없음 | frontend |
| 분석 결과 조회 | 없음 | 추가 확인 필요 | `challenge_id` | `scores`, `feedback`, `pitch_graph` | `GET /api/v1/challenges/{challenge_id}/feedback` | `scores.overall/pitch/rhythm/breath`, `feedback.singrow_point`, `feedback.section_feedbacks`, `pitch_graph`, `previous_comparison` | 비교 불가 | endpoint 이름은 `feedback`. `/result` 없음 | frontend/확인필요 |
| 피드백 조회 | 없음 | 추가 확인 필요 | `challenge_id` | `summary`, 영역별 피드백 | `GET /api/v1/challenges/{challenge_id}/feedback` | `feedback.singrow_point`, `feedback.section_feedbacks[].category/message` | 비교 불가 | Gemini 원천 key를 프론트용 key로 변환 | frontend/api |
| 히스토리 | 없음 | 추가 확인 필요 | `status`, `sort`, `page`, `size` | `items`, `pagination` | `GET /api/v1/history/songs` | `items[].song`, `best_score`, `last_attempt_at`, `total_attempts`, `is_mastered` | 비교 불가 | 프론트 화면 요구 없음 | frontend |
| 곡별 피드백 이력 | 없음 | 추가 확인 필요 | `song_id`, pagination | `items`, `pagination` | `GET /api/v1/history/songs/{song_id}/feedbacks` | `challenge_id`, `attempt_no`, `completed_at`, `scores`, `summary` | 비교 불가 | 프론트 화면 요구 없음 | frontend |
| 사용자 점수 추이 | 없음 | 추가 확인 필요 | `song_id`, `limit` | score series | `GET /api/v1/history/songs/{song_id}/scores` | `song_id`, `items[].attempt_no`, `pitch`, `rhythm`, `breath`, `total` | 비교 불가 | 프론트 그래프 요구 없음 | frontend |

## Google OAuth 크로스체크

| 항목 | 프론트 구현 | `singrow-api` 구현 | 일치 여부 | 메모 |
| --- | --- | --- | --- | --- |
| 로그인 버튼 호출 endpoint | 없음 | `GET /api/v1/oauth2/authorization/google` | 불일치 | 프론트 구현 필요 |
| OAuth 시작 endpoint | 없음 | `/api/v1/oauth2/authorization/google` | 백엔드만 존재 | Swagger response는 `200` 빈 schema, 코드 기준 redirect |
| Google callback endpoint | 없음 | `/api/v1/oauth2/callback/google` | 백엔드만 존재 | Swagger response는 `200` 빈 schema, 코드 기준 프론트 redirect |
| 로그인 성공 redirect URL | 없음 | `FRONTEND_REDIRECT_URL`, 기본 `http://localhost:8080/auth/callback` | 불일치 | 프론트 route 없음 |
| access token 발급 | 없음 | 있음, JWT | 백엔드만 존재 | `sub=user.id`, `email`, `iat`, `exp`, `iss` |
| refresh token 발급 | 없음 | 없음 | 없음 | refresh flow 필요 여부 확인 |
| token 전달 위치 | 없음 | URL fragment | 불일치 | body/query/cookie 아님 |
| token 저장 위치 | 없음 | 백엔드 관여 없음 | 불일치 | 프론트 결정 필요 |
| Authorization header | 없음 | `Bearer <token>` 요구 | 불일치 | 공통 client 필요 |
| 로그인 실패 처리 | 없음 | OAuthError -> 401, 설정 누락 -> 503 | 불일치 | 프론트 에러 화면 없음 |

## `singrow-api`와 `singrow-backend` 관계

| 기능 | `singrow-api` | `singrow-backend` | 관계/판정 |
| --- | --- | --- | --- |
| 노래 목록/검색 | `GET /api/v1/songs` | `GET /songs/search` in 2개 파일 | 중복. `singrow-api`는 내부 DB `songs`, backend는 JSON mapping 또는 PostgreSQL `songs` |
| 노래 상세 | `GET /api/v1/songs/{song_id}` | `GET /songs/{song_id}` in `song_search_api.py` | 중복이나 id 형식/response key 다름 |
| 노래 추천 | `POST /api/v1/songs/recommend`, stub | README/`compare.py` MFCC 추천 로직 | `singrow-api` 추천은 실제 분석 미연결 |
| 챌린지 생성 | `POST /api/v1/songs/{song_id}/challenges` | 없음 | `singrow-api`에만 있음 |
| 음성 파일 업로드 | Swagger 기준 챌린지 생성에서 `voice_file` | `POST /analysis`에서 `audio` | field명/flow 다름. 코드 alias 의도 `voiceFile`도 확인 필요 |
| 분석 상태 조회 | `GET /api/v1/challenges/{id}/status` | 없음 | `singrow-api`에만 있음 |
| 분석 결과 조회 | `GET /api/v1/challenges/{id}/feedback` | `POST /analysis` 즉시 결과 | flow 다름. API 서버는 비동기-like 저장 후 조회 |
| 피드백 생성/조회 | 저장된 feedback 조회. Gemini 모드는 service 내부 | `POST /feedback/gemini` | 독립 endpoint는 `singrow-api`에 외부 노출되지 않음 |
| 히스토리 | `GET /api/v1/history/...` | 없음 | `singrow-api`에만 있음 |
| 사용자 통계 | `GET /api/v1/user/stats` | 없음 | `singrow-api`에만 있음 |
| Google OAuth 로그인 | 있음 | 없음 | `singrow-api`에만 있음 |
| JWT 인증 | 있음 | 없음 | `singrow-api`에만 있음 |

## 백엔드에는 있는데 프론트에서 안 쓰는 API

프론트 호출부가 없으므로 아래 23개 endpoint가 모두 프론트 미사용 상태다.

- `singrow-api` Swagger 15개 전체.
- `singrow-backend` 독립 endpoint 8개 전체.

## Swagger 대조 결과

| 항목 | 결과 |
| --- | ---: |
| Swagger 기준 전체 API | 15개 |
| 기존 문서와 일치한 API | 15개 |
| Swagger에는 있는데 문서에 없던 API | 0개 |
| 문서에는 있으나 Swagger에는 없는 `singrow-api` API | 0개 |
| 코드 기준 참고로 남긴 Swagger 미노출 API | `singrow-backend` 독립 endpoint 8개 |
| request/response 보정 항목 | multipart `voice_file`, OAuth `200 {}` vs runtime redirect |

## 오늘 바로 확인해야 할 핵심 이슈

1. 프론트가 실제로 `singrow-api`만 바라볼지, `singrow-backend` 독립 API도 직접 호출할지 결정해야 한다.
2. OAuth redirect URL과 프론트 dev port가 맞지 않는다.
3. 프론트 token 저장/Authorization header 로직이 없다.
4. 사용자 기본 정보 API가 없다.
5. 노래 추천은 stub이라 실제 음성 기반 추천이라고 보기 어렵다.
6. 챌린지 업로드와 standalone 분석 API의 field명이 Swagger 기준 `voice_file` vs backend `audio`로 다르다. 코드 alias 의도 `voiceFile`도 확인 필요하다.
7. 분석 결과 endpoint 명칭과 화면 요구의 `result/analysis/feedback` 용어를 합의해야 한다.
8. history, feedback, stats response key를 UI 디자인과 다시 맞춰야 한다.
9. `singrow-backend` Dockerfile이 `mainAPI.py:app`을 실행하지만 해당 파일은 확인되지 않는다.
10. Swagger 기준으로는 endpoint 15개가 확인됐지만, OAuth redirect와 multipart field명은 실제 브라우저/FormData 요청으로 한 번 더 확인해야 한다.

# API Gap Report

작성일: 2026-05-29

## 핵심 결론

현재 가장 큰 gap은 Swagger 정리 문제가 아니라, 프론트 구현이 아직 API 연동을 시작하지 않았다는 점이다. 운영/ngrok Swagger 기준 `singrow-api`는 핵심 API 15개를 제공하지만 `singrow-frontend`에서 호출하는 API가 0개라 실제 화면 요구와 response key 일치 여부를 코드로 검증할 수 없다.

Swagger `/openapi.json` 재검증 결과:

| 항목 | 결과 |
| --- | ---: |
| Swagger 기준 전체 API | 15개 |
| 기존 문서와 일치한 API | 15개 |
| Swagger에는 있는데 문서에 없던 API | 0개 |
| 문서에는 있으나 Swagger에는 없는 `singrow-api` API | 0개 |
| Swagger 미노출이지만 코드 기준 참고로 남길 API | `singrow-backend` 독립 endpoint 8개 |

## 프론트에는 있는데 백엔드/API에 없는 API

프론트 실제 API 호출부가 없어 해당 없음.

단, 제품 핵심 기능 기준으로는 아래 API가 없거나 불명확하다.

| 필요 기능 | 현재 상태 | 담당 |
| --- | --- | --- |
| 현재 사용자 기본 정보 조회 | `/api/v1/user/me` 또는 동등 endpoint 없음. `UserPublic` schema만 존재 | api |
| refresh token 재발급 | refresh token 발급/저장/재발급 API 없음 | api/확인필요 |
| 로그인 실패 후 프론트 redirect | 백엔드는 401/503만 반환. 실패 redirect URL 없음 | api/frontend |
| 분석 raw result 조회 | `/result` 또는 `/analysis` 조회 endpoint 없음. 완료 결과는 `/feedback`에 통합 | 확인필요 |

## 백엔드/API에는 있는데 프론트에서 안 쓰는 API

프론트 호출부가 없어 모든 백엔드/API endpoint가 미사용 상태다.

| 구분 | 개수 | endpoint |
| --- | --- | --- |
| `singrow-api` | 15 | `/api/v1/health`, OAuth, logout, songs, challenges, history, user stats |
| `singrow-backend` | 8 | `/health`, `/songs/search`, `/analysis`, `/songs/{song_id}`, `/admin/init-schema`, `/feedback/gemini` 등 |

## endpoint 경로 불일치

| 기능 | `singrow-api` | `singrow-backend` | 문제 |
| --- | --- | --- | --- |
| 노래 검색 | `/api/v1/songs?q=` | `/songs/search?query=` 또는 `/songs/search?q=` | prefix와 query key가 다름 |
| 노래 상세 | `/api/v1/songs/{song_id}` int id | `/songs/{song_id}` string external id | id 체계와 response key 다름 |
| 음성 분석 | `/api/v1/songs/{song_id}/challenges` 후 status/feedback 조회 | `/analysis` 즉시 결과 | flow가 다름 |
| 피드백 | `/api/v1/challenges/{challenge_id}/feedback` | `/feedback/gemini` | 외부 API 여부가 다름 |
| health | `/api/v1/health` | `/health` | 서버별 health path 다름 |

## HTTP method 불일치

현재 프론트 호출부가 없어 프론트-백엔드 method 불일치는 확인 불가.

백엔드 간 flow 관점에서 `singrow-backend`의 `POST /analysis`는 즉시 분석 결과를 반환하지만, `singrow-api`는 `POST /songs/{song_id}/challenges`로 생성 후 `GET /status`, `GET /feedback`으로 조회한다.

## request field 이름 불일치

| 기능 | `singrow-api` | `singrow-backend` | 문제 |
| --- | --- | --- | --- |
| 챌린지/분석 업로드 파일 | Swagger 기준 `voice_file` | `audio` | 프론트가 어떤 서버를 호출하는지에 따라 field명이 달라짐. 기존 코드 alias 의도였던 `voiceFile`도 실제 요청 테스트 필요 |
| 분석 대상 노래 id | path `song_id` int | form `songId` string | id 위치와 타입이 다름 |
| 노래 검색 query | `q` | `query` 또는 `q` | backend 파일마다 다름 |
| 노래 상세 id | int DB id | string `songId` | 데이터 모델 합의 필요 |

## response key 누락/불일치

| 기능 | 현재 API response | gap |
| --- | --- | --- |
| 사용자 정보 | `/user/stats`만 있음 | 프로필용 `id`, `email`, `nickname`, `profile_image_url` 조회 endpoint 없음 |
| 피드백 | `feedback.summary`, `feedback.pitch`, `feedback.rhythm`, `feedback.breath` | Gemini 원천은 `overallFeedback`, `pitchFeedback`, `rhythmFeedback`, `breathFeedback`, `caution` 형태. 프론트가 어느 key를 쓸지 합의 필요 |
| 히스토리 | `items[].song`, `best_score`, `last_attempt_at`, `total_attempts`, `is_mastered` | 화면에서 썸네일/앨범아트/난이도/최근 점수 등 필요하면 없음 |
| 사용자 통계 | `total_practice_time_sec`가 항상 0 | 실제 연습 시간 계산 미구현 |
| 노래 목록 | `youtube_url`, `duration_sec`, `genre` | `singrow-backend` 검색 API의 `genderKey`, `difficulty`, `available`, `refNpzPath`와 다름 |
| 분석 결과 | `/feedback`에 chart/score/feedback 통합 | raw acoustic metrics/events는 외부 응답으로 노출되지 않음 |

## 인증 방식 불일치

| 항목 | 현재 상태 | 문제 |
| --- | --- | --- |
| JWT header | `Authorization: Bearer <token>` | 프론트 공통 client 없음 |
| token 전달 | OAuth 성공 시 URL fragment | 프론트 callback parser 없음 |
| refresh token | 없음 | 장기 로그인 정책 추가 확인 필요 |
| cookie 인증 | 없음 | URL fragment token 방식과 cookie 방식 중 팀 합의 필요 |
| logout | 서버 token blacklist 없음 | 클라이언트 저장 token 삭제가 핵심 |

## Google OAuth redirect/token 전달 방식 불명확

Swagger와 코드 기준을 함께 보면 현재 백엔드 의도는 명확하지만, Swagger 문서 표현은 redirect/token 전달을 충분히 설명하지 못한다.

- 로그인 시작: `GET /api/v1/oauth2/authorization/google`
- callback: `GET /api/v1/oauth2/callback/google`
- Swagger response: 두 endpoint 모두 `200` 빈 schema
- 성공 redirect: `FRONTEND_REDIRECT_URL#token=...&token_type=bearer&expires_in=...`
- 기본 프론트 redirect: `http://localhost:8080/auth/callback`
- access token: 발급함.
- refresh token: 발급하지 않음.
- cookie: 사용하지 않음.

불명확한 부분은 프론트다.

- `/auth/callback` route 없음.
- URL fragment token 읽기 없음.
- token 저장 위치 없음.
- 실패 처리 화면 없음.

## CORS/baseURL/env 설정 문제

| 항목 | 현재 상태 | 문제 |
| --- | --- | --- |
| 프론트 baseURL env | 없음 | API 서버 URL 변경에 취약 |
| `singrow-api` CORS | `http://localhost:8080,http://localhost:3000` | Vite 기본 `http://localhost:5173` 누락 가능성 높음 |
| OAuth redirect | `http://localhost:8080/auth/callback` | 프론트 dev server가 8080인지 확인 필요 |
| 운영 URL | `.env.example`에는 localhost 중심 | 운영/ngrok URL 합의 필요 |

## ngrok/운영 URL/localhost URL 혼재 문제

현재 코드에는 ngrok URL은 확인되지 않았다. 다만 localhost URL이 여러 개다.

| 위치 | URL |
| --- | --- |
| `GOOGLE_REDIRECT_URI` | `http://localhost:8000/api/v1/oauth2/callback/google` |
| `FRONTEND_REDIRECT_URL` | `http://localhost:8080/auth/callback` |
| `CORS_ORIGINS` | `http://localhost:8080,http://localhost:3000` |

프론트 Vite 기본 포트가 `5173`이면 CORS와 OAuth redirect 모두 수정 필요하다.

## Swagger 문서에는 있지만 프론트와 맞지 않는 부분

운영/ngrok `/openapi.json` 기준으로 Swagger를 확인했다. endpoint 목록은 기존 문서와 일치하지만, 프론트 연동 관점에서 아래 항목은 보완이 필요하다.

| 항목 | Swagger 기준 | 문제 |
| --- | --- | --- |
| OAuth 시작/callback response | `200` 빈 schema | 실제 동작은 redirect라 프론트가 response body를 기대하면 안 됨 |
| 추천 업로드 field | `voice_file` | 기존 문서/코드 alias 의도 `voiceFile`과 다름 |
| 챌린지 업로드 field | `voice_file`, `mode` | 프론트 FormData key를 무엇으로 보낼지 실제 테스트 필요 |
| 인증 scheme | `HTTPBearer` | 프론트 공통 client에서 Bearer header 적용 필요 |
| 실패 response | 대부분 `422`만 Swagger에 명시 | 코드상 400/401/404/409/503도 처리해야 함 |

Swagger에는 있는데 기존 문서에 없던 API는 없다. 기존 문서에는 있지만 Swagger에 없는 `singrow-api` API도 없다. 단, `singrow-backend` 독립 endpoint 8개는 별도 앱 기준이라 `singrow-api` Swagger에는 미노출이다.

## 프론트 화면에서 필요한데 API 응답에 없는 값

프론트 화면이 구현되어 있지 않아 확정 불가. 다만 일반적인 화면 기준으로 아래 값은 추가 확인 필요다.

| 화면 | 필요 가능 값 | 현재 API 상태 |
| --- | --- | --- |
| 헤더/마이페이지 | 사용자 id/email/nickname/profile image | 조회 endpoint 없음 |
| 노래 카드 | 앨범아트/썸네일, 난이도, 성별 키 | `singrow-api` songs에는 없음 |
| 녹음 결과 | raw pitch/rhythm events, 상세 구간별 코멘트 | `/feedback`에는 축약된 chart와 텍스트만 있음 |
| 히스토리 카드 | 최근 점수, 최근 피드백 한 줄, 썸네일 | 일부만 있음 |
| 통계 | 총 연습 시간 | key는 있으나 항상 0 |

## 개선 필요 사항

1. 프론트에 `apiClient`와 `VITE_API_BASE_URL`을 추가하고 모든 API 호출을 한 곳에서 관리해야 한다.
2. `singrow-api` CORS에 실제 Vite dev origin을 포함해야 한다.
3. OAuth callback route와 token 저장 정책을 프론트에 구현해야 한다.
4. `/api/v1/user/me` 또는 동등한 사용자 기본 정보 API가 필요하다.
5. `singrow-api`와 `singrow-backend` 중 프론트가 바라볼 단일 API boundary를 결정해야 한다.
6. 노래 id를 int DB id로 쓸지 string external `songId`로 쓸지 통일해야 한다.
7. 분석/피드백 용어를 `challenge`, `analysis`, `result`, `feedback` 중 어떤 UI 용어로 노출할지 합의해야 한다.
8. `total_practice_time_sec` 실제 계산이 필요하다.
9. 노래 추천 stub을 실제 MFCC/음성 분석 추천으로 연결해야 한다.
10. `singrow-backend` Dockerfile의 `mainAPI.py:app` 대상이 실제 파일과 맞는지 확인해야 한다.

## 오늘 바로 확인해야 할 핵심 이슈

1. 로그인 후 token 전달 방식은 URL fragment로 확정할지.
2. 로그인 성공 redirect URL은 `localhost:8080/auth/callback`이 맞는지.
3. 프론트 baseURL env 이름과 값은 무엇인지.
4. CORS에 Vite dev origin `5173`을 넣어야 하는지.
5. Swagger 기준 업로드 field명 `voice_file`을 사용할지, 코드 alias 의도 `voiceFile`을 맞출지 실제 요청으로 확인할지.
6. 분석 상태 조회 polling interval과 실패 UI를 어떻게 할지.
7. 분석 결과 조회 endpoint를 `/feedback`으로 쓸지 `/result` alias가 필요한지.
8. 피드백 response key가 화면 문구와 맞는지.
9. history response key에 썸네일/최근 점수 등 추가가 필요한지.
10. user stats의 `total_practice_time_sec=0`을 허용할지.

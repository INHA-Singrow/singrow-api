# API Spec Summary

작성일: 2026-05-29

## 빠른 결론

`singrow-api`는 통합 API 서버로 볼 수 있고, 핵심 API 15개가 구현되어 있다. `singrow-backend`는 분석/노래 검색/Gemini 피드백용 독립 FastAPI 스크립트와 실험 코드 묶음이다. `singrow-frontend`는 아직 API 호출이 전혀 없어 실제 연동 상태는 0%에 가깝다.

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
| 노래 추천 | `POST /api/v1/songs/recommend` | No | 있음. 현재 stub |
| 챌린지 생성/업로드 | `POST /api/v1/songs/{song_id}/challenges` | Yes | 있음 |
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
| `singrow-api`에서 발견한 API | 15 |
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

1. 로그인 후 token 전달 방식을 URL fragment로 확정할지.
2. 로그인 성공 redirect URL이 `http://localhost:8080/auth/callback`이 맞는지.
3. 프론트 baseURL/env를 무엇으로 둘지.
4. CORS에 실제 프론트 origin이 포함되어 있는지. Vite 기본 `5173` 누락 가능성이 높다.
5. 챌린지 생성/업로드 API의 multipart field명을 `voiceFile`로 확정할지.
6. 분석 상태 조회는 `/api/v1/challenges/{challenge_id}/status` polling으로 갈지.
7. 분석 결과 조회와 피드백 조회를 모두 `/api/v1/challenges/{challenge_id}/feedback`으로 쓸지.
8. 피드백 response key `feedback.summary/pitch/rhythm/breath`가 화면 요구와 맞는지.
9. history response key에 화면용 추가 값이 필요한지.
10. user stats response의 `total_practice_time_sec=0`을 임시 허용할지.

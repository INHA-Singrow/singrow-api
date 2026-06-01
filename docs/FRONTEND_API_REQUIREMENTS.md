# Frontend API Requirements

작성일: 2026-05-29

## 결론

`singrow-frontend`는 현재 Vite React 템플릿 수준이다. API 호출부, 라우팅, 화면별 기능 구현, 로그인 callback 처리, token 저장 로직이 없다.

운영/ngrok Swagger `/openapi.json` 기준으로 `singrow-api` endpoint 15개를 재검증했고, 기존 문서의 endpoint 목록과 모두 일치했다. 프론트 연동 관점에서 새로 보정해야 할 핵심은 multipart 업로드 field가 Swagger에는 `voice_file`로 노출된다는 점이다.

확인 파일:

- `src/App.tsx`: `<div>zz</div>`만 렌더링.
- `src/main.tsx`: React root mount만 수행.
- `src/components`, `src/features`, `src/hooks`, `src/lib`, `src/pages`, `src/routes`, `src/styles`: `.gitkeep`만 존재.
- `package.json`: `axios` 의존성 없음. React/Vite 기본 의존성만 존재.
- `.env`, `.env.example`: 프론트 레포에 없음.

## 검색 결과

아래 키워드 기준으로 `src`, `package.json`, `README.md`, `vite.config.ts`를 검색했다.

`fetch`, `axios`, `apiClient`, `baseURL`, `VITE_API`, `NEXT_PUBLIC_API`, `/api`, `login`, `auth`, `oauth`, `callback`, `token`, `user`, `song`, `challenge`, `upload`, `feedback`, `history`, `stats`, `result`, `analysis`

결과: 실제 API 호출 또는 baseURL/env 사용 위치 0개.

## 현재 baseURL/env 설정

| 항목 | 상태 |
| --- | --- |
| `fetch` | 없음 |
| `axios` | 없음 |
| `apiClient` | 없음 |
| `baseURL` | 없음 |
| `VITE_API...` | 없음 |
| `NEXT_PUBLIC_API...` | 없음 |
| `Authorization` header 설정 | 없음 |
| token 저장소 | 없음 |
| OAuth callback route | 없음 |

## 프론트에서 실제 확인된 API 호출 목록

현재 코드 기준 0개다.

| 프론트 파일 | 화면/기능 | Method | Endpoint | Request | 기대 response key | UI 사용 위치 | token 사용 | baseURL/env |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 없음 | 없음 | 없음 | 없음 | 없음 | 없음 | 없음 | 없음 | 없음 |

## 기능별 프론트 요구사항 초안

아래 표는 프론트 코드에서 확인된 호출이 아니라, 팀이 요구한 핵심 기능 기준으로 프론트가 앞으로 필요할 가능성이 높은 API를 `singrow-api` 구현과 맞춰 정리한 초안이다. 화면 구성과 실제 UI state는 추가 확인 필요.

| 화면/기능 | 프론트 파일 | Method | Endpoint 후보 | Request 값 | 기대 response key | UI 사용 위치 | token |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 로그인 버튼 | 추가 확인 필요 | GET | `/api/v1/oauth2/authorization/google` | 없음 | redirect | 로그인 화면 버튼 클릭 | No |
| OAuth callback | 추가 확인 필요 | GET route 처리 | `/auth/callback` 프론트 route | URL fragment `token`, `token_type`, `expires_in` | `token` | token 저장 후 메인으로 이동 | No |
| 로그아웃 | 추가 확인 필요 | POST | `/api/v1/auth/logout` | 없음 | `status`, `user_id` | 로그아웃 액션 | Yes |
| 사용자 정보 | 추가 확인 필요 | 없음 | 추가 확인 필요 | 없음 | `id`, `email`, `nickname`, `profile_image_url` | 프로필/헤더 | Yes |
| 사용자 통계 | 추가 확인 필요 | GET | `/api/v1/user/stats` | 없음 | `total_challenges`, `total_practice_time_sec`, `mastered_songs_count`, `attempting_songs_count`, `current_streak_days`, `best_total_score`, `average_total_score` | 마이페이지 통계 카드 | Yes |
| 노래 목록/검색 | 추가 확인 필요 | GET | `/api/v1/songs?q=&page=&size=` | `q`, `page`, `size` | `items`, `pagination` | 노래 검색/목록 | No |
| 노래 상세 | 추가 확인 필요 | GET | `/api/v1/songs/{song_id}` | `song_id` | `id`, `title`, `artist`, `youtube_video_id`, `cover_image_url`, `duration_sec`, `genre`, `sections` | 노래 상세/챌린지 진입 | No |
| 노래 추천 | 추가 확인 필요 | POST | `/api/v1/songs/recommend` | multipart `voice_file` | `items`, `method` | 음색 기반 추천 결과 | No |
| 마지막 연습곡 | 추가 확인 필요 | GET | `/api/v1/songs/last-practice` | 없음 | `song`, `last_challenge_id` | 홈/이어하기 | Yes |
| 챌린지 생성/업로드 | 추가 확인 필요 | POST | `/api/v1/songs/{song_id}/challenges` | multipart `voice_file`, form `mode` | `challenge_id`, `status`, `attempt_no` | 녹음/업로드 완료 후 | Yes |
| 분석 상태 조회 | 추가 확인 필요 | GET | `/api/v1/challenges/{challenge_id}/status` | `challenge_id` | `status`, `progress_percent`, `step_message`, `fail_reason` | 분석 진행 화면 polling | Yes |
| 분석 결과/피드백 | 추가 확인 필요 | GET | `/api/v1/challenges/{challenge_id}/feedback` | `challenge_id` | `scores.overall/pitch/rhythm/breath`, `feedback.singrow_point`, `feedback.section_feedbacks`, `pitch_graph`, `previous_comparison` | 결과 화면 | Yes |
| 히스토리 목록 | 추가 확인 필요 | GET | `/api/v1/history/songs` | `status`, `sort`, `page`, `size` | `items`, `pagination` | 히스토리 화면 | Yes |
| 곡별 피드백 이력 | 추가 확인 필요 | GET | `/api/v1/history/songs/{song_id}/feedbacks` | `song_id`, `page`, `size` | `items`, `pagination` | 곡 상세 이력 | Yes |
| 곡별 점수 추이 | 추가 확인 필요 | GET | `/api/v1/history/songs/{song_id}/scores` | `song_id`, `limit` | `song_id`, `items[]` | 그래프 | Yes |

## 프론트 구현 시 합의가 필요한 값

| 항목 | 현재 백엔드 값 | 프론트 상태 | 판정 |
| --- | --- | --- | --- |
| API base URL | 예: `http://localhost:8000` | 없음 | 추가 확인 필요 |
| CORS origin | `http://localhost:8080,http://localhost:3000` | Vite 기본은 보통 `5173` | 불일치 가능성 높음 |
| OAuth success route | `http://localhost:8080/auth/callback` | route 없음 | 불일치 |
| token 전달 위치 | URL fragment `#token=...` | 읽기 로직 없음 | 누락 |
| token 저장소 | 백엔드 관여 없음 | 없음 | 추가 확인 필요 |
| Authorization header | `Bearer <token>` | 설정 없음 | 누락 |
| 업로드 field명 | Swagger 기준 `voice_file` | 없음 | 코드 alias 의도 `voiceFile`, standalone backend `audio`와 불일치. 실제 요청 테스트 필요 |
| 분석 mode | `upload` 또는 `recording` | 없음 | 추가 확인 필요 |
| 결과 endpoint명 | `/feedback` | 없음 | 추가 확인 필요 |

## 오늘 바로 확인해야 할 핵심 이슈

1. 프론트 dev 서버 포트를 `8080`, `3000`, `5173` 중 무엇으로 고정할지 정해야 한다.
2. `VITE_API_BASE_URL` 같은 env 이름을 만들지 정해야 한다.
3. OAuth 성공 후 `/auth/callback` route를 만들고 URL fragment에서 token을 읽을지 확인해야 한다.
4. token 저장 위치를 `localStorage`, `sessionStorage`, memory 중 어디로 할지 정해야 한다.
5. 인증 API 호출에 `Authorization: Bearer <token>`을 공통 적용할 `apiClient`가 필요하다.
6. `GET /api/v1/user/me`가 없어서 프로필 화면에 필요한 사용자 기본 정보 API가 부족하다.
7. 챌린지/추천 업로드 field명은 Swagger 기준 `voice_file`이다. 기존 코드 alias 의도 `voiceFile`과 실제 Swagger 노출값이 달라 확인이 필요하다.
8. 분석 완료 전 결과 조회 시 `409`를 UI에서 어떻게 처리할지 정해야 한다.
9. history/feedback/stats response key가 화면 디자인 요구와 맞는지 확인해야 한다.
10. `singrow-backend` 독립 API를 프론트가 직접 호출할지, `singrow-api`만 바라볼지 결정해야 한다.

## Swagger 검증 반영사항

| 항목 | Swagger 기준 | 프론트 영향 |
| --- | --- | --- |
| 전체 API 개수 | 15개 | 기존 문서와 일치 |
| 새 endpoint | 없음 | 추가 연동 후보 없음 |
| OAuth 시작/callback response | `200` 빈 schema | 실제 redirect/token fragment는 코드 기준으로 처리 필요 |
| 추천 업로드 field | `voice_file` | FormData key를 우선 `voice_file`로 테스트 |
| 챌린지 업로드 field | `voice_file` + `mode` | FormData key를 우선 `voice_file`로 테스트 |
| 인증 scheme | `HTTPBearer` | `Authorization: Bearer <token>` 공통 적용 필요 |

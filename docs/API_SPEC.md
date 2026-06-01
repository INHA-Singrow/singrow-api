# Singrow API Specification

작성일: 2026-05-29

## 분석 범위

- `singrow-api`: FastAPI 기반 통합 API 서버. `/api/v1` prefix 아래 Google OAuth, JWT 인증, 노래, 챌린지, 히스토리, 사용자 통계를 제공한다.
- `singrow-backend`: 음성 분석/노래 검색/Gemini 피드백용 독립 FastAPI 스크립트와 분석 파이프라인. 현재 `singrow-api`의 `app/analysis/vendor` 쪽으로 일부 분석 코드가 흡수된 것으로 보인다.
- `singrow-frontend`: 현재 Vite React 템플릿 수준이며 실제 API 호출부가 없다.

## OpenAPI 검증

운영/ngrok Swagger의 `/openapi.json` 전체 내용을 기준으로 재검증했다.

| 항목 | 결과 |
| --- | ---: |
| Swagger 기준 `singrow-api` endpoint | 15개 |
| 기존 문서와 일치한 endpoint | 15개 |
| Swagger에는 있는데 기존 문서에 없던 endpoint | 0개 |
| 기존 문서에는 있으나 Swagger에는 없는 `singrow-api` endpoint | 0개 |
| Swagger schema 기준 보정 필요 항목 | multipart field명, OAuth response schema 표기 |

주의: `singrow-backend`의 독립 FastAPI endpoint 8개는 `singrow-api` Swagger에 포함되지 않는다. 이 문서 하단에는 관계 파악용으로만 남기며, `singrow-api` 운영 Swagger 기준 API 개수에는 포함하지 않는다.

## 공통 설정

| 항목 | 값 |
| --- | --- |
| FastAPI app | `app/main.py` |
| OpenAPI title | `Singrow` |
| OpenAPI version | `0.1.0` |
| API prefix | `/api/v1` |
| Swagger URL | `/docs` |
| ReDoc URL | `/redoc` |
| CORS | `CORS_ORIGINS` env, 운영 프론트 `https://singrow-frontend.vercel.app`와 로컬 `5173/8080` 기준 |
| 인증 방식 | `Authorization: Bearer <JWT>` |
| JWT 기본 만료 | `JWT_EXPIRE_MINUTES=10080`, 7일 |
| OAuth callback | `GOOGLE_REDIRECT_URI`, 기본 `http://localhost:8000/api/v1/oauth2/callback/google` |
| 로그인 성공 redirect | `FRONTEND_REDIRECT_URL`, 기본 `http://localhost:8080/auth/callback` |
| token 전달 방식 | redirect URL fragment: `#token=...&token_type=bearer&expires_in=...` |

## 공통 에러

Swagger에는 대부분 `200`과 `422 Validation Error`만 명시되어 있다. 아래 `400`, `401`, `404`, `409`, `503`은 코드/테스트 기준으로 확인된 런타임 에러다.

| 상황 | Status | 응답 |
| --- | --- | --- |
| Bearer token 없음 | `401` | `{"detail": "Missing bearer token"}` |
| JWT decode 실패 | `401` | `{"detail": "Invalid token: ..."}` |
| token subject 누락/형식 오류 | `401` | `{"detail": "Token missing subject"}` 또는 `{"detail": "Token subject not an int"}` |
| token user 없음 | `401` | `{"detail": "User not found"}` |
| validation 실패 | `422` | FastAPI validation error |
| 리소스 없음 | `404` | `{"detail": "..."}` |
| 잘못된 요청 | `400` | `{"detail": "..."}` |
| 완료 전 피드백 조회 | `409` | `{"detail": "Challenge ... not completed ..."}` |
| Google OAuth 미설정 | `503` | `{"detail": "Google OAuth is not configured"}` |

## Endpoint 목록

Swagger `/openapi.json` 기준 `singrow-api`에서 확인된 API는 15개다.

| Method | Endpoint | 인증 | 기능 |
| --- | --- | --- | --- |
| GET | `/api/v1/health` | No | 서버 상태 |
| GET | `/api/v1/oauth2/authorization/google` | No | Google 로그인 시작 |
| GET | `/api/v1/oauth2/callback/google` | No | Google OAuth callback |
| POST | `/api/v1/auth/logout` | Yes | 클라이언트 토큰 폐기용 로그아웃 |
| GET | `/api/v1/songs` | No | 노래 목록/검색 |
| GET | `/api/v1/songs/last-practice` | Yes | 현재 사용자의 마지막 연습곡 |
| POST | `/api/v1/songs/recommend` | No | 음성 기반 노래 추천, 현재 stub |
| GET | `/api/v1/songs/{song_id}` | No | 노래 상세 |
| POST | `/api/v1/songs/{song_id}/challenges` | Yes | 음성 업로드 및 챌린지 생성 |
| GET | `/api/v1/challenges/{challenge_id}/status` | Yes | 분석 진행 상태 조회 |
| GET | `/api/v1/challenges/{challenge_id}/feedback` | Yes | 분석 결과/피드백 조회 |
| GET | `/api/v1/history/songs` | Yes | 도전한 곡 히스토리 |
| GET | `/api/v1/history/songs/{song_id}/feedbacks` | Yes | 특정 곡의 피드백 이력 |
| GET | `/api/v1/history/songs/{song_id}/scores` | Yes | 특정 곡의 점수 시계열 |
| GET | `/api/v1/user/stats` | Yes | 마이페이지 사용자 통계 |

## Swagger 비교 결과

| 구분 | endpoint | 결과 |
| --- | --- | --- |
| 기존 문서와 Swagger 모두 존재 | 15개 전체 | 일치 |
| Swagger에는 있는데 문서에 없던 API | 없음 | 추가 없음 |
| 문서에는 있는데 Swagger에는 없는 `singrow-api` API | 없음 | 없음 |
| 코드/문서에는 있으나 Swagger에 없는 참고 API | `singrow-backend` 독립 endpoint 8개 | `singrow-api` Swagger 미노출, 별도 앱 기준 |
| Swagger 기준 request body 보정 | `/api/v1/songs/recommend`, `/api/v1/songs/{song_id}/challenges` | multipart file field가 `voice_file`로 노출됨 |
| Swagger 기준 OAuth 보정 | OAuth 시작/callback | Swagger response는 `200` 빈 schema이나 코드상 redirect flow |

## 상세 명세

### GET `/api/v1/health`

- 설명: 서버 상태 확인.
- 인증: 불필요.
- Request: 없음.
- Swagger response schema: `additionalProperties: string`인 generic object.
- Response:

```json
{
  "status": "ok",
  "app": "Singrow",
  "env": "development"
}
```

### GET `/api/v1/oauth2/authorization/google`

- 설명: Google OAuth authorization flow 시작.
- 인증: 불필요.
- Request: 없음.
- Swagger response: `200`, schema `{}`.
- 동작: `authlib`의 `authorize_redirect`로 `GOOGLE_REDIRECT_URI`에 callback을 받도록 Google 로그인 페이지로 redirect.
- 검증 결과: Swagger는 redirect response를 명확히 표현하지 않고 빈 JSON schema처럼 노출한다. 코드 기준 실제 동작은 브라우저 redirect다.
- 실패:
  - `503`: `GOOGLE_CLIENT_ID` 또는 `GOOGLE_CLIENT_SECRET` 미설정.
- 프론트 사용 key: response body가 아니라 브라우저 redirect.

### GET `/api/v1/oauth2/callback/google`

- 설명: Google OAuth callback 처리 후 서비스 JWT 발급.
- 인증: 불필요.
- Query parameter: Google OAuth가 전달하는 `code`, `state` 등. 코드에서 직접 schema로 선언하지 않음.
- Swagger response: `200`, schema `{}`.
- 동작:
  - Google access token 교환.
  - Google userinfo에서 `sub`, `email`, `name`, `picture`, `email_verified` 추출.
  - `users` 테이블 upsert.
  - 서비스 access token 생성.
  - `FRONTEND_REDIRECT_URL#token=...&token_type=bearer&expires_in=...`로 302 redirect.
- 검증 결과: Swagger에는 fragment token schema가 나타나지 않는다. redirect/token 전달 방식은 코드 기준 설명과 일치한다.
- 성공 전달 위치: URL fragment.
- 성공 전달 key: `token`, `token_type`, `expires_in`.
- refresh token: 코드 기준 발급/저장 없음.
- 실패:
  - `401`: OAuthError 발생 시 `OAuth failed: <error>`.
  - `503`: OAuth 설정 누락.

### POST `/api/v1/auth/logout`

- 설명: 서버 저장소에서 refresh token을 폐기하는 구조가 아니라, 유효 JWT 사용자 확인 후 로그아웃 상태만 반환한다.
- 인증: 필요.
- Header: `Authorization: Bearer <token>`.
- Request body: 없음.
- Swagger response schema: `object<string, string>`.
- Response:

```json
{
  "status": "logged_out",
  "user_id": "1"
}
```

### GET `/api/v1/songs`

- 설명: 노래 목록, 제목/아티스트 부분 검색, pagination.
- 인증: 불필요.
- Query parameter:

| 이름 | 타입 | 필수 | 기본값 | 제약 | 설명 |
| --- | --- | --- | --- | --- | --- |
| `q` | `string` | No | `null` | 없음 | 제목/아티스트 부분일치 |
| `page` | `int` | No | `1` | `ge=1` | 페이지 번호 |
| `size` | `int` | No | `20` | `1..100` | 페이지 크기 |

- Response key:

```json
{
  "items": [
    {
      "id": 1,
      "title": "Dynamite",
      "artist": "BTS",
      "youtube_video_id": "AXx3pu6YQmQ",
      "cover_image_url": "https://img.youtube.com/vi/AXx3pu6YQmQ/hqdefault.jpg",
      "duration_sec": 199,
      "genre": "pop"
    }
  ],
  "pagination": {
    "page": 1,
    "size": 20,
    "total": 1,
    "has_next": false
  }
}
```

- 실패:
  - `422`: `page=0`, `size>100` 등 validation 오류.

### GET `/api/v1/songs/last-practice`

- 설명: 현재 사용자의 마지막 연습곡.
- 인증: 필요.
- Header: `Authorization: Bearer <token>`.
- Request: 없음.
- Response:

```json
{
  "song": {
    "id": 1,
    "title": "Dynamite",
    "artist": "BTS",
    "youtube_video_id": "AXx3pu6YQmQ",
    "cover_image_url": "https://img.youtube.com/vi/AXx3pu6YQmQ/hqdefault.jpg",
    "duration_sec": 199,
    "genre": "pop"
  },
  "last_challenge_id": 10
}
```

- 마지막 연습이 없으면 `{"song": null, "last_challenge_id": null}`.

### POST `/api/v1/songs/recommend`

- 설명: 음성 기반 노래 추천. 현재는 업로드 파일을 읽고 폐기한 뒤 DB 앞 5곡을 반환하는 stub.
- 인증: 불필요.
- Content-Type: `multipart/form-data`.
- Request body:

| 이름 | 타입 | 필수 | 설명 |
| --- | --- | --- | --- |
| `voice_file` | file | Yes | 추천용 음성 파일. Swagger/code 기준 field명 |

프론트 FormData 예시: `formData.append("voice_file", file)`.

- Response:

```json
{
  "items": [
    {
      "song": {
        "id": 1,
        "title": "Dynamite",
        "artist": "BTS",
        "youtube_video_id": "AXx3pu6YQmQ",
        "cover_image_url": "https://img.youtube.com/vi/AXx3pu6YQmQ/hqdefault.jpg",
        "duration_sec": 199,
        "genre": "pop"
      },
      "score": 0.82,
      "reason": "업로드한 음성과 곡의 음역/난이도 특성이 유사하여 추천되었습니다.",
      "match_reason": "voice_stub_match",
      "pitch_range_match": "unknown",
      "difficulty_match": "pop",
      "analysis_status": "stub"
    }
  ],
  "method": "stub"
}
```

- 실패:
  - `422`: `voice_file` 누락 또는 validation error.

### GET `/api/v1/songs/{song_id}`

- 설명: 노래 상세 및 구간 정보.
- 인증: 불필요.
- Path parameter:

| 이름 | 타입 | 필수 | 설명 |
| --- | --- | --- | --- |
| `song_id` | `int` | Yes | 내부 DB song id |

- Response:

```json
{
  "id": 1,
  "title": "Dynamite",
  "artist": "BTS",
  "youtube_video_id": "AXx3pu6YQmQ",
  "cover_image_url": "https://img.youtube.com/vi/AXx3pu6YQmQ/hqdefault.jpg",
  "duration_sec": 199,
  "genre": "pop",
  "sections": [
    {
      "id": 1,
      "start_time_sec": 0.0,
      "end_time_sec": 12.0,
      "label": "Intro"
    }
  ]
}
```

- 실패:
  - `404`: song 없음.

### POST `/api/v1/songs/{song_id}/challenges`

- 설명: 특정 노래에 대한 음성 업로드, 챌린지 생성, BackgroundTasks 분석 시작.
- 인증: 필요.
- Header: `Authorization: Bearer <token>`.
- Content-Type: `multipart/form-data`.
- Path parameter:

| 이름 | 타입 | 필수 | 설명 |
| --- | --- | --- | --- |
| `song_id` | `int` | Yes | 내부 DB song id |

- Request body:

| 이름 | 타입 | 필수 | 기본값 | 설명 |
| --- | --- | --- | --- | --- |
| `voice_file` | file | Yes | 없음 | 업로드 음성 파일. Swagger/code 기준 field명 |
| `mode` | string | No | `upload` | `upload` 또는 `recording` |

프론트 FormData 예시: `formData.append("voice_file", file)`. `singrow-backend` 독립 분석 API는 `audio`를 쓰므로, 프론트가 호출할 서버별 field명을 혼동하지 않아야 한다.

- Response:

```json
{
  "challenge_id": 123,
  "status": "PENDING",
  "attempt_no": 1
}
```

- 성공 후 동작:
  - 저장소에 파일 저장.
  - challenge status를 `PENDING`으로 생성.
  - background task에서 `PROCESSING` 후 `COMPLETED` 또는 `FAILED`.
  - 분석 완료 후 `audio_storage_key`는 제거되어 원본 음성 파일 삭제 시도.
- 실패:
  - `401`: 인증 없음/오류.
  - `404`: song 없음.
  - `400`: 지원하지 않는 `mode`, 유효하지 않은 오디오 파일.
  - `422`: `voice_file` 누락 또는 validation error.

### GET `/api/v1/challenges/{challenge_id}/status`

- 설명: 챌린지 분석 상태 polling.
- 인증: 필요.
- Path parameter:

| 이름 | 타입 | 필수 | 설명 |
| --- | --- | --- | --- |
| `challenge_id` | `int` | Yes | challenge id |

- Response:

```json
{
  "challenge_id": 123,
  "status": "COMPLETED",
  "progress_percent": 100,
  "step_message": "완료",
  "fail_reason": null
}
```

- `status`: `PENDING`, `PROCESSING`, `COMPLETED`, `FAILED`.
- 실패:
  - `401`: 인증 없음/오류.
  - `404`: challenge 없음 또는 다른 사용자 challenge.

### GET `/api/v1/challenges/{challenge_id}/feedback`

- 설명: 완료된 챌린지의 점수, 싱그로 포인트/구간별 피드백, pitch 그래프, 이전 회차 비교.
- 인증: 필요.
- Path parameter:

| 이름 | 타입 | 필수 | 설명 |
| --- | --- | --- | --- |
| `challenge_id` | `int` | Yes | challenge id |

- Response:

```json
{
  "challenge_id": 123,
  "song_id": 1,
  "attempt_no": 2,
  "is_mastered": false,
  "scores": {
    "overall": 87.4,
    "pitch": 88.0,
    "rhythm": 90.0,
    "breath": 82.0
  },
  "feedback": {
    "singrow_point": "전체적으로 안정적입니다.",
    "section_feedbacks": [
      {
        "category": "pitch",
        "start_time_sec": 0.0,
        "end_time_sec": 155.2,
        "message": "고음 구간에서 음정이 조금 흔들립니다."
      },
      {
        "category": "rhythm",
        "start_time_sec": 0.0,
        "end_time_sec": 155.2,
        "message": "박자는 대체로 정확합니다."
      },
      {
        "category": "breath",
        "start_time_sec": 0.0,
        "end_time_sec": 155.2,
        "message": "호흡 유지가 더 필요합니다."
      }
    ]
  },
  "pitch_graph": {
    "duration": 155.2,
    "original": [
      {
        "time": 0.0,
        "pitch": null
      }
    ],
    "user": [
      {
        "time": 0.0,
        "pitch": null
      }
    ]
  },
  "previous_comparison": {
    "overall": {
      "label": "종합 점수",
      "previous": 73.0,
      "current": 87.4,
      "diff": 14.4
    },
    "categories": [
      {
        "key": "pitch",
        "label": "음정",
        "previous": 70.0,
        "current": 88.0,
        "diff": 18.0
      }
    ]
  }
}
```

- `previous_comparison`은 첫 시도 또는 이전 완료 기록이 없으면 `null`.
- `section_feedbacks[].category`는 `pitch`, `rhythm`, `breath` 중 하나이다.
- 현재 서버는 pitch 원본/사용자 그래프 데이터가 별도 계산되지 않으면 `pitch`를 `null`로 내려준다.
- 실패:
  - `401`: 인증 없음/오류.
  - `404`: challenge 없음, 다른 사용자 challenge, feedback 없음.
  - `409`: challenge가 `COMPLETED`가 아님.

### GET `/api/v1/history/songs`

- 설명: 현재 사용자의 완료된 도전 기준 곡별 히스토리.
- 인증: 필요.
- Query parameter:

| 이름 | 타입 | 필수 | 기본값 | 제약 | 설명 |
| --- | --- | --- | --- | --- | --- |
| `status` | string | No | `all` | `all`, `attempting`, `mastered` | 숙련 여부 필터 |
| `sort` | string | No | `recent` | `recent`, `best` | 정렬 |
| `page` | int | No | `1` | `ge=1` | 페이지 |
| `size` | int | No | `20` | `1..100` | 페이지 크기 |

- Response:

```json
{
  "items": [
    {
      "song_id": 1,
      "song": {
        "id": 1,
        "title": "Dynamite",
        "artist": "BTS",
        "youtube_video_id": "AXx3pu6YQmQ",
        "cover_image_url": "https://img.youtube.com/vi/AXx3pu6YQmQ/hqdefault.jpg",
        "duration_sec": 199,
        "genre": "pop"
      },
      "best_score": 95.0,
      "last_attempt_at": "2026-05-29T12:00:00Z",
      "total_attempts": 3,
      "is_mastered": true
    }
  ],
  "pagination": {
    "page": 1,
    "size": 20,
    "total": 1,
    "has_next": false
  }
}
```

### GET `/api/v1/history/songs/{song_id}/feedbacks`

- 설명: 특정 곡의 완료된 도전별 피드백 이력.
- 인증: 필요.
- Path parameter: `song_id: int`.
- Query parameter: `page: int = 1`, `size: int = 20`.
- Response:

```json
{
  "items": [
    {
      "challenge_id": 123,
      "attempt_no": 3,
      "completed_at": "2026-05-29T12:00:00Z",
      "scores": {
        "pitch": 88.0,
        "rhythm": 90.0,
        "breath": 82.0,
        "total": 87.4
      },
      "summary": "3회차 요약"
    }
  ],
  "pagination": {
    "page": 1,
    "size": 20,
    "total": 1,
    "has_next": false
  }
}
```

- 실패:
  - `401`: 인증 없음/오류.
  - `404`: song 없음.

### GET `/api/v1/history/songs/{song_id}/scores`

- 설명: 특정 곡의 점수 추이 그래프용 시계열.
- 인증: 필요.
- Path parameter: `song_id: int`.
- Query parameter:

| 이름 | 타입 | 필수 | 기본값 | 제약 |
| --- | --- | --- | --- | --- |
| `limit` | int | No | `20` | `1..100` |

- Response:

```json
{
  "song_id": 1,
  "items": [
    {
      "attempt_no": 1,
      "completed_at": "2026-05-29T12:00:00Z",
      "pitch": 80.0,
      "rhythm": 82.0,
      "breath": 78.0,
      "total": 80.0
    }
  ]
}
```

- 실패:
  - `401`: 인증 없음/오류.
  - `404`: song 없음.

### GET `/api/v1/user/stats`

- 설명: 현재 사용자 마이페이지 통계.
- 인증: 필요.
- Response:

```json
{
  "total_challenges": 3,
  "total_practice_time_sec": 0,
  "mastered_songs_count": 1,
  "attempting_songs_count": 2,
  "current_streak_days": 1,
  "best_total_score": 95.0,
  "average_total_score": 81.7
}
```

- 참고: `total_practice_time_sec`는 현재 항상 `0`으로 반환된다. 실제 연습 시간 집계는 추가 구현 필요.

## `singrow-backend` 독립 API 참고

`singrow-backend`에도 FastAPI 앱이 있으나 `singrow-api`와 같은 서버로 mount되어 있지 않다. 현재는 별도 실행 대상 또는 `singrow-api`의 분석 엔진 vendor 원천으로 보는 것이 안전하다.

| 파일 | Method | Endpoint | 기능 | 주요 response key |
| --- | --- | --- | --- | --- |
| `singrow_analysis_api.py` | GET | `/health` | 분석 API 상태 | `status` |
| `singrow_analysis_api.py` | GET | `/songs/search` | JSON mapping 기반 노래 검색 | `query`, `results[].songId`, `title`, `artist`, `available` |
| `singrow_analysis_api.py` | POST | `/analysis` | 음성 파일과 songId로 동기 분석 | vendor `final_match_engine` 결과, `input` |
| `song_search_api.py` | GET | `/health` | 노래 검색 API 상태 | `status` |
| `song_search_api.py` | GET | `/songs/search` | PostgreSQL songs 검색 | `query`, `results[].songId`, `genderKey`, `difficulty`, `available` |
| `song_search_api.py` | GET | `/songs/{song_id}` | PostgreSQL songs 상세 | `songId`, `youtubeUrl`, `refNpzPath` |
| `song_search_api.py` | POST | `/admin/init-schema` | songs table 생성 | `status` |
| `gemini_feedback_api.py` | POST | `/feedback/gemini` | Gemini 자연어 피드백 생성 | `feedback` plus input `analysis` |

## 오늘 바로 확인해야 할 핵심 이슈

1. 프론트에 API 호출부가 없어서 실제 요구 endpoint와 response key가 코드에서 확정되지 않는다.
2. CORS 허용 origin은 운영 프론트 `https://singrow-frontend.vercel.app`와 로컬 개발용 `5173/8080` 기준으로 관리한다.
3. OAuth 성공 redirect 기본값이 `http://localhost:8080/auth/callback`인데 프론트에 해당 route가 없다.
4. JWT는 URL fragment `token`으로 전달되지만 프론트 저장/읽기 로직이 없다.
5. refresh token 발급/저장/재발급 API가 없다.
6. `singrow-api` 추천/챌린지 업로드 field는 `voice_file`로 통일됐다. `singrow-backend` 독립 분석 API의 `audio`와 혼동하지 않도록 프론트 호출 대상을 명확히 해야 한다.
7. 분석 결과 조회는 `/feedback`이며 별도 `/result` endpoint는 없다.
8. 피드백 key는 `feedback.singrow_point`, `feedback.section_feedbacks[].category/message` 기준이다. Gemini 원천 key와 API 응답 key는 router/service에서 변환된다.
9. history key는 `items`, `pagination`, nested `song`, `scores` 구조다. 화면 요구와 비교 필요.
10. `singrow-backend`의 독립 API들과 `singrow-api`의 통합 endpoint 중 어느 것을 프론트가 바라볼지 결정해야 한다.

## Swagger 검증 후 변경사항

1. 운영/ngrok `/openapi.json` 기준 전체 API 15개가 기존 `singrow-api` 문서의 15개와 일치함을 확인했다.
2. 새로 추가된 Swagger endpoint는 없다.
3. 문서에는 있으나 Swagger에는 없는 `singrow-api` endpoint도 없다.
4. `singrow-backend` 독립 endpoint 8개는 코드 기준 참고 항목이며 `singrow-api` Swagger에는 미노출이다.
5. multipart request body field를 Swagger 기준 `voice_file`로 보정했다.
6. OAuth endpoint는 Swagger상 `200` 빈 schema로 보이나, 코드 기준 실제 동작은 Google/프론트 redirect 및 URL fragment token 전달이다.

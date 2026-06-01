# Notion API 페이지별 Request/Response 상세 명세

작성일: 2026-05-29

기준:

- `singrow-api` FastAPI router 코드
- `app/schemas`
- `app/db/models`
- Swagger/OpenAPI schema
- `docs/API_SPEC.md`, `docs/API_SPEC_SUMMARY.md`, `docs/NOTION_API_UPDATE.md`, `docs/API_GAP_REPORT.md`

공통 Domain:

- `{API_BASE_URL}`
- 현재 Swagger/ngrok 예시: `https://duh-tabasco-status.ngrok-free.dev`
- 운영/개발 환경에서는 프론트 env 값으로 교체 필요

공통 인증:

- 인증 필요한 API는 Header에 `Authorization: Bearer <access_token>` 필요
- Google OAuth 성공 시 access token은 URL fragment `#token=...`으로 전달됨
- refresh token은 현재 발급하지 않음

---

# Google 로그인 시작

## 기본 정보
- Method: `GET`
- Endpoint: `/api/v1/oauth2/authorization/google`
- Domain: `{API_BASE_URL}`
- 인증 필요 여부: No
- 사용 화면/용도: 로그인 버튼 클릭 시 Google OAuth 인증 화면으로 이동
- 프론트 사용 예시: `window.location.href = `${API_BASE_URL}/api/v1/oauth2/authorization/google`;`

## Request

### Query Parameter
| 변수명 | Type | Required | Default | Description |
|---|---|---:|---|---|
| 없음 | - | - | - | - |

### Path Variable
| 변수명 | Type | Required | Description |
|---|---|---:|---|
| 없음 | - | - | - |

### Request Body
| 변수명 | Type | Required | Description |
|---|---|---:|---|
| 없음 | - | - | - |

### multipart/form-data
없음

## Response

### Response Body
| 변수명 | Type | Description |
|---|---|---|
| 없음 | - | 런타임에서는 Google 인증 URL로 redirect. Swagger에는 빈 schema로 표시됨 |

### 성공 응답 예시
```http
HTTP/1.1 302 Found
Location: https://accounts.google.com/...
```

### 성공 응답 key 설명
| key | Type | 의미 | 프론트 사용처 |
|---|---|---|---|
| 없음 | - | response body를 사용하지 않음 | 브라우저 redirect 처리 |

### 예외 응답
| Status | 발생 상황 | 응답 예시/설명 |
|---:|---|---|
| 503 | Google OAuth 설정 없음 | `Google OAuth is not configured` |

### 참고 사항
- Swagger에는 `200` 빈 schema처럼 보일 수 있으나 실제 동작은 Google OAuth 페이지로 redirect이다.
- 프론트는 fetch가 아니라 브라우저 이동 방식으로 호출하는 것이 자연스럽다.

---

# Google OAuth 콜백

## 기본 정보
- Method: `GET`
- Endpoint: `/api/v1/oauth2/callback/google`
- Domain: `{API_BASE_URL}`
- 인증 필요 여부: No
- 사용 화면/용도: Google 인증 완료 후 백엔드가 받는 callback
- 프론트 사용 예시: 직접 호출하지 않음. Google OAuth redirect URI로 사용

## Request

### Query Parameter
| 변수명 | Type | Required | Default | Description |
|---|---|---:|---|---|
| Google OAuth query | string | Yes | - | Google이 전달하는 `code`, `state` 등 OAuth callback 값 |

### Path Variable
| 변수명 | Type | Required | Description |
|---|---|---:|---|
| 없음 | - | - | - |

### Request Body
| 변수명 | Type | Required | Description |
|---|---|---:|---|
| 없음 | - | - | - |

### multipart/form-data
없음

## Response

### Response Body
| 변수명 | Type | Description |
|---|---|---|
| 없음 | - | 런타임에서는 프론트 redirect URL로 redirect. token은 URL fragment에 포함 |

### 성공 응답 예시
```http
HTTP/1.1 302 Found
Location: {FRONTEND_REDIRECT_URL}#token=ACCESS_TOKEN&token_type=bearer&expires_in=3600
```

### 성공 응답 key 설명
| key | Type | 의미 | 프론트 사용처 |
|---|---|---|---|
| `token` | string | access token. URL fragment에 포함 | 프론트 callback route에서 파싱 후 저장 |
| `token_type` | string | 현재 `bearer` | Authorization header 구성 |
| `expires_in` | integer | access token 만료까지 남은 초 | token 만료 처리 |

### 예외 응답
| Status | 발생 상황 | 응답 예시/설명 |
|---:|---|---|
| 401 | Google OAuth 인증 실패 | `OAuth failed: ...` |
| 503 | Google OAuth 설정 없음 | `Google OAuth is not configured` |

### 참고 사항
- token은 response body나 cookie가 아니라 URL fragment로 전달된다.
- refresh token은 현재 발급하지 않는다.
- 프론트는 `/auth/callback` 같은 route에서 `window.location.hash`를 파싱해야 한다.
- 이후 인증 API 호출 시 `Authorization: Bearer <token>`을 사용한다.

---

# 로그아웃

## 기본 정보
- Method: `POST`
- Endpoint: `/api/v1/auth/logout`
- Domain: `{API_BASE_URL}`
- 인증 필요 여부: Yes
- 사용 화면/용도: 클라이언트 로그아웃 처리
- 프론트 사용 예시: 저장된 token 삭제 전/후 `POST /api/v1/auth/logout`

## Request

### Query Parameter
| 변수명 | Type | Required | Default | Description |
|---|---|---:|---|---|
| 없음 | - | - | - | - |

### Path Variable
| 변수명 | Type | Required | Description |
|---|---|---:|---|
| 없음 | - | - | - |

### Request Body
| 변수명 | Type | Required | Description |
|---|---|---:|---|
| 없음 | - | - | - |

### multipart/form-data
없음

## Response

### Response Body
| 변수명 | Type | Description |
|---|---|---|
| `status` | string | 로그아웃 처리 상태 |
| `user_id` | string | 현재 인증 사용자 id |

### 성공 응답 예시
```json
{
  "status": "logged_out",
  "user_id": "1"
}
```

### 성공 응답 key 설명
| key | Type | 의미 | 프론트 사용처 |
|---|---|---|---|
| `status` | string | 로그아웃 완료 상태 | 성공 처리 분기 |
| `user_id` | string | 로그아웃한 사용자 id | 필요 시 로그/디버그 |

### 예외 응답
| Status | 발생 상황 | 응답 예시/설명 |
|---:|---|---|
| 401 | 인증 토큰 없음/만료 | Authorization Bearer token 필요 |

### 참고 사항
- 서버에서 token blacklist를 관리하는 방식은 아니며, 클라이언트 token 폐기 성격이다.
- 프론트는 로컬 저장소/session 저장소의 token을 삭제해야 한다.

---

# 노래 목록 / 검색

## 기본 정보
- Method: `GET`
- Endpoint: `/api/v1/songs`
- Domain: `{API_BASE_URL}`
- 인증 필요 여부: No
- 사용 화면/용도: 노래 목록, 검색, 추천 전 탐색 화면
- 프론트 사용 예시: `GET /api/v1/songs?q=iu&page=1&size=20`

## Request

### Query Parameter
| 변수명 | Type | Required | Default | Description |
|---|---|---:|---|---|
| `q` | string \| null | No | `null` | 제목/아티스트 부분일치 검색 |
| `page` | integer | No | `1` | 페이지 번호. 최소 1 |
| `size` | integer | No | `20` | 페이지 크기. 최소 1, 최대 100 |

### Path Variable
| 변수명 | Type | Required | Description |
|---|---|---:|---|
| 없음 | - | - | - |

### Request Body
| 변수명 | Type | Required | Description |
|---|---|---:|---|
| 없음 | - | - | - |

### multipart/form-data
없음

## Response

### Response Body
| 변수명 | Type | Description |
|---|---|---|
| `items` | array | 노래 목록 |
| `items[].id` | integer | song id |
| `items[].title` | string | 노래 제목 |
| `items[].artist` | string | 아티스트명 |
| `items[].youtube_video_id` | string \| null | 유튜브 iframe/player 구성용 video id. 추출 실패 시 null |
| `items[].cover_image_url` | string \| null | 커버 이미지 URL. 없으면 null |
| `items[].duration_sec` | integer | 곡 길이 초 |
| `items[].genre` | string \| null | 장르/legacy 매핑값 |
| `pagination` | object | 페이지 정보 |
| `pagination.page` | integer | 현재 페이지 |
| `pagination.size` | integer | 페이지 크기 |
| `pagination.total` | integer | 전체 개수 |
| `pagination.has_next` | boolean | 다음 페이지 여부 |

### 성공 응답 예시
```json
{
  "items": [
    {
      "id": 1,
      "title": "노래 제목",
      "artist": "가수",
      "youtube_video_id": "AXx3pu6YQmQ",
      "cover_image_url": "https://img.youtube.com/vi/AXx3pu6YQmQ/hqdefault.jpg",
      "duration_sec": 180,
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

### 성공 응답 key 설명
| key | Type | 의미 | 프론트 사용처 |
|---|---|---|---|
| `items` | array | 노래 카드 목록 | 목록 렌더링 |
| `items[].youtube_video_id` | string \| null | 유튜브 영상 ID | iframe/player 구성 |
| `items[].cover_image_url` | string \| null | 노래 이미지 | 카드 썸네일 |
| `items[].duration_sec` | integer | 곡 길이 | 카드/상세 표시 |
| `pagination` | object | 페이지네이션 | 더보기/페이지 이동 |

### 예외 응답
| Status | 발생 상황 | 응답 예시/설명 |
|---:|---|---|
| 422 | `page < 1`, `size < 1`, `size > 100` | FastAPI validation error |

### 참고 사항
- Swagger에 보이는 422 Validation Error는 실제 장애가 아니라 요청값 검증 실패 시 기본 응답 예시입니다.
- `cover_image_url`은 YouTube URL 기반 추정값 또는 null일 수 있습니다.

---

# 노래 상세

## 기본 정보
- Method: `GET`
- Endpoint: `/api/v1/songs/{song_id}`
- Domain: `{API_BASE_URL}`
- 인증 필요 여부: No
- 사용 화면/용도: 노래 상세 화면, 도전 시작 전 상세 정보
- 프론트 사용 예시: `GET /api/v1/songs/1`

## Request

### Query Parameter
| 변수명 | Type | Required | Default | Description |
|---|---|---:|---|---|
| 없음 | - | - | - | - |

### Path Variable
| 변수명 | Type | Required | Description |
|---|---|---:|---|
| `song_id` | integer | Yes | 조회할 노래 id |

### Request Body
| 변수명 | Type | Required | Description |
|---|---|---:|---|
| 없음 | - | - | - |

### multipart/form-data
없음

## Response

### Response Body
| 변수명 | Type | Description |
|---|---|---|
| `id` | integer | song id |
| `title` | string | 노래 제목 |
| `artist` | string | 아티스트명 |
| `youtube_video_id` | string \| null | 유튜브 iframe/player 구성용 video id. 추출 실패 시 null |
| `cover_image_url` | string \| null | 커버 이미지 URL |
| `duration_sec` | integer | 곡 길이 초 |
| `genre` | string \| null | 장르 |
| `sections` | array | 노래 구간 목록 |
| `sections[].id` | integer | 구간 id |
| `sections[].start_time_sec` | number | 구간 시작 초 |
| `sections[].end_time_sec` | number | 구간 종료 초 |
| `sections[].label` | string | 구간 라벨 |

### 성공 응답 예시
```json
{
  "id": 1,
  "title": "노래 제목",
  "artist": "가수",
  "youtube_video_id": "AXx3pu6YQmQ",
  "cover_image_url": "https://img.youtube.com/vi/AXx3pu6YQmQ/hqdefault.jpg",
  "duration_sec": 180,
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

### 성공 응답 key 설명
| key | Type | 의미 | 프론트 사용처 |
|---|---|---|---|
| `title`, `artist` | string | 곡 기본 정보 | 상세 헤더 |
| `youtube_video_id` | string \| null | 유튜브 영상 ID | iframe/player 구성 |
| `cover_image_url` | string \| null | 커버 이미지 | 상세 이미지 |
| `sections` | array | 구간 정보 | 구간 UI/연습 구간 표시 |

### 예외 응답
| Status | 발생 상황 | 응답 예시/설명 |
|---:|---|---|
| 404 | `song_id`에 해당하는 노래 없음 | `Song {song_id} not found` |
| 422 | `song_id` 형식 오류 | FastAPI validation error |

### 참고 사항
- `sections`가 없으면 빈 배열 `[]`입니다.

---

# 음성 기반 노래 추천

## 기본 정보
- Method: `POST`
- Endpoint: `/api/v1/songs/recommend`
- Domain: `{API_BASE_URL}`
- 인증 필요 여부: No
- 사용 화면/용도: 음성 파일 업로드 후 추천 곡 목록 표시
- 프론트 사용 예시: `FormData`에 `voice_file`을 넣어 업로드

## Request

### Query Parameter
| 변수명 | Type | Required | Default | Description |
|---|---|---:|---|---|
| 없음 | - | - | - | - |

### Path Variable
| 변수명 | Type | Required | Description |
|---|---|---:|---|
| 없음 | - | - | - |

### Request Body
| 변수명 | Type | Required | Description |
|---|---|---:|---|
| 없음 | - | - | multipart/form-data 사용 |

### multipart/form-data
| 변수명 | Type | Required | Description |
|---|---|---:|---|
| `voice_file` | file(binary) | Yes | 사용자가 업로드한 추천용 음성 파일 |

프론트 예시:

```ts
const formData = new FormData();
formData.append("voice_file", file);
```

## Response

### Response Body
| 변수명 | Type | Description |
|---|---|---|
| `items` | array | 추천 결과 목록 |
| `items[].song` | object | 추천된 노래 정보 |
| `items[].song.youtube_video_id` | string \| null | 추천 곡의 유튜브 video id |
| `items[].song.cover_image_url` | string \| null | 커버 이미지 URL |
| `items[].score` | number | 추천 매칭 점수. 0~1 |
| `items[].reason` | string | 사용자에게 보여줄 추천 이유 |
| `items[].match_reason` | string | 추천 근거 코드 |
| `items[].pitch_range_match` | string | 음역대 매칭 상태 |
| `items[].difficulty_match` | string | 난이도 매칭 상태 |
| `items[].analysis_status` | string | 추천 분석 상태 |
| `method` | string | 추천 알고리즘 식별자 |

### 성공 응답 예시
```json
{
  "items": [
    {
      "song": {
        "id": 1,
        "title": "노래 제목",
        "artist": "가수",
        "youtube_video_id": "AXx3pu6YQmQ",
        "cover_image_url": "https://img.youtube.com/vi/AXx3pu6YQmQ/hqdefault.jpg",
        "duration_sec": 180,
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

### 성공 응답 key 설명
| key | Type | 의미 | 프론트 사용처 |
|---|---|---|---|
| `items[].song` | object | 추천 곡 정보 | 추천 카드 |
| `items[].score` | number | 추천 점수 | 점수/정렬 표시 |
| `items[].reason` | string | 추천 이유 | 사용자 설명 문구 |
| `items[].match_reason` | string | 내부 추천 근거 | 디버그/분석 표시 |
| `items[].pitch_range_match` | string | 음역대 적합도 | 추천 상세 |
| `items[].difficulty_match` | string | 난이도 적합도 | 추천 상세 |
| `items[].analysis_status` | string | 분석 상태 | stub/실제 분석 구분 |
| `method` | string | 추천 방식 | 디버그/표시 |

### 예외 응답
| Status | 발생 상황 | 응답 예시/설명 |
|---:|---|---|
| 422 | `voice_file` 누락/형식 오류 | FastAPI validation error |

### 참고 사항
- 현재 추천 metadata는 stub 기반일 수 있습니다.
- 실제 MFCC/음성 추천 알고리즘 연결은 후속 고도화 항목입니다.
- 프론트 FormData key는 반드시 `voice_file`입니다.

---

# 현재 사용자의 마지막 연습곡

## 기본 정보
- Method: `GET`
- Endpoint: `/api/v1/songs/last-practice`
- Domain: `{API_BASE_URL}`
- 인증 필요 여부: Yes
- 사용 화면/용도: 홈/마이페이지 최근 연습 이어하기
- 프론트 사용 예시: `GET /api/v1/songs/last-practice` with Bearer token

## Request

### Query Parameter
| 변수명 | Type | Required | Default | Description |
|---|---|---:|---|---|
| 없음 | - | - | - | - |

### Path Variable
| 변수명 | Type | Required | Description |
|---|---|---:|---|
| 없음 | - | - | - |

### Request Body
| 변수명 | Type | Required | Description |
|---|---|---:|---|
| 없음 | - | - | - |

### multipart/form-data
없음

## Response

### Response Body
| 변수명 | Type | Description |
|---|---|---|
| `song` | object \| null | 마지막 연습곡 정보 |
| `song.youtube_video_id` | string \| null | 마지막 연습곡 유튜브 video id |
| `song.cover_image_url` | string \| null | 마지막 연습곡 커버 이미지 URL |
| `last_challenge_id` | integer \| null | 마지막 챌린지 id |

### 성공 응답 예시
```json
{
  "song": {
    "id": 1,
    "title": "노래 제목",
    "artist": "가수",
    "youtube_video_id": "AXx3pu6YQmQ",
    "cover_image_url": "https://img.youtube.com/vi/AXx3pu6YQmQ/hqdefault.jpg",
    "duration_sec": 180,
    "genre": "legacy"
  },
  "last_challenge_id": 10
}
```

마지막 연습곡이 없을 때:

```json
{
  "song": null,
  "last_challenge_id": null
}
```

### 성공 응답 key 설명
| key | Type | 의미 | 프론트 사용처 |
|---|---|---|---|
| `song` | object \| null | 마지막 연습곡 | 최근 연습 카드 |
| `song.youtube_video_id` | string \| null | 유튜브 영상 ID | iframe/player 구성 |
| `song.cover_image_url` | string \| null | 곡 이미지 | 최근 연습 카드 이미지 |
| `last_challenge_id` | integer \| null | 마지막 챌린지 id | 이어하기/결과 이동 |

### 예외 응답
| Status | 발생 상황 | 응답 예시/설명 |
|---:|---|---|
| 401 | 인증 토큰 없음/만료 | Authorization Bearer token 필요 |

### 참고 사항
- 인증 필요한 API는 Authorization header에 Bearer token이 필요합니다.

---

# 챌린지 생성 / 음성 업로드

## 기본 정보
- Method: `POST`
- Endpoint: `/api/v1/songs/{song_id}/challenges`
- Domain: `{API_BASE_URL}`
- 인증 필요 여부: Yes
- 사용 화면/용도: 특정 노래 도전 시작, 음성 파일 업로드, 분석 작업 시작
- 프론트 사용 예시: `POST /api/v1/songs/1/challenges` with `FormData`

## Request

### Query Parameter
| 변수명 | Type | Required | Default | Description |
|---|---|---:|---|---|
| 없음 | - | - | - | - |

### Path Variable
| 변수명 | Type | Required | Description |
|---|---|---:|---|
| `song_id` | integer | Yes | 도전할 노래 id |

### Request Body
| 변수명 | Type | Required | Description |
|---|---|---:|---|
| 없음 | - | - | multipart/form-data 사용 |

### multipart/form-data
| 변수명 | Type | Required | Description |
|---|---|---:|---|
| `voice_file` | file(binary) | Yes | 사용자가 업로드한 음성 파일 |
| `mode` | string | No | `upload` 또는 `recording`. 기본값 `upload` |

프론트 예시:

```ts
const formData = new FormData();
formData.append("voice_file", file);
formData.append("mode", "upload");
```

## Response

### Response Body
| 변수명 | Type | Description |
|---|---|---|
| `challenge_id` | integer | 생성된 챌린지 id |
| `status` | string | `PENDING`, `PROCESSING`, `COMPLETED`, `FAILED` 중 하나 |
| `attempt_no` | integer | 해당 곡의 시도 번호 |

### 성공 응답 예시
```json
{
  "challenge_id": 123,
  "status": "PENDING",
  "attempt_no": 1
}
```

### 성공 응답 key 설명
| key | Type | 의미 | 프론트 사용처 |
|---|---|---|---|
| `challenge_id` | integer | 분석 상태/결과 조회용 id | polling과 결과 이동 |
| `status` | string | 최초 상태 | 업로드 완료 후 상태 표시 |
| `attempt_no` | integer | 시도 번호 | 회차 표시 |

### 예외 응답
| Status | 발생 상황 | 응답 예시/설명 |
|---:|---|---|
| 400 | 지원하지 않는 `mode`, 유효하지 않은 오디오 파일 | `Unsupported mode: ...` 또는 audio validation error |
| 401 | 인증 토큰 없음/만료 | Authorization Bearer token 필요 |
| 404 | `song_id`에 해당하는 노래 없음 | `Song {song_id} not found` |
| 422 | `song_id` 형식 오류, `voice_file` 누락 | FastAPI validation error |

### 참고 사항
- 프론트 FormData key는 `voice_file`입니다.
- 응답 schema에는 `message` 필드가 없습니다.
- 성공 후 `challenge_id`로 상태 polling을 시작하면 됩니다.

---

# 챌린지 분석 상태 조회

## 기본 정보
- Method: `GET`
- Endpoint: `/api/v1/challenges/{challenge_id}/status`
- Domain: `{API_BASE_URL}`
- 인증 필요 여부: Yes
- 사용 화면/용도: 업로드 후 분석 진행 상태 polling
- 프론트 사용 예시: `GET /api/v1/challenges/123/status`

## Request

### Query Parameter
| 변수명 | Type | Required | Default | Description |
|---|---|---:|---|---|
| 없음 | - | - | - | - |

### Path Variable
| 변수명 | Type | Required | Description |
|---|---|---:|---|
| `challenge_id` | integer | Yes | 조회할 챌린지 id |

### Request Body
| 변수명 | Type | Required | Description |
|---|---|---:|---|
| 없음 | - | - | - |

### multipart/form-data
없음

## Response

### Response Body
| 변수명 | Type | Description |
|---|---|---|
| `challenge_id` | integer | 챌린지 id |
| `status` | string | `PENDING`, `PROCESSING`, `COMPLETED`, `FAILED` |
| `progress_percent` | integer | 진행률. 0~100 |
| `step_message` | string \| null | 현재 단계 메시지 |
| `fail_reason` | string \| null | 실패 사유 |

### 성공 응답 예시
```json
{
  "challenge_id": 123,
  "status": "PROCESSING",
  "progress_percent": 60,
  "step_message": "음성 분석 중입니다.",
  "fail_reason": null
}
```

### 성공 응답 key 설명
| key | Type | 의미 | 프론트 사용처 |
|---|---|---|---|
| `status` | string | 분석 상태 | polling 종료/계속 여부 |
| `progress_percent` | integer | 진행률 | progress bar |
| `step_message` | string \| null | 상태 설명 | 안내 문구 |
| `fail_reason` | string \| null | 실패 사유 | 에러 표시 |

### 예외 응답
| Status | 발생 상황 | 응답 예시/설명 |
|---:|---|---|
| 401 | 인증 토큰 없음/만료 | Authorization Bearer token 필요 |
| 404 | `challenge_id` 없음 또는 내 챌린지가 아님 | `Challenge {challenge_id} not found` |
| 422 | `challenge_id` 형식 오류 | FastAPI validation error |

### 참고 사항
- `status`가 `COMPLETED`가 되면 `/feedback` 조회가 가능합니다.
- `FAILED`이면 `fail_reason`을 사용자에게 보여줄 수 있습니다.

---

# 챌린지 분석 결과 / 피드백 조회

## 기본 정보
- Method: `GET`
- Endpoint: `/api/v1/challenges/{challenge_id}/feedback`
- Domain: `{API_BASE_URL}`
- 인증 필요 여부: Yes
- 사용 화면/용도: 분석 결과, 점수, 피드백, 그래프 표시
- 프론트 사용 예시: `GET /api/v1/challenges/123/feedback`

## Request

### Query Parameter
| 변수명 | Type | Required | Default | Description |
|---|---|---:|---|---|
| 없음 | - | - | - | - |

### Path Variable
| 변수명 | Type | Required | Description |
|---|---|---:|---|
| `challenge_id` | integer | Yes | 조회할 챌린지 id |

### Request Body
| 변수명 | Type | Required | Description |
|---|---|---:|---|
| 없음 | - | - | - |

### multipart/form-data
없음

## Response

### Response Body
| 변수명 | Type | Description |
|---|---|---|
| `challenge_id` | integer | 챌린지 id |
| `song_id` | integer | 노래 id |
| `attempt_no` | integer | 시도 번호 |
| `is_mastered` | boolean | 마스터 여부 |
| `scores` | object | 점수 묶음 |
| `scores.overall` | number | 종합 점수 |
| `scores.pitch` | number | 음정 점수 |
| `scores.rhythm` | number | 박자 점수 |
| `scores.breath` | number | 호흡 점수 |
| `feedback` | object | 텍스트 피드백 |
| `feedback.singrow_point` | string | 종합 피드백 문구 |
| `feedback.section_feedbacks` | array | 구간별 피드백 목록 |
| `feedback.section_feedbacks[].category` | string | 피드백 종류. `pitch`, `rhythm`, `breath` 중 하나 |
| `feedback.section_feedbacks[].start_time_sec` | number | 피드백 구간 시작 초 |
| `feedback.section_feedbacks[].end_time_sec` | number | 피드백 구간 종료 초 |
| `feedback.section_feedbacks[].message` | string | 구간 피드백 문구 |
| `pitch_graph` | object | 음정 그래프 데이터 |
| `pitch_graph.duration` | number | 그래프 전체 길이 초 |
| `pitch_graph.original` | array | 원곡 pitch 시계열 |
| `pitch_graph.original[].time` | number | 원곡 포인트 시간 초 |
| `pitch_graph.original[].pitch` | number \| null | 원곡 MIDI pitch. 없으면 null |
| `pitch_graph.user` | array | 사용자 pitch 시계열 |
| `pitch_graph.user[].time` | number | 사용자 포인트 시간 초 |
| `pitch_graph.user[].pitch` | number \| null | 사용자 MIDI pitch. 없으면 null |
| `previous_comparison` | object \| null | 이전 시도와 비교 |

### 성공 응답 예시
```json
{
  "challenge_id": 123,
  "song_id": 1,
  "attempt_no": 2,
  "is_mastered": false,
  "scores": {
    "overall": 80.0,
    "pitch": 82.5,
    "rhythm": 78.0,
    "breath": 75.0
  },
  "feedback": {
    "singrow_point": "전체적으로 안정적입니다.",
    "section_feedbacks": [
      {
        "category": "pitch",
        "start_time_sec": 12.0,
        "end_time_sec": 18.0,
        "message": "고음 구간에서 음정이 조금 흔들립니다."
      },
      {
        "category": "rhythm",
        "start_time_sec": 12.0,
        "end_time_sec": 18.0,
        "message": "박자는 대체로 정확합니다."
      },
      {
        "category": "breath",
        "start_time_sec": 12.0,
        "end_time_sec": 18.0,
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
      "current": 80.0,
      "diff": 7.0
    },
    "categories": [
      {
        "key": "pitch",
        "label": "음정",
        "previous": 70.0,
        "current": 82.5,
        "diff": 12.5
      },
      {
        "key": "rhythm",
        "label": "박자",
        "previous": 79.0,
        "current": 78.0,
        "diff": -1.0
      },
      {
        "key": "breath",
        "label": "호흡",
        "previous": 69.0,
        "current": 75.0,
        "diff": 6.0
      }
    ]
  }
}
```

### 성공 응답 key 설명
| key | Type | 의미 | 프론트 사용처 |
|---|---|---|---|
| `scores` | object | 종합/영역별 점수 | 결과 점수 UI |
| `feedback.singrow_point` | string | 종합 피드백 | 피드백 카드 |
| `feedback.section_feedbacks` | array | 구간별/카테고리별 피드백 | 피드백 리스트 |
| `pitch_graph` | object | 음정 그래프 데이터 | 차트 |
| `previous_comparison` | object \| null | 이전 시도 대비 변화 | 성장 비교 UI |

### 예외 응답
| Status | 발생 상황 | 응답 예시/설명 |
|---:|---|---|
| 401 | 인증 토큰 없음/만료 | Authorization Bearer token 필요 |
| 404 | `challenge_id` 없음, 내 챌린지가 아님, 피드백 없음 | `Challenge ... not found` 또는 `Feedback ... not generated` |
| 409 | 분석 미완료 상태에서 조회 | `Challenge {challenge_id} not completed` |
| 422 | `challenge_id` 형식 오류 | FastAPI validation error |

### 참고 사항
- `/result` endpoint는 없고, 분석 결과/피드백은 `/feedback` 기준입니다.
- `scores.total`, `chart_data`, `feedback.summary/pitch/rhythm/breath`는 이전 문서 형식이며 현재 Swagger 기준은 `scores.overall`, `pitch_graph`, `feedback.singrow_point`, `feedback.section_feedbacks`입니다.
- `section_feedbacks[].category`는 `pitch`, `rhythm`, `breath` 중 하나입니다.

---

# 도전한 곡 히스토리

## 기본 정보
- Method: `GET`
- Endpoint: `/api/v1/history/songs`
- Domain: `{API_BASE_URL}`
- 인증 필요 여부: Yes
- 사용 화면/용도: 마이페이지/히스토리에서 도전한 곡 목록 표시
- 프론트 사용 예시: `GET /api/v1/history/songs?status=all&sort=recent&page=1&size=20`

## Request

### Query Parameter
| 변수명 | Type | Required | Default | Description |
|---|---|---:|---|---|
| `status` | string enum | No | `all` | `all`, `attempting`, `mastered` |
| `sort` | string enum | No | `recent` | `recent`, `best` |
| `page` | integer | No | `1` | 페이지 번호. 최소 1 |
| `size` | integer | No | `20` | 페이지 크기. 최소 1, 최대 100 |

### Path Variable
| 변수명 | Type | Required | Description |
|---|---|---:|---|
| 없음 | - | - | - |

### Request Body
| 변수명 | Type | Required | Description |
|---|---|---:|---|
| 없음 | - | - | - |

### multipart/form-data
없음

## Response

### Response Body
| 변수명 | Type | Description |
|---|---|---|
| `items` | array | 곡별 히스토리 목록 |
| `items[].song_id` | integer | 노래 id |
| `items[].song` | object | 노래 정보. `youtube_video_id`, `cover_image_url` 포함 |
| `items[].best_score` | number \| null | 최고 점수 |
| `items[].last_attempt_at` | string \| null | 마지막 시도 시각 |
| `items[].total_attempts` | integer | 총 시도 횟수 |
| `items[].is_mastered` | boolean | 마스터 여부 |
| `pagination` | object | 페이지 정보 |

### 성공 응답 예시
```json
{
  "items": [
    {
      "song_id": 1,
      "song": {
        "id": 1,
        "title": "노래 제목",
        "artist": "가수",
        "youtube_video_id": "AXx3pu6YQmQ",
        "cover_image_url": "https://img.youtube.com/vi/AXx3pu6YQmQ/hqdefault.jpg",
        "duration_sec": 180,
        "genre": "legacy"
      },
      "best_score": 88.5,
      "last_attempt_at": "2026-05-29T12:00:00",
      "total_attempts": 3,
      "is_mastered": false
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

### 성공 응답 key 설명
| key | Type | 의미 | 프론트 사용처 |
|---|---|---|---|
| `items[].song` | object | 곡 정보 | 히스토리 카드 |
| `best_score` | number \| null | 최고 점수 | 카드 점수 |
| `last_attempt_at` | string \| null | 최근 시도 | 정렬/표시 |
| `total_attempts` | integer | 누적 시도 | 히스토리 표시 |

### 예외 응답
| Status | 발생 상황 | 응답 예시/설명 |
|---:|---|---|
| 401 | 인증 토큰 없음/만료 | Authorization Bearer token 필요 |
| 422 | query parameter enum/범위 오류 | FastAPI validation error |

### 참고 사항
- 인증 필요한 API는 Authorization header에 Bearer token이 필요합니다.

---

# 해당 곡의 도전별 피드백 이력

## 기본 정보
- Method: `GET`
- Endpoint: `/api/v1/history/songs/{song_id}/feedbacks`
- Domain: `{API_BASE_URL}`
- 인증 필요 여부: Yes
- 사용 화면/용도: 특정 곡의 회차별 피드백 목록
- 프론트 사용 예시: `GET /api/v1/history/songs/1/feedbacks?page=1&size=20`

## Request

### Query Parameter
| 변수명 | Type | Required | Default | Description |
|---|---|---:|---|---|
| `page` | integer | No | `1` | 페이지 번호. 최소 1 |
| `size` | integer | No | `20` | 페이지 크기. 최소 1, 최대 100 |

### Path Variable
| 변수명 | Type | Required | Description |
|---|---|---:|---|
| `song_id` | integer | Yes | 조회할 노래 id |

### Request Body
| 변수명 | Type | Required | Description |
|---|---|---:|---|
| 없음 | - | - | - |

### multipart/form-data
없음

## Response

### Response Body
| 변수명 | Type | Description |
|---|---|---|
| `items` | array | 피드백 이력 |
| `items[].challenge_id` | integer | 챌린지 id |
| `items[].attempt_no` | integer | 시도 번호 |
| `items[].completed_at` | string \| null | 완료 시각 |
| `items[].scores` | object | 점수 |
| `items[].summary` | string | 요약 피드백 |
| `pagination` | object | 페이지 정보 |

### 성공 응답 예시
```json
{
  "items": [
    {
      "challenge_id": 123,
      "attempt_no": 1,
      "completed_at": "2026-05-29T12:00:00",
      "scores": {
        "pitch": 82.5,
        "rhythm": 78.0,
        "breath": 75.0,
        "total": 80.0
      },
      "summary": "전체적으로 안정적입니다."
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

### 성공 응답 key 설명
| key | Type | 의미 | 프론트 사용처 |
|---|---|---|---|
| `challenge_id` | integer | 결과 상세 조회 id | 상세 이동 |
| `attempt_no` | integer | 시도 번호 | 회차 표시 |
| `scores` | object | 영역별 점수 | 점수 표시 |
| `summary` | string | 요약 피드백 | 리스트 카드 |

### 예외 응답
| Status | 발생 상황 | 응답 예시/설명 |
|---:|---|---|
| 401 | 인증 토큰 없음/만료 | Authorization Bearer token 필요 |
| 404 | `song_id`에 해당하는 노래 없음 | `Song {song_id} not found` |
| 422 | path/query 형식 오류 | FastAPI validation error |

### 참고 사항
- 해당 사용자의 피드백 이력만 조회됩니다.

---

# 해당 곡의 점수 추이

## 기본 정보
- Method: `GET`
- Endpoint: `/api/v1/history/songs/{song_id}/scores`
- Domain: `{API_BASE_URL}`
- 인증 필요 여부: Yes
- 사용 화면/용도: 곡별 점수 변화 그래프
- 프론트 사용 예시: `GET /api/v1/history/songs/1/scores?limit=20`

## Request

### Query Parameter
| 변수명 | Type | Required | Default | Description |
|---|---|---:|---|---|
| `limit` | integer | No | `20` | 가져올 점수 포인트 수. 최소 1, 최대 100 |

### Path Variable
| 변수명 | Type | Required | Description |
|---|---|---:|---|
| `song_id` | integer | Yes | 조회할 노래 id |

### Request Body
| 변수명 | Type | Required | Description |
|---|---|---:|---|
| 없음 | - | - | - |

### multipart/form-data
없음

## Response

### Response Body
| 변수명 | Type | Description |
|---|---|---|
| `song_id` | integer | 노래 id |
| `items` | array | 점수 시계열 |
| `items[].attempt_no` | integer | 시도 번호 |
| `items[].completed_at` | string \| null | 완료 시각 |
| `items[].pitch` | number | 음정 점수 |
| `items[].rhythm` | number | 박자 점수 |
| `items[].breath` | number | 호흡 점수 |
| `items[].total` | number | 총점 |

### 성공 응답 예시
```json
{
  "song_id": 1,
  "items": [
    {
      "attempt_no": 1,
      "completed_at": "2026-05-29T12:00:00",
      "pitch": 82.5,
      "rhythm": 78.0,
      "breath": 75.0,
      "total": 80.0
    }
  ]
}
```

### 성공 응답 key 설명
| key | Type | 의미 | 프론트 사용처 |
|---|---|---|---|
| `items` | array | 점수 변화 목록 | 그래프 |
| `attempt_no` | integer | 시도 번호 | x축/라벨 |
| `pitch`, `rhythm`, `breath`, `total` | number | 점수 | 그래프 series |

### 예외 응답
| Status | 발생 상황 | 응답 예시/설명 |
|---:|---|---|
| 401 | 인증 토큰 없음/만료 | Authorization Bearer token 필요 |
| 404 | `song_id`에 해당하는 노래 없음 | `Song {song_id} not found` |
| 422 | path/query 형식 오류 | FastAPI validation error |

### 참고 사항
- 그래프용 시계열 API입니다.

---

# 현재 사용자 통계

## 기본 정보
- Method: `GET`
- Endpoint: `/api/v1/user/stats`
- Domain: `{API_BASE_URL}`
- 인증 필요 여부: Yes
- 사용 화면/용도: 마이페이지 통계 카드
- 프론트 사용 예시: `GET /api/v1/user/stats` with Bearer token

## Request

### Query Parameter
| 변수명 | Type | Required | Default | Description |
|---|---|---:|---|---|
| 없음 | - | - | - | - |

### Path Variable
| 변수명 | Type | Required | Description |
|---|---|---:|---|
| 없음 | - | - | - |

### Request Body
| 변수명 | Type | Required | Description |
|---|---|---:|---|
| 없음 | - | - | - |

### multipart/form-data
없음

## Response

### Response Body
| 변수명 | Type | Description |
|---|---|---|
| `total_challenges` | integer | 총 챌린지 수 |
| `total_practice_time_sec` | integer | 총 연습 시간 초 |
| `mastered_songs_count` | integer | 마스터한 곡 수 |
| `attempting_songs_count` | integer | 연습 중인 곡 수 |
| `current_streak_days` | integer | 현재 연속 연습일 |
| `best_total_score` | number \| null | 최고 총점 |
| `average_total_score` | number \| null | 평균 총점 |

### 성공 응답 예시
```json
{
  "total_challenges": 10,
  "total_practice_time_sec": 0,
  "mastered_songs_count": 2,
  "attempting_songs_count": 5,
  "current_streak_days": 3,
  "best_total_score": 92.5,
  "average_total_score": 81.2
}
```

### 성공 응답 key 설명
| key | Type | 의미 | 프론트 사용처 |
|---|---|---|---|
| `total_challenges` | integer | 누적 도전 수 | 통계 카드 |
| `total_practice_time_sec` | integer | 누적 연습 시간 | 통계 카드. 현재 계산값 확인 필요 |
| `mastered_songs_count` | integer | 마스터 곡 수 | 통계 카드 |
| `attempting_songs_count` | integer | 연습 중 곡 수 | 통계 카드 |
| `current_streak_days` | integer | 연속 연습일 | streak 표시 |
| `best_total_score` | number \| null | 최고 점수 | 통계 카드 |
| `average_total_score` | number \| null | 평균 점수 | 통계 카드 |

### 예외 응답
| Status | 발생 상황 | 응답 예시/설명 |
|---:|---|---|
| 401 | 인증 토큰 없음/만료 | Authorization Bearer token 필요 |

### 참고 사항
- 인증 필요한 API는 Authorization header에 Bearer token이 필요합니다.
- `total_practice_time_sec`는 현재 서비스 로직상 0일 수 있어 후속 계산 로직 확인이 필요합니다.

---

# Health

## 기본 정보
- Method: `GET`
- Endpoint: `/api/v1/health`
- Domain: `{API_BASE_URL}`
- 인증 필요 여부: No
- 사용 화면/용도: 서버 상태 확인, 배포/모니터링
- 프론트 사용 예시: `GET /api/v1/health`

## Request

### Query Parameter
| 변수명 | Type | Required | Default | Description |
|---|---|---:|---|---|
| 없음 | - | - | - | - |

### Path Variable
| 변수명 | Type | Required | Description |
|---|---|---:|---|
| 없음 | - | - | - |

### Request Body
| 변수명 | Type | Required | Description |
|---|---|---:|---|
| 없음 | - | - | - |

### multipart/form-data
없음

## Response

### Response Body
| 변수명 | Type | Description |
|---|---|---|
| `status` | string | 서버 상태 |
| `app` | string | 앱 이름 |
| `env` | string | 실행 환경 |

### 성공 응답 예시
```json
{
  "status": "ok",
  "app": "Singrow",
  "env": "production"
}
```

### 성공 응답 key 설명
| key | Type | 의미 | 프론트 사용처 |
|---|---|---|---|
| `status` | string | 서버 정상 여부 | 헬스체크 |
| `app` | string | 앱 이름 | 디버그 |
| `env` | string | 실행 환경 | 디버그 |

### 예외 응답
| Status | 발생 상황 | 응답 예시/설명 |
|---:|---|---|
| 없음 | - | 일반적으로 서버가 응답하지 않으면 네트워크/서버 장애로 판단 |

### 참고 사항
- 인증이 필요 없는 health check API입니다.

---

# RDS/DB 참고 요약

- RDS `singrow-db-1` 연결 완료.
- 기존 `songs` 301개 이관 완료.
- `songs.cover_image_url` 컬럼 추가 완료.
- `cover_image_url`은 YouTube URL에서 video id를 추출할 수 있으면 `https://img.youtube.com/vi/{video_id}/hqdefault.jpg` 형태로 채움.
- 추출 실패 시 `cover_image_url`은 `null`.
- `DATABASE_URL`, DB password, JWT secret, Google secret, ngrok authtoken, GitHub token은 문서에 쓰지 않음.

# Acoustic 분석 엔진 통합 계획 (Step 7-2)

연제환님이 제공한 PESTO/Librosa 기반 분석 코드를 FastAPI 백엔드 (현재 stub) 에
어떻게 연결할지 결정하기 위한 사전 분석. 이 문서는 **설계만** 다루며, 본 PR 에서는
실제 통합 / Dockerfile 수정 / `ANALYSIS_ENGINE_MODE=local` 구현을 하지 않는다.

연계 문서:
- [`/Users/hi_flora/voicerecom-backend/requirements-analysis.txt`](../requirements-analysis.txt) — 잠정 의존성 초안
- [`/Users/hi_flora/voicerecom-backend/deploy.md`](../deploy.md) — 운영 배포 절차 (Phase 1 stub 기준)

---

## 1. vendor 보관 결과

| 절대경로 | 크기 (bytes) | 역할 |
|---|---|---|
| `/Users/hi_flora/voicerecom-backend/app/analysis/vendor/process_vocal_masked_v5.py` | 13,319 | 음성 파일에서 vocal feature 추출 (`.npz` 저장 포함) |
| `/Users/hi_flora/voicerecom-backend/app/analysis/vendor/test_match_v27_range_segments.py` | 109,418 | (참조용) 가이드 npz vs 사용자 음성 비교 → 점수/CSV/플롯 출력. matplotlib 본문 import. |
| `/Users/hi_flora/voicerecom-backend/app/analysis/vendor/test_match_v27_server_json.py` | 115,318 | **★ 우선 통합 경로**. matplotlib 제거 + `final_match_engine` 이 JSON dict 반환. |
| `/Users/hi_flora/voicerecom-backend/app/analysis/vendor/song_mapping.json` | 79,515 | 301곡의 외부 ID → (title, artist, npz 파일명) 매핑 |

참조 자료:

| 절대경로 | 크기 (bytes) | 역할 |
|---|---|---|
| `/Users/hi_flora/voicerecom-backend/docs/samples/match_karaoke_v25.csv` | 60,109 | `karaoke` 모드 실행 결과 debug CSV (244 rows × 57 cols). 어댑터 검증 reference. |

원본 로직은 그대로 보관. AST 파싱으로 모든 .py 가 valid Python 임을 검증, song_mapping.json 은 valid JSON (301 entries) 임을 검증 완료.

---

## 2. 파일별 구조 분석

### 2.1 `process_vocal_masked_v5.py` (397 lines)

**Public 함수 4개**

| L# | signature | 호출 위치 |
|---|---|---|
| 222 | `extract_vocal_features(audio_path) -> dict` | 서버 어댑터에서 사용자 음성 처리 시 호출 |
| 286 | `save_vocal_features(audio_path, output_path, source_url="") -> None` | 가이드 npz 사전 생성 도구 (운영 컨테이너 비사용) |
| 308 | `auto_pipeline(song_list_file) -> None` | 가이드 npz 사전 생성 도구 (운영 컨테이너 비사용) |
| 375 | `main()` | argparse 진입점 (CLI) |

**핵심 contract**: `extract_vocal_features(audio_path) -> dict` 가 반환하는 dict 의 keys (코드에서 추정):
`pitch_series`, `pitch_times`, `pitch_confidence`, `valid_mask`, `rms_series`, `onset_series`,
`spectral_centroid_series`, `spectral_rolloff_series`, `zero_crossing_rate_series`,
`harmonic_ratio_series`, `sample_rate`, `frame_hz`, `feature_schema_version="v6_voice_quality"` +
mask diagnostics.

**의존성** (top-level import): `argparse`, `librosa`, `numpy`, `pesto`, `scipy.signal.savgol_filter`, `torch`, `os`, `random`, `shutil`, `subprocess`, `time`.
실제 무거운 의존: librosa / numpy / pesto / torch / scipy.

**위험 요소**: 없음 (matplotlib X / csv X / logging X / 파일 IO 는 함수 내부에서만).

**argparse**: `--audio`, `--out`, `--songs`, `--source-url`. 서버에서는 호출하지 않음.

---

### 2.2 `test_match_v27_range_segments.py` (2,514 lines) — 참조용

이 버전은 **서버 통합에 사용하지 않는다**. 본문에 matplotlib/CSV/FileHandler 가 module top-level 에 포함되어 있어 컨테이너 사이즈, IO 권한, 입출력 부수효과 모두 불리하다. server_json 변종(§2.3)을 받은 직후부터 우선 경로는 그쪽이며, 이 버전은 알고리즘 튜닝 변경분 추적용 reference 로만 vendor 에 남겨둔다.

핵심 차이를 표로 요약:

| 항목 | range_segments (이 버전) | server_json (§2.3) |
|---|---|---|
| matplotlib import | top-level `import matplotlib.pyplot as plt` (L7) | 제거됨 ✓ |
| `final_match_engine` 반환 | `(pitch, rhythm, total)` tuple | JSON-ready dict (status/scores/key/summary/metrics/charts/events/...) |
| show_plot 인자 | 있음 (`True` 기본) | 제거됨 |
| debug_csv 인자 | 있음 (CSV 출력) | 제거됨 (`_write_debug_csv` 는 dead code) |
| diag 노출 | 외부 미공개 | `_build_server_payload` 가 가공해서 dict 로 반환 |
| logging.basicConfig + FileHandler | module top-level | **동일하게 module top-level** (양쪽 모두 미해결) |

**의존성** (top-level import): `argparse`, `csv`, `librosa`, `logging`, `matplotlib.pyplot as plt`, `numpy`, `process_vocal_masked_v5.extract_vocal_features`.

**argparse**: `--audio`, `--ref`, `--mode`, `--no-plot`, `--debug-csv`. 서버에서는 호출하지 않음.

---

### 2.3 `test_match_v27_server_json.py` (2,741 lines) — ★ 우선 통합 경로

연제환님이 위 §2.2 버전을 server-friendly 하게 가공한 변종. 구조 정적 분석(AST + grep) 결과:

**Public 함수 2개**

| L# | signature | 비고 |
|---|---|---|
| 2638 | `final_match_engine(audio_path, ref_npz_path, mode="normal") -> dict` | 정상 → status="ok" 페이로드 / 실패 → status="error" 페이로드. 항상 dict 반환. |
| 2719 | `main()` | argparse 진입점 (CLI, 서버 미사용) |

**63개 top-level 함수** 중 1개만 public. 나머지 61개는 underscore prefix.

**152개 module-level 상수** — §2.2 와 동일한 튜닝 파라미터 (수치 일치 검증은 따로 안 함, 알고리즘은 동일하다고 가정).

**의존성** (top-level import, L1-L10):
```python
import argparse
import csv
import json
import logging
import time

import librosa
import numpy as np

from process_vocal_masked_v5 import extract_vocal_features
```

**위험 요소 점검**:

1. **matplotlib** — **해소** ✓. import 자체에 없음.

2. **logging.basicConfig + FileHandler** (L162-L169) — **여전히 module-level**.
   ```python
   logging.basicConfig(
       level=logging.INFO,
       format="%(asctime)s - %(levelname)s - %(message)s",
       handlers=[
           logging.FileHandler("vocal_analysis.log", encoding="utf-8"),
           logging.StreamHandler(),
       ],
   )
   ```
   - 모듈 import 즉시 cwd 에 `vocal_analysis.log` 생성 시도.
   - 컨테이너 `appuser` 가 cwd `/app` 에 쓰기 실패하면 import 가 PermissionError 로 죽음.
   - **대응 옵션** (Step 7-2 통합 PR 에서 선택):
     - (A) **monkey-patch (vendor 무수정)**: 어댑터에서 vendor 모듈 import 직전에 `logging.FileHandler` 를 일시적으로 `logging.NullHandler` 로 대체 후 import 완료되면 원복. 사용자 지시 "원본 로직 수정 최소화" 완전 준수. **권장**.
     - (B) **로그 디렉토리 보장**: Dockerfile 에서 `WORKDIR /app` 에 `appuser` 쓰기 권한 부여 + `vocal_analysis.log` 의 size 제한 / logrotate. 의존성 최소.
     - (C) **vendor 본문 한 줄 패치**: L162-L169 의 `basicConfig` 블록을 `if __name__ == "__main__":` 안으로 이동. 사용자 지시 위반 우려로 비권장.
   - 권장: (A). 구현은 어댑터에서 약 8 줄.

3. **csv top-level import** (L2) — **무해**. `_write_debug_csv` (L2107) 는 정의만 있고 호출되지 않음 (grep 으로 호출 0건 확인). stdlib 이라 별도 의존성 추가도 없음. **dead code**.

4. **`final_match_engine` 반환** — **해소** ✓. 항상 dict 반환:
   - **정상**: `_build_server_payload(...)` (L2522-L2635) 의 결과
   - **실패**:
     - audio 길이 초과 → `{"status": "error", "error": {"code": "audio_too_long", "durationSec", "maxDurationSec"}}`
     - 노트 부족 → `{"status": "error", "error": {"code": "not_enough_notes", "userNotes", "refNotes"}}`
     - 그 외 Exception → `{"status": "error", "error": {"code": "analysis_error", "message"}}`
   - 모든 dict 에 `version: "v27-server-json"` + `status: "ok"|"error"` 가 있어 서버 측 분기가 쉽다.

5. **`extract_vocal_features` import 경로** (L10) — `from process_vocal_masked_v5 import extract_vocal_features` 는 vendor 폴더 안에 같이 있으므로 **vendor 디렉토리를 `sys.path` 에 추가**해서 import 해야 한다. 어댑터 측 처리:
   - 옵션 (a) `sys.path.insert(0, str(VENDOR_DIR))` 후 `from test_match_v27_server_json import final_match_engine`
   - 옵션 (b) `importlib.util.spec_from_file_location` 으로 vendor 경로 직접 로드
   - 권장: (a) — 단순. 단 vendor 폴더 안의 다른 .py 이름과 sys.modules 충돌 가능성을 의식해서, 어댑터 안에서 한 번만 import 한 후 캐시.

**반환 dict 스키마** (정상 경로, `_build_server_payload` 가 만드는 키 트리):

```text
version: "v27-server-json"
status: "ok"
input: { audioPath, refPath, mode }
scores: { total, pitch, rhythm }            ← AnalysisResult.pitch/rhythm/total 직결
key:    { appliedShiftSemitone, displayShiftSemitone, octaveShift }
summary:
  userNotes, refNotes
  matched
  missed: { total, hard, soft, ornament }
  extra:  { total, hard, soft, ornament }
  phrases
  repair: { accepted, attempts, anchorWindows, radiusWindows }
  karaokeCleanup: { ... }
metrics:
  pitch:  { contextCorrMean, contourScore, pitchBdgScore, in100, in200, in300 }
  rhythm: { timingDecayScore, rawTimingDecayScore, intervalScore, durationScore,
            recoveryScore, timingMaeMs, over500Ratio, late800Count, lowContextLateCount }
  vocal:  { feedbackCounts, rangeDropCount, rangeDropSegmentCount,
            rangeDropPenalty, rangeDropMaxSemitone }
charts:                                      ← chart_data_json 후보 (다운샘플 cap 적용됨)
  pitch: [...], rhythm: [...]
events:
  feedback: [...]                            ← AnalysisResult.feedback_summary.feedback_events
  rangeDropSegments: [...]
feedbackSummary:                             ← gemini_feedback_service 직접 입력 후보
  scores: { total, pitch, rhythm }
  counts: { ... }
  topEvents: [...] (max 6)
  rangeDropSegments: [...]
  notes: { matched, missed, extra }
  rhythm: { timingMaeMs, over500Ratio }
latencySec
```

**JSON-safe 변환은 이미 vendor 가 처리**: `_json_number` (L2375), `_json_int` (L2385), `_json_clean` (L2392) 가 numpy → 기본 타입 변환을 vendor 안에서 끝낸다. 어댑터에서 별도 `_json_safe` 가 거의 불필요해진다 (남아있는 numpy 객체는 `diag.get(...)` 으로 추출되지 않은 부분 정도).

**argparse**: `--audio`, `--ref`, `--mode {normal,karaoke}`, `--output-json`. 서버에서는 호출하지 않음.

---

### 2.4 `song_mapping.json` (301 entries)

**구조**:

```json
"SN_0001": {
  "title": "0+0",
  "artist": "한로로",
  "file_name": "0+0.npz",
  "feature_path": "./vocal_features/0+0.npz"
}
```

- 301곡 (SN_0001 ~ SN_0301)
- 모든 entry 가 동일 4 필드: `title`, `artist`, `file_name`, `feature_path`
- 모든 `file_name` 은 `.npz` 확장자
- 모든 `feature_path` 는 `./vocal_features/` prefix

**중요 이슈: 한글 mojibake**

- 301 entries 중 **299 entries 의 한글이 깨져 있음**.
- 깨진 패턴 예: `"한로로"` → `"í\x95\x9cë¡\x9cë¡\x9c"`.
- 원인: UTF-8 인코딩 한글 바이트열을 latin-1 로 잘못 decode 한 뒤 다시 UTF-8 로 저장한 상태 (mojibake).
- **복원 가능**: `bad.encode("latin-1").decode("utf-8")` 로 정상 한글로 되돌릴 수 있음을 검증 완료.
- 영향:
  - DB seed 시 그대로 적재하면 사용자가 곡 검색에서 `'한로로'` 입력해도 매칭 안 됨.
  - `file_name` / `feature_path` 도 동일하게 깨져 있어, 실제 .npz 파일이 mojibake 형태로 저장돼 있다면 그대로, 정상 한글 파일명으로 저장돼 있다면 mapping JSON 만 보정해야 함.
- **결정 보류 (연제환님 확인 필요)**:
  1. 실제 .npz 파일들의 실제 파일명이 mojibake 인지 정상 UTF-8 한글인지 — 한 곡 (예: `한로로 - 0+0`) 의 실제 파일을 받아 ls 로 확인
  2. 원본 song_mapping 작성 환경 (Windows cp949? macOS? Linux?) 확인 후 인코딩 정상화한 JSON 재발급 요청 또는 우리 쪽에서 복원 스크립트 적용
- 처리 방침: 본 PR 에서는 **mojibake 그대로 보관**. 통합 PR 시 정상화 스크립트 작성 + 시드 적용.

---

## 3. 서버용 어댑터 설계안

### 3.1 모듈 구조 (예정)

```
app/analysis/
├── __init__.py
├── stub.py                     # 기존 StubResult (변경 없음)
├── engine.py                   # 신규: 모드 분기 (stub | local), AnalysisResult 데이터클래스
├── local_engine.py             # 신규: vendor 호출 어댑터 (sys.path 주입 + FileHandler monkey-patch + dict→AnalysisResult 매핑)
└── vendor/
    ├── __init__.py
    ├── gemini_feedback_lite.py             # (Step 7-1)
    ├── process_vocal_masked_v5.py          # (Step 7-2a)
    ├── test_match_v27_range_segments.py    # (Step 7-2a, 참조용)
    ├── test_match_v27_server_json.py       # (Step 7-2f, 우선 통합 경로)
    └── song_mapping.json                   # (Step 7-2a)
```

### 3.2 AnalysisResult 제안 스키마

기존 `StubResult` 와 호환되도록 같은 필드명 + 추가 메타 필드.

```python
@dataclass
class AnalysisResult:
    # 점수 (StubResult 와 동일)
    pitch_score: float
    rhythm_score: float
    breath_score: float
    total_score: float
    # 텍스트 (StubResult 와 동일)
    summary: str
    pitch_text: str
    rhythm_text: str
    breath_text: str
    # 차트 (StubResult 와 동일 — list[dict])
    chart_data: list[dict]
    # 추가 메타 (acoustic 모드 전용 — Gemini 피드백 입력으로 사용)
    feedback_summary: dict     # gemini_feedback_service.build_feedback_summary_from_*() 입력 호환
    diagnostics: dict | None   # diag 원본 (디버그용, DB 미저장)
```

`feedback_summary` 키 (`gemini_feedback_service.build_feedback_summary_from_stub` 참조):
`note_counts`, `pitch_error_stats_st`, `timing_error_stats_ms`, `feedback_events`, `_scores`.

### 3.3 JSON 변환 전략

server_json 진입점은 이미 `_json_number` / `_json_int` / `_json_clean` 로 numpy → 기본 타입 변환을 vendor 내부에서 완료한다 (§2.3). 어댑터에서 별도 `_json_safe` 헬퍼는 사실상 불필요. 다만 다음 두 경우는 어댑터에서 한 번 더 sweep 해야 한다:
- `status="error"` 페이로드에 `numpy` 값이 섞여 들어올 가능성 (예: `durationSec` 은 `_json_number` 를 거치지만 향후 vendor 업데이트로 누락 가능).
- 어댑터가 vendor dict 외에 자체적으로 합치는 메타데이터 (예: `song_id`, `attempt_no`).

따라서 어댑터에서는 가벼운 `_ensure_json_safe(value)` 만 보조용으로 둔다 (변경: 4~6 줄).

`chart_data` 는 server_json 이 `charts.pitch` / `charts.rhythm` 로 이미 max_points 다운샘플을 적용한다 (`_chart_points` L2469). 별도 다운샘플 불필요.

### 3.4 통합 흐름 (`local_engine.run_analysis`) — server_json 채택

```
사용자 .mp3 (S3 또는 LOCAL_STORAGE_DIR)
   │
   ▼ ① 어댑터 module-load 1회 작업:
   │     - sys.path 에 vendor 디렉토리 prepend
   │     - `logging.FileHandler` monkey-patch → `NullHandler` (8줄)
   │     - `from test_match_v27_server_json import final_match_engine` 캐시
   │     - monkey-patch 원복 (vendor import 종료 후)
   │
   ▼ ② local_engine.run_analysis(audio_path, guide_npz_path, song_id, ...) 호출
   │
   ▼ ③ final_match_engine(audio_path, guide_npz_path, mode="normal") -> dict 호출
   │     (내부에서 extract_vocal_features → 노트 추출 → 정렬 → repair → 점수 →
   │      classify_vocal_feedback → _build_server_payload)
   │
   ▼ ④ dict["status"] 분기:
   │     - "ok" → ⑤ 로
   │     - "error" → AnalysisError 예외 + challenge.status=FAILED, fail_reason=error.code 로 종료
   │
   ▼ ⑤ AnalysisResult 매핑 (1:1):
   │     pitch_score   = scores.pitch
   │     rhythm_score  = scores.rhythm
   │     breath_score  = feedbackSummary.scores 에서 별도 산정 또는 vocal 카운트 기반 환산
   │     total_score   = scores.total
   │     chart_data    = charts (pitch + rhythm 합쳐서 list[dict] 형태로)
   │     feedback_summary = feedbackSummary  (gemini_feedback_service 직접 입력)
   │     diagnostics   = 원본 dict 전체 (DB 미저장, 로깅용)
   │
   ▼ ⑥ (FEEDBACK_ENGINE_MODE=gemini)
   │     gemini_feedback_service.generate_gemini_feedback(song_title, feedback_summary) 호출
   │     실패 시 acoustic 기반 텍스트 (feedback events 요약) 폴백
   │
   ▼ ⑦ challenge_service 가 DB 저장 (Challenge + Feedback)
```

핵심 단순화 포인트:
- vendor 본문 패치 PR (구 §6 의 7-2b) 불필요. monkey-patch 로 해결.
- `_json_safe` 대량 변환 불필요. vendor 가 이미 처리.
- private 함수 직접 import 불필요. `final_match_engine` 한 줄 호출.
- error 분기 명확. dict["status"] 만 보면 끝.

### 3.5 DB Song 모델 매핑 옵션

현재 `Song.id` 는 int autoincrement. song_mapping.json 은 `SN_0001` 형식 외부 코드 사용.

**옵션 A**: `Song` 테이블에 `external_code` + `guide_npz_key` 컬럼 추가

```python
class Song(Base):
    id: Mapped[int] = ...           # 기존 PK 유지
    external_code: Mapped[str | None] = mapped_column(String(16), unique=True, index=True)  # "SN_0001"
    guide_npz_key: Mapped[str | None] = mapped_column(String(255))   # S3 key 또는 local path
    title: Mapped[str] = ...
    artist: Mapped[str] = ...
    # ...
```

- 장점: 기존 테이블 구조 보존, FK 영향 없음
- 단점: alembic 마이그레이션 1개 + 기존 시드 데이터와 통합 필요

**옵션 B**: 별도 `song_guides` 1:1 테이블

- 장점: songs 테이블 깨끗하게 유지
- 단점: JOIN 1번 추가, 테이블 수 증가

권장: **옵션 A**. 가이드 npz 는 Song 의 고유 속성이고 별도 테이블 빼낼 만한 필드 수 (1~2개) 가 아니다.

**시드 전략**: `scripts/seed_songs_from_mapping.py` 작성. song_mapping.json 을 읽어 mojibake 정상화한 뒤 `Song` 레코드 upsert. 기존 dummy 곡 (현재 seed) 은 제거 또는 SN_xxxx 매핑된 것만 유지.

---

## 4. 추가로 필요한 자산 (연제환님께 요청)

본 PR 범위 밖이지만 다음 PR (실제 통합) 진입 전 수령 필요.

| # | 자산 | 상태 | 비고 |
|---|---|---|---|
| 1 | `test_match_v27_server_json.py` 또는 동등 server-friendly 버전 | **✓ 수령** | `/Users/hi_flora/voicerecom-backend/app/analysis/vendor/test_match_v27_server_json.py` (115,318 B). matplotlib 제거, final_match_engine dict 반환. logging.FileHandler 는 미해결이지만 어댑터 monkey-patch 로 대응. |
| 2 | 실제 가이드 `.npz` 파일 1개 이상 | **✗ 미수령** | 사용자 통지: "npz 파일은 업로드가 안 돼". 통합 회귀 테스트를 위해 별도 채널 (S3 presigned URL / 외부 전송) 로 받아야 함. 잠정 우회: 어댑터 단위 테스트는 `_load_ref_features` 모킹 + extract_vocal_features 모킹으로 진행. |
| 3 | 테스트용 사용자 음성 샘플 | **✗ 미수령** | 가이드 npz 와 짝이 되는 짧은 보컬 녹음 1개. 마찬가지로 통합 회귀 테스트용. |
| 4 | 실행 결과 예시 (JSON 또는 CSV) | **△ 부분 수령** | `/Users/hi_flora/voicerecom-backend/docs/samples/match_karaoke_v25.csv` (60,109 B, 244 rows × 57 cols, `mode=karaoke` 출력). JSON dict 페이로드 (`_build_server_payload` 결과) 는 아직 미수령. |
| 5 | 정확한 패키지 버전 (`pip freeze`) | **✗ 미수령** | 특히 pesto-pitch / torch / librosa 의 정확한 pin. requirements-analysis.txt 은 잠정값이며 실제 통합 PR 에서 받은 freeze 와 교차검증 필요. |

추가 확인 사항:
- `song_mapping.json` 의 원본 인코딩 (cp949 / UTF-8 → latin-1 → UTF-8 더블 인코딩 어느 쪽인지) — mojibake 정상화 스크립트 작성 전 확인.
- 실제 `.npz` 파일들의 파일명이 mojibake 인지 정상 UTF-8 한글인지 — 한 곡 ls 결과만 보내달라 요청.

---

## 5. 본 PR 의 제약 (사용자 지시 준수)

- vendor 디렉토리에 파일 보관 **만** 수행. 원본 로직 무수정 (server_json 변종도 그대로 보관).
- 추가 자산 (server_json, sample CSV) 도 동일 원칙으로 무수정 보관.
- `challenge_service.py` 를 건드리지 않음. FastAPI 동작은 기존 stub 그대로.
- `ANALYSIS_ENGINE_MODE=local` 미구현.
- `Dockerfile` / `requirements.txt` 무수정. `requirements-analysis.txt` 는 초안 파일만 갱신 (실제 설치 안 함).
- 기존 105 테스트가 그대로 통과해야 함 (vendor import 가 안 일어나므로 통과 기대).

---

## 6. 후속 PR 계획 (참고용)

| PR | 범위 | 예상 영향 |
|----|------|---------|
| 7-2a (본 PR) | vendor 보관 + 분석 + 문서화 | 기존 테스트 영향 X |
| 7-2f (본 PR 보강) | server_json 변종 + 실행 결과 CSV 수령 + 문서 갱신 | 기존 테스트 영향 X, vendor 본문 패치 PR (구 7-2b) **삭제** |
| 7-2c | `acoustic_service.py` + `AnalysisResult` + `engine.py` 모드 분기 (server_json `final_match_engine` 한 줄 호출 + sys.path 주입 + FileHandler monkey-patch) | challenge_service 1줄 변경, 신규 테스트 5~8개. vendor 본문 무수정. |
| 7-2d | `requirements-analysis.txt` → Dockerfile multi-stage 통합 (analysis stage 별도, matplotlib 제외) | Docker 이미지 사이즈 약 1~1.5GB 증가 (torch + librosa, matplotlib 60MB 절감). |
| 7-2e | song_mapping.json 정상화 스크립트 + Song.external_code/guide_npz_key 컬럼 + alembic 마이그레이션 + seed | DB 스키마 변경 (2개 컬럼 추가). |
| 7-2g | 실제 .npz / 사용자 음성 수령 후 통합 회귀 테스트 작성 (점수 baseline 고정) | tests 수 +5. **자산 수령 차단으로 보류**. |

총 예상 추가 작업: **2~3일** (vendor 본문 패치 PR 제거 + matplotlib 제외로 단축).

---

## 7. singrow-backend (downstream fork) 와의 관계

연제환님이 별도로 `INHA-Singrow/singrow-backend` (GitHub) 에 acoustic 코드 + 자산 묶음을
push. 본 레포와 머지 전 사전 분석 결과를 정리한다.

### 7.1 동일성 매트릭스 (MD5 기준, 2026-05-20 시점)

| 파일 | singrow | voicerecom vendor | 비고 |
|------|---------|--------------------|------|
| `test_match_v27_range_segments.py` | ✓ (109 KB / 2514 lines) | ✓ 동일 (MD5: `e0978c03…`) | 가져올 필요 없음 |
| `process_vocal_masked_v5.py` | ✓ (13 KB / 397 lines) | ✓ 동일 (MD5: `b31a624f…`) | 가져올 필요 없음 |
| `gemini_feedback_lite.py` | ✓ (14 KB) | ✓ 시그니처 일치 | 가져올 필요 없음 |
| `test_match_v27_server_json.py` | ✗ 없음 | ✓ 있음 (우리만 보유) | singrow 의 downstream miss |
| `match_karaoke_v25.csv` | ✓ (60 KB / 245 rows) | ✓ singrow 신버전으로 교체 (MD5 `54a18329…`) | docs/samples 갱신 완료 |

→ **singrow 의 acoustic 코어는 본 레포 vendor 와 사실상 같다**. 가져올 코드 가치는
거의 없고, **새로운 자산은 `song_mapping.json` (301 곡 카탈로그)** 한 가지에 한정된다.

### 7.2 REST 레이어 비교

`singrow_analysis_api.py` 의 `POST /analysis` (multipart `songId/mode/audio` →
`final_match_engine(audio_path, ref_path, mode)` → dict) 는 본 레포의
`challenge_service.run_analysis_pipeline` + `analysis_engine.run(mode="local")` 와
**기능 동치**다. 따라서 `singrow_analysis_api.py` 는 vendor 로 복사하지 **않는다**.

### 7.3 자산 / 의존성 정책

다음 자산·파일은 본 레포에 **절대 가져오지 않는다** (.gitignore §"음원 / 저작권 자산"
및 §"분석 캐시" 로 차단됨):

- 저작권 의심 가요 음원 (`양화대교.m4a`, `그내박*.m4a` 등)
- 대용량 zip (`test_set.zip` 56 MB, `VoiceRecom.zip` 310 KB)
- 프로토타입 잡파일 (`test*.py`, `tmp.py`, `compare.py`, `scale_test.py`, `check.py`, `process.py`)
- `requirements.txt` 전체 (163 패키지, torch + tensorflow 동시 + matplotlib/tensorboard) — 본 레포 `requirements-analysis.txt` 의 최소 셋 유지
- `Dockerfile` (python:3.10-slim) — 본 레포 3.12 유지

### 7.4 후속 작업 (Phase B/C)

- **7-2e (Phase B, 미진행):** `song_mapping.json` 의 301곡을 `Song` ORM 으로 시드.
  `Song.external_code` (예: `SN_0001`) + `Song.guide_npz_key` 컬럼 추가 + Alembic
  마이그레이션 + `_resolve_guide_npz_path` 교체.
- **7-2g (Phase C, 보류):** 가이드 `.npz` 컬렉션 (301곡) 을 Drive 또는 S3 채널로
  수령한 시점에 실제 회귀 테스트 fixture 추가.

# VoiceRecom 백엔드 EC2 배포 문서

운영용 FastAPI 백엔드를 단일 EC2 인스턴스 위에서 Docker compose 로 띄우는 절차다.
Phase 1 기준이며 다음 전제를 따른다.

- DB: SQLite 단일 파일 (`./data/voicerecom.db`), 호스트 bind mount
- Storage: 로컬 디스크 (`./storage/local`) — S3 이관은 Phase 2
- 분석 엔진: `ANALYSIS_ENGINE_MODE=stub` (acoustic 코드 미수령)
- Gemini 피드백: `FEEDBACK_ENGINE_MODE=stub` 기본, 키 있으면 `gemini` 전환 가능
- 자격증명: AWS access key 사용 금지. Instance Profile 로만 부여한다.

---

## 0. 전제 조건

다음이 모두 끝났다고 가정한다.

- EC2 인스턴스 생성 완료 (Amazon Linux 2023 / Ubuntu 22.04 권장, t3.medium 이상)
- 보안그룹은 [`deploy/aws/README.md`](deploy/aws/README.md) 의 규칙대로 직접 설정
- Instance Profile `SafeInstanceProfile-inha-capstone-08` 부착
- Google OAuth 콘솔에서 redirect URI 등록 (배포 도메인 또는 EC2 Public DNS)
- 도메인이 있으면 A 레코드 연결, 없으면 EC2 Public DNS 로 시작

---

## 1. EC2 접속

SSH 키 분실 위험을 피하기 위해 **SSM Session Manager** 를 우선 사용한다.

```bash
# 로컬에서 (AWS CLI + Session Manager plugin 설치 후)
aws ssm start-session \
  --target i-XXXXXXXXXXXXXXXXX \
  --region ap-northeast-2
```

SSM 이 불가하면 SSH (보안그룹 22 포트, 내 IP 한정).

---

## 2. Docker 설치 확인

Amazon Linux 2023 기준:

```bash
# Docker
sudo dnf install -y docker
sudo systemctl enable --now docker
sudo usermod -aG docker $USER
# (재로그인 필요)

# docker compose v2 (Plugin 형태)
sudo dnf install -y docker-compose-plugin

# 확인
docker --version
docker compose version
```

Ubuntu 22.04 기준은 Docker 공식 apt repo 추가 후 동일 패키지 설치.

---

## 3. 코드 업로드

git 사용 가능 시:

```bash
sudo mkdir -p /opt/voicerecom && sudo chown $USER:$USER /opt/voicerecom
cd /opt/voicerecom
git clone <repo-url> backend
cd backend
```

git 불가 시 로컬에서 rsync:

```bash
# 로컬 머신에서
cd /Users/hi_flora/voicerecom-backend
rsync -avz \
  --exclude '.git' --exclude '.venv' --exclude 'data' \
  --exclude 'storage' --exclude '__pycache__' --exclude '.env' \
  ./ ec2-user@<EC2_PUBLIC_DNS>:/opt/voicerecom/backend/
```

---

## 4. `.env` 생성

`.env.example` 을 복사 후 운영 값으로 채운다. **실제 값은 어떤 곳에도 커밋하지 않는다.**

```bash
cd /opt/voicerecom/backend
cp .env.example .env
chmod 600 .env
nano .env   # 또는 vim
```

채워야 하는 키 (실제 값은 SSM Parameter Store 또는 안전한 비밀 저장소에서 가져와 입력):

| 키 | 운영 값 가이드 |
|---|---|
| `APP_ENV` | `production` |
| `APP_PORT` | `8000` |
| `DATABASE_URL` | `sqlite:////app/data/voicerecom.db` (compose 가 동일하게 override 하므로 그대로 둬도 됨) |
| `JWT_SECRET_KEY` | `openssl rand -hex 32` 로 생성한 신규 값 |
| `JWT_ALGORITHM` | `HS256` |
| `JWT_EXPIRE_MINUTES` | `10080` |
| `GOOGLE_CLIENT_ID` | Google Cloud Console 의 client ID |
| `GOOGLE_CLIENT_SECRET` | 같은 client 의 secret |
| `GOOGLE_REDIRECT_URI` | `https://<운영도메인>/api/v1/oauth2/callback/google` |
| `FRONTEND_REDIRECT_URL` | 손하은님 프론트 도메인 + `/auth/callback` |
| `AWS_REGION` | `ap-northeast-2` |
| `S3_UPLOAD_BUCKET` | Phase 2 사용. Phase 1 은 비워둬도 됨 |
| `S3_GUIDES_BUCKET` | 동일 |
| `CORS_ORIGINS` | 프론트 운영 도메인 1개 이상, 콤마 구분 |
| `ANALYSIS_ENGINE_MODE` | `stub` |
| `FEEDBACK_ENGINE_MODE` | `stub` (Gemini 사용 시 `gemini`) |
| `GEMINI_API_KEY` | `FEEDBACK_ENGINE_MODE=gemini` 일 때만 값 입력 |
| `GEMINI_MODEL` | 비워두면 vendor 기본값 (`gemini-2.5-flash-lite`) |
| `STORAGE_MODE` | `local` |
| `LOCAL_STORAGE_DIR` | `./storage/local` |

`.env` 는 `.gitignore` / `.dockerignore` 양쪽에 등록되어 있어 이미지/리포에 포함되지 않는다.

---

## 5. 컨테이너 기동

```bash
cd /opt/voicerecom/backend

# 빌드 + 백그라운드 기동
docker compose -f docker-compose.prod.yml up -d --build

# 컨테이너 상태
docker compose -f docker-compose.prod.yml ps
```

호스트 디렉토리 `data/` 와 `storage/` 가 자동 생성되며 SQLite 파일과 업로드 파일이 그 안에 위치한다 (재기동/재배포 후에도 보존).

---

## 6. 헬스체크

컨테이너 안 헬스체크는 30s 간격으로 자동 실행되지만, 배포 직후 수동으로 확인한다.

```bash
# 내부 헬스 (EC2 안에서)
curl -fsS http://localhost:8000/api/v1/health
# 기대 응답: {"status":"ok","app":"VoiceRecom"}

# OpenAPI 라우트 노출 수 (14개 이상 기대)
curl -s http://localhost:8000/openapi.json \
  | python3 -c "import sys,json;d=json.load(sys.stdin);print(len(d['paths']))"

# Swagger UI 접근
# 브라우저: http://<EC2_PUBLIC_DNS>:8000/api/v1/docs
# (보안그룹에서 8000 포트가 내 IP 한정으로 열려있어야 함)
```

운영에서 reverse proxy (nginx) 를 앞에 두면 8000 포트는 외부에 직접 노출하지 않고
`docker-compose.prod.yml` 의 `ports: "127.0.0.1:8000:8000"` 으로 바꾼다.

---

## 7. 로그 확인

```bash
# 실시간 stream
docker compose -f docker-compose.prod.yml logs -f api

# 최근 200줄
docker compose -f docker-compose.prod.yml logs --tail=200 api

# 컨테이너에 직접 들어가기
docker compose -f docker-compose.prod.yml exec api sh
```

CloudWatch Logs 연동은 Phase 2 에서 awslogs 드라이버 또는 CW agent 로 추가 예정.

---

## 8. 재시작 / 업데이트

코드만 갱신 후 재기동:

```bash
cd /opt/voicerecom/backend
git pull   # 또는 rsync 재실행

docker compose -f docker-compose.prod.yml up -d --build
docker image prune -f
```

설정만 변경 (`.env` 수정) 후 재기동:

```bash
docker compose -f docker-compose.prod.yml up -d --force-recreate api
```

문제 발생 시 중지:

```bash
docker compose -f docker-compose.prod.yml down
```

DB 파일은 `./data/voicerecom.db` 에 그대로 남는다.

---

## 9. 트러블슈팅

| 증상 | 점검 |
|---|---|
| `curl /api/v1/health` 가 401/403 | nginx 또는 ALB 가 인증을 가로채는지 확인. 헬스 엔드포인트는 인증 없음이 기본 |
| `OperationalError: unable to open database file` | `./data/` 디렉토리 권한 확인 (`appuser` uid 1000 이 쓰기 가능해야 함) |
| `FEEDBACK_ENGINE_MODE=gemini` 인데 stub 텍스트만 나옴 | `docker compose logs api` 에서 `Gemini feedback failed` 경고 확인. `GEMINI_API_KEY` 유효성, 네트워크 egress 점검 |
| Swagger 가 안 열림 | 보안그룹 8000 포트, 내 IP 매칭 여부 확인 |
| 컨테이너가 `unhealthy` 표시 | `docker inspect voicerecom-api --format '{{json .State.Health}}'` 으로 마지막 5회 헬스체크 로그 확인 |

---

## 10. Phase 2 전환 시 변경 포인트

지금 stub 으로 잡혀 있는 부분이 차후 변경된다.

- `ANALYSIS_ENGINE_MODE`: `stub` → `local` 또는 `celery`
- `STORAGE_MODE`: `local` → `s3` (Instance Profile 권한으로 S3 접근)
- `DATABASE_URL`: SQLite → `postgresql+psycopg://...` (RDS)
- 리버스 프록시 + HTTPS (Let's Encrypt) 도입

각 항목은 별도 PR / 별도 마일스톤으로 진행한다.

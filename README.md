# VoiceRecom Backend

VoiceRecom 한 곡 완창 챌린지 서비스의 FastAPI 백엔드.

## 빠른 시작

### 사전 준비
- Python 3.12+
- Docker / Docker Compose
- (선택) `aws configure --profile voicerecom-dev` 로 로컬 AWS 자격증명

### 환경변수
```bash
cp .env.example .env
# JWT_SECRET_KEY 생성
openssl rand -hex 32
# 위 결과를 .env 의 JWT_SECRET_KEY 에 입력
```

### 로컬 실행 (Docker)
```bash
docker compose up --build
curl http://localhost:8000/api/v1/health
```

### 로컬 실행 (venv)
```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload --port 8000
```

### Swagger
http://localhost:8000/docs

### 테스트 실행 (Docker)

```bash
# 권장: test 프로필로 일회성 실행 (격리된 컨테이너에서 pytest)
docker compose --profile test run --rm test

# 또는 dev 이미지의 api 서비스에 pytest가 포함돼있으므로 직접 호출
docker compose run --rm api pytest tests/ -v

# 특정 파일/테스트만
docker compose --profile test run --rm test pytest tests/test_auth.py -v
docker compose --profile test run --rm test pytest tests/test_auth.py::test_logout_with_valid_token -v
```

이미지는 multi-stage `Dockerfile` 의 `dev` 타깃을 사용. 운영 배포 시에는 `docker build --target prod .` 로 dev 의존성(pytest 등)이 빠진 슬림 이미지 생성.

### DB 마이그레이션

```bash
docker compose run --rm api alembic upgrade head
docker compose run --rm api alembic downgrade -1
docker compose run --rm api alembic revision --autogenerate -m "메시지"
```

## 디렉토리
```
app/        FastAPI 애플리케이션 코드
alembic/    DB 마이그레이션
deploy/     배포 자산 (Docker, AWS)
scripts/    시드/유틸 스크립트
tests/      pytest 테스트
```

## 보안

- AWS 자격증명은 코드/문서/`.env` 어디에도 커밋하지 않는다.
- EC2 배포는 Instance Profile (`SafeInstanceProfile-inha-capstone-08`) / IAM Role (`SafeRole-inha-capstone-08`) 으로 자격증명 받는다.
- `.env`, `*.db` 는 `.gitignore` 에 포함됨.
- 음성 파일은 분석 후 즉시 파기 (요구사항).

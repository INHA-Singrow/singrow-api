# VoiceRecom AWS 인프라 가이드

EC2 단일 인스턴스 위에서 docker compose 로 백엔드를 운영하기 위한 AWS 측 설정.
실제 자격증명, 비밀번호, key/secret 은 이 문서나 코드 어디에도 기록하지 않는다.

연계 문서: [`../../deploy.md`](../../deploy.md) (애플리케이션 배포 절차)

---

## 1. 보안그룹 (Security Group)

### 1.1 생성 원칙

- **EC2 인스턴스 생성 마법사에서 "새 보안그룹 생성" 옵션을 선택하지 않는다.**
  AWS 콘솔이 자동으로 SSH/HTTPS allow-all (`0.0.0.0/0`) 규칙을 끼워넣는 케이스가 있어,
  의도치 않은 노출이 발생할 수 있다.
- 새 보안그룹은 **EC2 콘솔에서 별도로 생성**, **Ingress / Egress 모두 빈 상태**로 만든 뒤
  필요한 규칙만 수동으로 추가한다.
- 생성된 보안그룹을 EC2 → "보안 그룹 변경" 으로 인스턴스에 부착한다.

### 1.2 운영 보안그룹 Ingress 규칙

| Type | Protocol | Port | Source | 용도 |
|------|----------|------|--------|------|
| SSH | TCP | 22 | `<내 공인 IP>/32` | 관리자 접속 (SSM 우선 사용, SSH 는 백업) |
| HTTP | TCP | 80 | `0.0.0.0/0` | Let's Encrypt 인증서 갱신 + HTTPS 리다이렉트 |
| HTTPS | TCP | 443 | `0.0.0.0/0` | 운영 트래픽 |
| Custom TCP | TCP | 8000 | `<내 공인 IP>/32` | **개발/디버그 한정**. nginx 도입 후 닫는다. |

### 1.3 Egress 규칙

기본값 (모든 outbound 허용) 유지. Gemini API / S3 / Google OAuth 외부 호출을 위해 필요.
타이트하게 제한하려면 443 (HTTPS) 만 허용해도 충분하다.

### 1.4 검증 명령

```bash
aws ec2 describe-security-groups \
  --group-ids sg-XXXXXXXXXXXXXXXXX \
  --query 'SecurityGroups[0].IpPermissions' \
  --region ap-northeast-2
```

`0.0.0.0/0` 가 SSH(22) 에 매핑되어 있으면 즉시 수정한다.

---

## 2. IAM Role / Instance Profile

### 2.1 사용할 리소스 (이미 발급된 것 가정)

- **Instance Profile**: `SafeInstanceProfile-inha-capstone-08`
- **IAM Role**: `SafeRole-inha-capstone-08`

이 두 리소스는 학과/연구실 차원에서 발급되어 있다.
**Claude / 백엔드 코드에서 직접 IAM 정책을 생성하거나 수정하지 않는다.**
권한 추가가 필요하면 발급 담당자에게 요청.

### 2.2 EC2 부착

EC2 콘솔에서:
1. 인스턴스 선택
2. Actions → Security → Modify IAM role
3. `SafeInstanceProfile-inha-capstone-08` 선택
4. 적용

부착 확인:

```bash
# EC2 안에서 실행 (인스턴스 메타데이터 v2 사용)
TOKEN=$(curl -s -X PUT \
  -H "X-aws-ec2-metadata-token-ttl-seconds: 60" \
  http://169.254.169.254/latest/api/token)
curl -s -H "X-aws-ec2-metadata-token: $TOKEN" \
  http://169.254.169.254/latest/meta-data/iam/security-credentials/
# → SafeRole-inha-capstone-08 출력 기대
```

### 2.3 정책 범위 (현재 / 향후 필요)

Phase 1 (현재):
- S3 접근 미사용 (storage_mode=local)
- CloudWatch Logs 미사용
- 따라서 Instance Profile 부착만으로 충분, 추가 정책 불필요

Phase 2 (이관 시):
- `s3:PutObject` / `s3:GetObject` / `s3:DeleteObject` on `arn:aws:s3:::voicerecom-uploads-*/temp/*`
- `s3:GetObject` on `arn:aws:s3:::voicerecom-guides/*`
- `logs:CreateLogStream` / `logs:PutLogEvents` on `/voicerecom/*`

필요 시점에 학과 관리자에게 정책 추가 요청.

---

## 3. AWS 자격증명 정책

### 3.1 금지 사항

- **EC2 안 `.env` 또는 코드에 `AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY` 작성 금지.**
- 콘솔 로그인 user/password 를 어떤 파일에도 기록 금지.
- IAM access key 발급은 로컬 개발자 환경 한정. 발급한 키는 `~/.aws/credentials` 의 별도 프로파일로만 보관.

### 3.2 자격증명 소스 우선순위

EC2 위에서 `boto3` 가 자격증명을 찾는 순서:
1. 환경변수 (`AWS_ACCESS_KEY_ID` 등) — **사용하지 않음**
2. `~/.aws/credentials` — **사용하지 않음**
3. **Instance Profile (IMDS v2)** — 운영에서 이 경로로만 자격증명 획득

로컬 개발에서는 `AWS_PROFILE=voicerecom-dev` 환경변수로 별도 프로파일 지정.
이 프로파일의 access key 는 `.env` 가 아닌 OS 키체인 또는 `~/.aws/credentials` 에만 저장.

---

## 4. S3 버킷 (Phase 2 구조 참고)

Phase 1 에서는 사용하지 않으나, 향후 이관 시 사용할 구조를 미리 기록.

| 버킷 | 용도 | 정책 요지 |
|---|---|---|
| `voicerecom-uploads-{stage}` | 사용자 업로드 음성 임시 보관 | Public Access Block, SSE-S3, Lifecycle prefix `temp/` → 1시간 후 만료, EC2 IAM Role 만 RW |
| `voicerecom-guides` | 가이드 음원 `.npz` | Public Access Block, EC2 IAM Role 만 GetObject |

음성 업로드 흐름 (Phase 2 이관 후):
1. 클라이언트 → FastAPI 멀티파트 전송
2. FastAPI → S3 `PutObject` (Instance Profile 자격증명)
3. 분석 호출
4. 완료 후 `DeleteObject` (분석 결과 저장 직후 즉시 파기)
5. Lifecycle rule 이 1시간 후 미삭제 객체 강제 만료 (안전망)

---

## 5. 도메인 / HTTPS (선택)

도메인 보유 시:
1. Route 53 또는 외부 DNS 에서 A 레코드 → EC2 EIP
2. EC2 안에서 nginx + certbot 설치
3. `certbot --nginx -d <domain>` 으로 Let's Encrypt 발급
4. 자동 갱신 (`systemctl enable certbot.timer`)
5. nginx 가 8000 으로 프록시, `docker-compose.prod.yml` 의 ports 를 `127.0.0.1:8000:8000` 으로 좁힘

도메인 미보유 시:
- EC2 Public DNS + 8000 포트로 임시 운영 (내 IP 한정 보안그룹)
- 프론트 통합 단계에서 도메인 확보 후 HTTPS 도입

---

## 6. 배포 전 체크리스트

- [ ] EC2 인스턴스 생성 (Instance Profile 부착)
- [ ] 보안그룹 별도 생성, Ingress 4규칙만 직접 추가
- [ ] SSM Session Manager 접속 가능
- [ ] Docker / docker compose plugin 설치
- [ ] `.env` 작성, 권한 600
- [ ] `docker compose -f docker-compose.prod.yml up -d --build` 성공
- [ ] `curl /api/v1/health` 200
- [ ] OpenAPI 라우트 14개 이상 노출
- [ ] (도메인 보유 시) HTTPS 발급, nginx 리버스 프록시 적용
- [ ] (도메인 보유 시) 8000 포트를 `127.0.0.1` 바인딩으로 좁히고 보안그룹 8000 규칙 삭제

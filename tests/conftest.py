from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.config import get_settings
from app.core.security import create_access_token
from app.db.base import Base
from app.db import models  # noqa: F401  (models metadata 등록)
from app.db.models.song import Song, SongSection
from app.db.models.user import User
from app.deps import get_db
from app.main import app
from app.schemas.auth import GoogleUserInfo
from app.services.auth_service import upsert_google_user


@pytest.fixture
def engine():
    """테스트 격리용 in-memory SQLite. 매 테스트 호출마다 새 엔진."""
    eng = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(eng)
    yield eng
    eng.dispose()


@pytest.fixture
def db_session(engine) -> Generator[Session, None, None]:
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def client(engine, monkeypatch) -> Generator[TestClient, None, None]:
    """get_db를 in-memory DB로 오버라이드한 TestClient.

    BackgroundTasks가 자체적으로 여는 세션(`app.db.session.SessionLocal()`)도
    동일한 in-memory 엔진을 쓰도록 monkeypatch.
    """
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    monkeypatch.setattr("app.db.session.SessionLocal", TestingSessionLocal)
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture(autouse=True)
def _isolated_storage(monkeypatch, tmp_path):
    """음원 파일은 테스트별 tmp_path에 격리 저장. 호스트 ./storage 오염 방지."""
    settings = get_settings()
    monkeypatch.setattr(settings, "storage_mode", "local")
    monkeypatch.setattr(settings, "local_storage_dir", str(tmp_path))
    monkeypatch.setattr(settings, "s3_upload_bucket", "")


@pytest.fixture
def settings():
    get_settings.cache_clear()
    return get_settings()


# ----- auth fixtures (Step 4+에서 인증이 필요한 라우트 테스트용) -----


@pytest.fixture
def auth_user(db_session) -> User:
    return upsert_google_user(
        db_session,
        GoogleUserInfo(sub="test|user-1", email="tester@example.com", name="Tester"),
    )


@pytest.fixture
def auth_token(auth_user) -> str:
    return create_access_token(subject=auth_user.id, extra_claims={"email": auth_user.email})


@pytest.fixture
def auth_headers(auth_token) -> dict[str, str]:
    return {"Authorization": f"Bearer {auth_token}"}


# ----- song fixtures -----


SEED_SONGS = [
    {
        "title": "Dynamite",
        "artist": "BTS",
        "youtube_url": "https://yt/dynamite",
        "duration_sec": 199,
        "guide_npz_path": "guides/dynamite.npz",
        "genre": "Pop",
        "sections": [(0.0, 18.0, "Intro"), (18.0, 60.0, "Verse 1")],
    },
    {
        "title": "Spring Day",
        "artist": "BTS",
        "youtube_url": "https://yt/spring-day",
        "duration_sec": 275,
        "guide_npz_path": "guides/spring_day.npz",
        "genre": "Ballad",
        "sections": [(0.0, 30.0, "Intro")],
    },
    {
        "title": "LILAC",
        "artist": "IU",
        "youtube_url": "https://yt/lilac",
        "duration_sec": 215,
        "guide_npz_path": "guides/lilac.npz",
        "genre": "Pop",
        "sections": [],
    },
    {
        "title": "Through the Night",
        "artist": "IU",
        "youtube_url": "https://yt/through-the-night",
        "duration_sec": 255,
        "guide_npz_path": "guides/through_the_night.npz",
        "genre": "Ballad",
        "sections": [],
    },
    {
        "title": "HYPE BOY",
        "artist": "NewJeans",
        "youtube_url": "https://yt/hype-boy",
        "duration_sec": 180,
        "guide_npz_path": "guides/hype_boy.npz",
        "genre": "Pop",
        "sections": [],
    },
]


@pytest.fixture
def seeded_songs(db_session) -> list[Song]:
    songs: list[Song] = []
    for row in SEED_SONGS:
        song = Song(
            title=row["title"],
            artist=row["artist"],
            youtube_url=row["youtube_url"],
            duration_sec=row["duration_sec"],
            guide_npz_path=row["guide_npz_path"],
            genre=row["genre"],
        )
        db_session.add(song)
        db_session.flush()
        for s, e, label in row["sections"]:
            db_session.add(
                SongSection(song_id=song.id, start_time_sec=s, end_time_sec=e, label=label)
            )
        songs.append(song)
    db_session.commit()
    for s in songs:
        db_session.refresh(s)
    return songs

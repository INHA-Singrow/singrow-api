"""샘플 곡 시드 스크립트.

사용:
  docker compose run --rm api python -m scripts.seed_songs

특징:
- youtube_url 기준 upsert. 중복 실행해도 곡이 중복 삽입되지 않음.
- 곡 신규 삽입 시 sections 함께 생성. 이미 존재하는 곡의 sections 는 손대지 않음.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from sqlalchemy import select

from app.db.models.song import Song, SongSection
from app.db.session import SessionLocal


@dataclass
class SectionSeed:
    start_time_sec: float
    end_time_sec: float
    label: str


@dataclass
class SongSeed:
    title: str
    artist: str
    youtube_url: str
    duration_sec: int
    guide_npz_path: str
    genre: str | None = None
    sections: list[SectionSeed] = field(default_factory=list)


SAMPLE_SONGS: list[SongSeed] = [
    SongSeed(
        title="Dynamite",
        artist="BTS",
        youtube_url="https://www.youtube.com/watch?v=gdZLi9oWNZg",
        duration_sec=199,
        guide_npz_path="guides/bts_dynamite.npz",
        genre="Pop",
        sections=[
            SectionSeed(0.0, 18.0, "Intro"),
            SectionSeed(18.0, 60.0, "Verse 1"),
            SectionSeed(60.0, 90.0, "Chorus"),
        ],
    ),
    SongSeed(
        title="Spring Day",
        artist="BTS",
        youtube_url="https://www.youtube.com/watch?v=xEeFrLSkMm8",
        duration_sec=275,
        guide_npz_path="guides/bts_spring_day.npz",
        genre="Ballad",
        sections=[
            SectionSeed(0.0, 30.0, "Intro"),
            SectionSeed(30.0, 90.0, "Verse 1"),
            SectionSeed(90.0, 130.0, "Chorus"),
        ],
    ),
    SongSeed(
        title="LILAC",
        artist="IU",
        youtube_url="https://www.youtube.com/watch?v=v7bnOxV4jAc",
        duration_sec=215,
        guide_npz_path="guides/iu_lilac.npz",
        genre="Pop",
        sections=[
            SectionSeed(0.0, 20.0, "Intro"),
            SectionSeed(20.0, 70.0, "Verse 1"),
            SectionSeed(70.0, 110.0, "Chorus"),
        ],
    ),
    SongSeed(
        title="Through the Night",
        artist="IU",
        youtube_url="https://www.youtube.com/watch?v=BzYnNdJhZQw",
        duration_sec=255,
        guide_npz_path="guides/iu_through_the_night.npz",
        genre="Ballad",
        sections=[
            SectionSeed(0.0, 25.0, "Intro"),
            SectionSeed(25.0, 85.0, "Verse 1"),
            SectionSeed(85.0, 130.0, "Chorus"),
        ],
    ),
    SongSeed(
        title="HYPE BOY",
        artist="NewJeans",
        youtube_url="https://www.youtube.com/watch?v=Hu4Yvq-g7_Y",
        duration_sec=180,
        guide_npz_path="guides/newjeans_hype_boy.npz",
        genre="Pop",
        sections=[
            SectionSeed(0.0, 15.0, "Intro"),
            SectionSeed(15.0, 55.0, "Verse 1"),
            SectionSeed(55.0, 90.0, "Chorus"),
        ],
    ),
]


def seed() -> tuple[int, int]:
    """returns (inserted, skipped)."""
    inserted = 0
    skipped = 0
    with SessionLocal() as db:
        for seed_row in SAMPLE_SONGS:
            existing = db.scalar(
                select(Song).where(Song.youtube_url == seed_row.youtube_url)
            )
            if existing is not None:
                skipped += 1
                continue

            song = Song(
                title=seed_row.title,
                artist=seed_row.artist,
                youtube_url=seed_row.youtube_url,
                duration_sec=seed_row.duration_sec,
                guide_npz_path=seed_row.guide_npz_path,
                genre=seed_row.genre,
            )
            db.add(song)
            db.flush()  # song.id 확보

            for sec in seed_row.sections:
                db.add(
                    SongSection(
                        song_id=song.id,
                        start_time_sec=sec.start_time_sec,
                        end_time_sec=sec.end_time_sec,
                        label=sec.label,
                    )
                )
            inserted += 1

        db.commit()
    return inserted, skipped


if __name__ == "__main__":
    inserted, skipped = seed()
    print(f"seed_songs: inserted={inserted}, skipped={skipped} (total={inserted + skipped})")

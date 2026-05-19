from authlib.integrations.starlette_client import OAuth
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings, get_settings
from app.db.models.user import User
from app.schemas.auth import GoogleUserInfo


GOOGLE_OPENID_CONF = "https://accounts.google.com/.well-known/openid-configuration"


def build_oauth(settings: Settings | None = None) -> OAuth:
    settings = settings or get_settings()
    oauth = OAuth()
    oauth.register(
        name="google",
        client_id=settings.google_client_id,
        client_secret=settings.google_client_secret,
        server_metadata_url=GOOGLE_OPENID_CONF,
        client_kwargs={"scope": "openid email profile"},
    )
    return oauth


def upsert_google_user(db: Session, info: GoogleUserInfo) -> User:
    user = db.scalar(select(User).where(User.google_sub == info.sub))

    nickname = (info.name or info.email.split("@")[0])[:64]
    picture = info.picture

    if user is None:
        user = User(
            google_sub=info.sub,
            email=str(info.email),
            nickname=nickname,
            profile_image_url=picture,
        )
        db.add(user)
    else:
        if user.email != info.email:
            user.email = str(info.email)
        if not user.nickname:
            user.nickname = nickname
        if picture and user.profile_image_url != picture:
            user.profile_image_url = picture

    db.commit()
    db.refresh(user)
    return user

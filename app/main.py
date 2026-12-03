from __future__ import annotations
import base64, hashlib, hmac, os, secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional
import jwt
from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator
from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint, create_engine, func, or_, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, relationship, sessionmaker

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{(BASE_DIR.parent / 'board.db').as_posix()}")
JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "dev-only-change-this-secret-before-deploying-please")
JWT_ALGORITHM = "HS256"
ACCESS_TOKEN_MINUTES = int(os.getenv("ACCESS_TOKEN_MINUTES", "720"))

class Base(DeclarativeBase): pass

class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    display_name: Mapped[str] = mapped_column(String(80), nullable=False)
    role: Mapped[str] = mapped_column(String(20), default="user", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    ads: Mapped[list["Ad"]] = relationship(back_populates="owner", cascade="all, delete-orphan")
    favorites: Mapped[list["Favorite"]] = relationship(back_populates="user", cascade="all, delete-orphan")

class Category(Base):
    __tablename__ = "categories"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    slug: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(String(250), nullable=True)
    ads: Mapped[list["Ad"]] = relationship(back_populates="category")

class Ad(Base):
    __tablename__ = "ads"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    title: Mapped[str] = mapped_column(String(120), nullable=False, index=True)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    price: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    location: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    contact_phone: Mapped[str] = mapped_column(String(30), nullable=False)
    image_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    status: Mapped[str] = mapped_column(String(20), default="active", nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id", ondelete="RESTRICT"), nullable=False, index=True)
    owner: Mapped[User] = relationship(back_populates="ads")
    category: Mapped[Category] = relationship(back_populates="ads")
    favorites: Mapped[list["Favorite"]] = relationship(back_populates="ad", cascade="all, delete-orphan")

class Favorite(Base):
    __tablename__ = "favorites"
    __table_args__ = (UniqueConstraint("user_id", "ad_id", name="uq_user_ad_favorite"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    ad_id: Mapped[int] = mapped_column(ForeignKey("ads.id", ondelete="CASCADE"), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    user: Mapped[User] = relationship(back_populates="favorites")
    ad: Mapped[Ad] = relationship(back_populates="favorites")

# Pydantic API contracts
class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    display_name: str = Field(min_length=2, max_length=80)
    @field_validator("display_name")
    @classmethod
    def trim_name(cls, value: str) -> str:
        value = value.strip()
        if len(value) < 2: raise ValueError("Имя должно содержать не менее двух символов")
        return value
class LoginIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)
class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int; email: str; display_name: str; role: str; created_at: datetime
class AuthOut(BaseModel):
    access_token: str; token_type: str = "bearer"; user: UserOut
class CategoryIn(BaseModel):
    name: str = Field(min_length=2, max_length=80)
    slug: str = Field(min_length=2, max_length=80, pattern=r"^[a-z0-9-]+$")
    description: Optional[str] = Field(default=None, max_length=250)
class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int; name: str; slug: str; description: Optional[str]
class AdIn(BaseModel):
    title: str = Field(min_length=5, max_length=120)
    description: str = Field(min_length=20, max_length=5000)
    price: int = Field(ge=0, le=2_000_000_000)
    location: str = Field(min_length=2, max_length=100)
    contact_phone: str = Field(min_length=5, max_length=30)
    category_id: int = Field(gt=0)
    image_url: Optional[str] = Field(default=None, max_length=500)
    @field_validator("title", "description", "location", "contact_phone")
    @classmethod
    def strip_text(cls, value: str) -> str: return value.strip()
class AdStatusIn(BaseModel): status: str = Field(pattern=r"^(active|sold|archived|blocked)$")
class AdOut(BaseModel):
    id: int; title: str; description: str; price: int; location: str; contact_phone: str
    image_url: Optional[str]; status: str; created_at: datetime; updated_at: datetime
    category: CategoryOut; user: UserOut; is_favorite: bool = False
class PageOut(BaseModel): items: list[AdOut]; page: int; per_page: int; total: int; pages: int
class MessageOut(BaseModel): message: str
class StatsOut(BaseModel): users: int; ads: int; active_ads: int; sold_ads: int; categories: int
class UserAdminOut(BaseModel):
    id: int; email: str; display_name: str; role: str; is_active: bool; created_at: datetime; ads_count: int

def hash_password(password: str) -> str:
    salt = secrets.token_bytes(16); rounds = 310_000
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, rounds)
    return f"pbkdf2_sha256${rounds}${base64.urlsafe_b64encode(salt).decode()}${base64.urlsafe_b64encode(digest).decode()}"
def verify_password(password: str, encoded: str) -> bool:
    try:
        scheme, rounds, salt, expected = encoded.split("$", 3)
        if scheme != "pbkdf2_sha256": return False
        digest = hashlib.pbkdf2_hmac("sha256", password.encode(), base64.urlsafe_b64decode(salt), int(rounds))
        return hmac.compare_digest(digest, base64.urlsafe_b64decode(expected))
    except (ValueError, TypeError): return False
def make_token(user: User) -> str:
    now = datetime.now(timezone.utc)
    return jwt.encode({"sub": str(user.id), "role": user.role, "iat": now, "exp": now + timedelta(minutes=ACCESS_TOKEN_MINUTES)}, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)
def ad_to_dict(ad: Ad, user: Optional[User] = None, is_favorite: bool = False) -> dict:
    return {"id": ad.id, "title": ad.title, "description": ad.description, "price": ad.price,
        "location": ad.location, "contact_phone": ad.contact_phone, "image_url": ad.image_url,
        "status": ad.status, "created_at": ad.created_at, "updated_at": ad.updated_at,
        "category": ad.category, "user": user or ad.owner, "is_favorite": is_favorite}

def _optional_user(credentials: Optional[HTTPAuthorizationCredentials], db: Session) -> Optional[User]:
    if not credentials: return None
    try:
        payload = jwt.decode(credentials.credentials, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
        user = db.get(User, int(payload.get("sub", "")))
        return user if user and user.is_active else None
    except (jwt.InvalidTokenError, ValueError, TypeError): return None

def seed_database(session_factory) -> None:
    with session_factory() as db:
        if db.scalar(select(func.count(Category.id))): return
        categories = [Category(name=n, slug=s, description=d) for n,s,d in [
            ("Электроника","electronics","Телефоны, компьютеры и техника"),("Дом и сад","home-garden","Мебель, интерьер и товары для дома"),
            ("Транспорт","transport","Автомобили, велосипеды и аксессуары"),("Одежда","clothing","Одежда, обувь и аксессуары"),
            ("Хобби и спорт","hobby-sport","Спортивный инвентарь и увлечения"),("Услуги","services","Частные услуги и помощь")]]
        db.add_all(categories); db.flush()
        admin=User(email="admin@obyavo.ru",password_hash=hash_password("Admin123!"),display_name="Администратор",role="admin")
        seller=User(email="user@obyavo.ru",password_hash=hash_password("User123!"),display_name="Алексей",role="user")
        seller2=User(email="maria@obyavo.ru",password_hash=hash_password("User123!"),display_name="Мария",role="user")
        db.add_all([admin,seller,seller2]); db.flush()
        sample=[
          ("iPhone 13, 128 ГБ","Смартфон в отличном состоянии, без сколов и царапин. Аккумулятор 88%. В комплекте кабель и коробка.",32900,"Москва","+7 900 111-22-33",1,seller),
          ("Рабочий ноутбук для учёбы","Лёгкий ноутбук для учёбы и работы. Быстрый SSD, 16 ГБ оперативной памяти. Проверка при встрече.",41500,"Санкт-Петербург","+7 900 222-33-44",1,seller2),
          ("Диван-кровать в хорошем состоянии","Удобный раскладной диван, механизм исправен. Самовывоз, помогу спустить до машины.",18500,"Казань","+7 900 333-44-55",2,seller),
          ("Городской велосипед","Надёжный городской велосипед, 7 скоростей. Недавно проведено обслуживание, готов к сезону.",12700,"Екатеринбург","+7 900 444-55-66",3,seller2),
          ("Куртка демисезонная","Практически новая куртка, размер M. Без дефектов, можно примерить при встрече.",3500,"Москва","+7 900 555-66-77",4,seller),
          ("Комплект гантелей 2 × 10 кг","Разборные гантели с металлическими дисками. Подойдут для домашних тренировок.",4200,"Новосибирск","+7 900 666-77-88",5,seller2),
          ("Настройка домашнего компьютера","Помогу собрать, настроить и ускорить домашний ПК. Установка системы и драйверов.",1500,"Москва","+7 900 777-88-99",6,seller),
          ("Монитор 27 дюймов IPS","Монитор с IPS-матрицей, разрешение 2560×1440. Битых пикселей нет, кабель питания в комплекте.",14900,"Самара","+7 900 888-99-00",1,seller2),
          ("Журнальный столик из дерева","Аккуратный столик из массива, ручная работа. Небольшие следы использования.",5900,"Пермь","+7 900 999-00-11",2,seller)]
        for title,desc,price,city,phone,cat,owner in sample:
            db.add(Ad(title=title,description=desc,price=price,location=city,contact_phone=phone,category_id=cat,user_id=owner.id,status="active"))
        db.commit()

def create_app(database_url: Optional[str] = None, create_tables: bool = True, seed: bool = True) -> FastAPI:
    url=database_url or DATABASE_URL
    engine=create_engine(url,connect_args={"check_same_thread":False} if url.startswith("sqlite") else {},future=True)
    SessionLocal=sessionmaker(bind=engine,autoflush=False,autocommit=False,expire_on_commit=False)
    app=FastAPI(title="Объяво — сервис частных объявлений",description="REST API для публикации, поиска и модерации частных объявлений.",version="1.0.0")
    app.state.engine=engine; app.state.session_local=SessionLocal
    app.add_middleware(CORSMiddleware,allow_origins=os.getenv("CORS_ORIGINS","http://localhost:8000,http://127.0.0.1:8000").split(","),allow_credentials=True,allow_methods=["GET","POST","PUT","PATCH","DELETE"],allow_headers=["Authorization","Content-Type"])
    if create_tables:
        Base.metadata.create_all(engine)
        if seed: seed_database(SessionLocal)
    def get_db():
        db=SessionLocal()
        try: yield db
        finally: db.close()
    bearer=HTTPBearer(auto_error=False)
    def current_user(credentials: Optional[HTTPAuthorizationCredentials]=Depends(bearer),db:Session=Depends(get_db)) -> User:
        if not credentials: raise HTTPException(401,"Требуется авторизация",headers={"WWW-Authenticate":"Bearer"})
        try:
            payload=jwt.decode(credentials.credentials,JWT_SECRET_KEY,algorithms=[JWT_ALGORITHM]); uid=int(payload.get("sub",""))
        except (jwt.InvalidTokenError,ValueError,TypeError): raise HTTPException(401,"Недействительный или просроченный токен")
        user=db.get(User,uid)
        if not user or not user.is_active: raise HTTPException(401,"Учетная запись недоступна")
        return user
    def admin_user(user:User=Depends(current_user)) -> User:
        if user.role!="admin": raise HTTPException(403,"Недостаточно прав")
        return user
    def optional_user(credentials: Optional[HTTPAuthorizationCredentials]=Depends(bearer),db:Session=Depends(get_db)):
        return _optional_user(credentials,db)
    def ad_or_404(db:Session,ad_id:int)->Ad:
        item=db.get(Ad,ad_id)
        if not item: raise HTTPException(404,"Объявление не найдено")
        return item

    @app.get("/api/health",tags=["Система"])
    def health(): return {"status":"ok","service":"obyavo-api","version":"1.0.0"}
    @app.post("/api/auth/register",response_model=AuthOut,status_code=201,tags=["Авторизация"])
    def register(data:RegisterIn,db:Session=Depends(get_db)):
        email=data.email.lower().strip()
        if db.scalar(select(User).where(User.email==email)): raise HTTPException(409,"Пользователь с таким email уже зарегистрирован")
        user=User(email=email,password_hash=hash_password(data.password),display_name=data.display_name,role="user")
        db.add(user); db.commit(); db.refresh(user)
        return {"access_token":make_token(user),"user":user}
    @app.post("/api/auth/login",response_model=AuthOut,tags=["Авторизация"])
    def login(data:LoginIn,db:Session=Depends(get_db)):
        user=db.scalar(select(User).where(User.email==data.email.lower().strip()))
        if not user or not verify_password(data.password,user.password_hash): raise HTTPException(401,"Неверный email или пароль")
        if not user.is_active: raise HTTPException(403,"Учетная запись заблокирована")
        return {"access_token":make_token(user),"user":user}
    @app.get("/api/auth/me",response_model=UserOut,tags=["Авторизация"])
    def me(user:User=Depends(current_user)): return user
    @app.get("/api/categories",response_model=list[CategoryOut],tags=["Категории"])
    def categories(db:Session=Depends(get_db)): return list(db.scalars(select(Category).order_by(Category.name)).all())
    @app.post("/api/admin/categories",response_model=CategoryOut,status_code=201,tags=["Администрирование"])
    def create_category(data:CategoryIn,db:Session=Depends(get_db),_:User=Depends(admin_user)):
        item=Category(name=data.name.strip(),slug=data.slug,description=data.description); db.add(item)
        try: db.commit(); db.refresh(item)
        except Exception: db.rollback(); raise HTTPException(409,"Название или slug категории уже используются")
        return item
    @app.delete("/api/admin/categories/{category_id}",status_code=204,tags=["Администрирование"])
    def delete_category(category_id:int,db:Session=Depends(get_db),_:User=Depends(admin_user)):
        item=db.get(Category,category_id)
        if not item: raise HTTPException(404,"Категория не найдена")
        if db.scalar(select(func.count(Ad.id)).where(Ad.category_id==category_id)): raise HTTPException(409,"Нельзя удалить категорию, в которой есть объявления")
        db.delete(item); db.commit()
    @app.get("/api/ads",response_model=PageOut,tags=["Объявления"])
    def list_ads(q:Optional[str]=Query(None,max_length=120),category_id:Optional[int]=Query(None,gt=0),location:Optional[str]=Query(None,max_length=100),min_price:Optional[int]=Query(None,ge=0),max_price:Optional[int]=Query(None,ge=0),sort:str=Query("newest",pattern="^(newest|price_asc|price_desc)$"),page:int=Query(1,ge=1),per_page:int=Query(9,ge=1,le=50),db:Session=Depends(get_db),user:Optional[User]=Depends(optional_user)):
        if min_price is not None and max_price is not None and min_price>max_price: raise HTTPException(422,"Минимальная цена не может быть больше максимальной")
        stmt=select(Ad).where(Ad.status=="active")
        if q and q.strip():
            needle=f"%{q.strip()}%"; stmt=stmt.where(or_(Ad.title.ilike(needle),Ad.description.ilike(needle)))
        if category_id: stmt=stmt.where(Ad.category_id==category_id)
        if location and location.strip(): stmt=stmt.where(Ad.location.ilike(f"%{location.strip()}%"))
        if min_price is not None: stmt=stmt.where(Ad.price>=min_price)
        if max_price is not None: stmt=stmt.where(Ad.price<=max_price)
        total=db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
        stmt=stmt.order_by(Ad.price.asc(),Ad.created_at.desc()) if sort=="price_asc" else stmt.order_by(Ad.price.desc(),Ad.created_at.desc()) if sort=="price_desc" else stmt.order_by(Ad.created_at.desc())
        ads=list(db.scalars(stmt.offset((page-1)*per_page).limit(per_page)).all())
        favs=set(db.scalars(select(Favorite.ad_id).where(Favorite.user_id==user.id,Favorite.ad_id.in_([a.id for a in ads]))).all()) if user and ads else set()
        return {"items":[ad_to_dict(a,is_favorite=a.id in favs) for a in ads],"page":page,"per_page":per_page,"total":total,"pages":(total+per_page-1)//per_page}
    @app.get("/api/ads/{ad_id}",response_model=AdOut,tags=["Объявления"])
    def get_ad(ad_id:int,db:Session=Depends(get_db),user:Optional[User]=Depends(optional_user)):
        ad=ad_or_404(db,ad_id)
        if ad.status!="active" and (not user or (user.id!=ad.user_id and user.role!="admin")): raise HTTPException(404,"Объявление не найдено")
        fav=bool(user and db.scalar(select(Favorite.id).where(Favorite.user_id==user.id,Favorite.ad_id==ad.id)))
        return ad_to_dict(ad,is_favorite=fav)
    @app.post("/api/ads",response_model=AdOut,status_code=201,tags=["Объявления"])
    def create_ad(data:AdIn,db:Session=Depends(get_db),user:User=Depends(current_user)):
        if not db.get(Category,data.category_id): raise HTTPException(422,"Указанная категория не существует")
        ad=Ad(**data.model_dump(),user_id=user.id,status="active"); db.add(ad); db.commit(); db.refresh(ad)
        return ad_to_dict(ad,user=user)
    @app.put("/api/ads/{ad_id}",response_model=AdOut,tags=["Объявления"])
    def update_ad(ad_id:int,data:AdIn,db:Session=Depends(get_db),user:User=Depends(current_user)):
        ad=ad_or_404(db,ad_id)
        if ad.user_id!=user.id and user.role!="admin": raise HTTPException(403,"Редактировать объявление может только автор или администратор")
        if not db.get(Category,data.category_id): raise HTTPException(422,"Указанная категория не существует")
        for key,value in data.model_dump().items(): setattr(ad,key,value)
        db.commit(); db.refresh(ad); return ad_to_dict(ad)
    @app.delete("/api/ads/{ad_id}",response_model=MessageOut,tags=["Объявления"])
    def delete_ad(ad_id:int,db:Session=Depends(get_db),user:User=Depends(current_user)):
        ad=ad_or_404(db,ad_id)
        if ad.user_id!=user.id and user.role!="admin": raise HTTPException(403,"Удалить объявление может только автор или администратор")
        db.delete(ad); db.commit(); return {"message":"Объявление удалено"}
    @app.get("/api/me/ads",response_model=list[AdOut],tags=["Личный кабинет"])
    def my_ads(db:Session=Depends(get_db),user:User=Depends(current_user)):
        return [ad_to_dict(a,user=user) for a in db.scalars(select(Ad).where(Ad.user_id==user.id).order_by(Ad.created_at.desc())).all()]
    @app.get("/api/me/favorites",response_model=list[AdOut],tags=["Личный кабинет"])
    def my_favorites(db:Session=Depends(get_db),user:User=Depends(current_user)):
        return [ad_to_dict(a,is_favorite=True) for a in db.scalars(select(Ad).join(Favorite).where(Favorite.user_id==user.id).order_by(Favorite.created_at.desc())).all()]
    @app.post("/api/ads/{ad_id}/favorite",response_model=MessageOut,tags=["Избранное"])
    def add_favorite(ad_id:int,db:Session=Depends(get_db),user:User=Depends(current_user)):
        ad=ad_or_404(db,ad_id)
        if ad.status!="active": raise HTTPException(409,"В избранное можно добавлять только активные объявления")
        if not db.scalar(select(Favorite.id).where(Favorite.user_id==user.id,Favorite.ad_id==ad_id)):
            db.add(Favorite(user_id=user.id,ad_id=ad_id)); db.commit()
        return {"message":"Добавлено в избранное"}
    @app.delete("/api/ads/{ad_id}/favorite",response_model=MessageOut,tags=["Избранное"])
    def remove_favorite(ad_id:int,db:Session=Depends(get_db),user:User=Depends(current_user)):
        fav=db.scalar(select(Favorite).where(Favorite.user_id==user.id,Favorite.ad_id==ad_id))
        if fav: db.delete(fav); db.commit()
        return {"message":"Удалено из избранного"}
    @app.get("/api/admin/stats",response_model=StatsOut,tags=["Администрирование"])
    def admin_stats(db:Session=Depends(get_db),_:User=Depends(admin_user)):
        return {"users":db.scalar(select(func.count(User.id))) or 0,"ads":db.scalar(select(func.count(Ad.id))) or 0,"active_ads":db.scalar(select(func.count(Ad.id)).where(Ad.status=="active")) or 0,"sold_ads":db.scalar(select(func.count(Ad.id)).where(Ad.status=="sold")) or 0,"categories":db.scalar(select(func.count(Category.id))) or 0}
    @app.get("/api/admin/ads",response_model=list[AdOut],tags=["Администрирование"])
    def admin_ads(db:Session=Depends(get_db),_:User=Depends(admin_user)):
        return [ad_to_dict(a) for a in db.scalars(select(Ad).order_by(Ad.created_at.desc())).all()]
    @app.patch("/api/admin/ads/{ad_id}/status",response_model=AdOut,tags=["Администрирование"])
    def admin_update_status(ad_id:int,data:AdStatusIn,db:Session=Depends(get_db),_:User=Depends(admin_user)):
        ad=ad_or_404(db,ad_id); ad.status=data.status; db.commit(); db.refresh(ad); return ad_to_dict(ad)
    @app.get("/api/admin/users",response_model=list[UserAdminOut],tags=["Администрирование"])
    def admin_users(db:Session=Depends(get_db),_:User=Depends(admin_user)):
        users=db.scalars(select(User).order_by(User.created_at.desc())).all()
        return [{"id":u.id,"email":u.email,"display_name":u.display_name,"role":u.role,"is_active":u.is_active,"created_at":u.created_at,"ads_count":len(u.ads)} for u in users]
    @app.patch("/api/admin/users/{user_id}/active",response_model=UserAdminOut,tags=["Администрирование"])
    def admin_toggle_user(user_id:int,active:bool=Query(...),db:Session=Depends(get_db),admin:User=Depends(admin_user)):
        target=db.get(User,user_id)
        if not target: raise HTTPException(404,"Пользователь не найден")
        if target.id==admin.id and not active: raise HTTPException(409,"Нельзя заблокировать собственную учетную запись")
        target.is_active=active; db.commit(); db.refresh(target)
        return {"id":target.id,"email":target.email,"display_name":target.display_name,"role":target.role,"is_active":target.is_active,"created_at":target.created_at,"ads_count":len(target.ads)}
    if STATIC_DIR.exists(): app.mount("/",StaticFiles(directory=STATIC_DIR,html=True),name="frontend")
    return app

app=create_app()

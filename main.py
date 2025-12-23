from fastapi import FastAPI, HTTPException, Depends, Query, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, validator
from typing import List, Optional
from sqlalchemy import create_engine, Column, Integer, String, Float, Boolean, ForeignKey, DateTime
from sqlalchemy.orm import sessionmaker, declarative_base, relationship, Session
from datetime import datetime
import httpx
from contextlib import asynccontextmanager

DATABASE_URL = "sqlite:///./spycat.db"
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield


app = FastAPI(
    title="SCA API",
    description="API for managing spy cat",
    lifespan=lifespan
)


class Cat(Base):
    __tablename__ = "cats"
    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, index=True, nullable=False)
    years_of_experience = Column(Integer, nullable=False)
    breed = Column(String, nullable=False)
    salary = Column(Float, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    missions = relationship("Mission", back_populates="cat")


class Mission(Base):
    __tablename__ = "missions"
    id = Column(Integer, primary_key=True, index=True)
    cat_id = Column(Integer, ForeignKey('cats.id'), nullable=True)
    completed = Column(Boolean, default=False, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    cat = relationship("Cat", back_populates="missions")
    targets = relationship("Target", cascade="all, delete-orphan", back_populates="mission")


class Target(Base):
    __tablename__ = "targets"
    id = Column(Integer, primary_key=True, index=True)
    mission_id = Column(Integer, ForeignKey('missions.id'), nullable=False)
    name = Column(String, nullable=False)
    country = Column(String, nullable=False)
    notes = Column(String, default="")
    complete = Column(Boolean, default=False, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    mission = relationship("Mission", back_populates="targets")


class SpyCatBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=100, description="Cat name")
    years_of_experience: int = Field(..., ge=0, description="Years of experience")
    breed: str = Field(..., min_length=1, description="Cat breed")
    salary: float = Field(..., gt=0, description="Salary")

    @validator("breed")
    def validate_breed(cls, v):
        try:
            url = "https://api.thecatapi.com/v1/breeds"
            response = httpx.get(url, timeout=5)
            if response.status_code != 200:
                raise ValueError("Failed to validate breed")
            breeds = [b['name'] for b in response.json()]
            if v not in breeds:
                raise ValueError(f"Breed '{v}' not found in breeds database")
            return v
        except httpx.RequestError:
            raise ValueError("Error validating breed")


class SpyCatCreate(SpyCatBase):
    pass


class SpyCatUpdate(BaseModel):
    salary: float = Field(..., gt=0, description="New salary")


class SpyCatResponse(SpyCatBase):
    id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class TargetBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    country: str = Field(..., min_length=2, max_length=100)
    notes: Optional[str] = Field(default="", max_length=500)


class TargetUpdate(BaseModel):
    notes: Optional[str] = Field(None, max_length=500)
    complete: Optional[bool] = None


class TargetResponse(TargetBase):
    id: int
    complete: bool
    mission_id: int
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class MissionBase(BaseModel):
    cat_id: Optional[int] = Field(None, description="Assigned cat ID")
    targets: List[TargetBase] = Field(..., min_items=1, max_items=3, description="1 to 3 targets")


class MissionUpdate(BaseModel):
    cat_id: Optional[int] = Field(None, description="Assign/reassign cat")


class MissionResponse(BaseModel):
    id: int
    cat_id: Optional[int]
    completed: bool
    created_at: datetime
    updated_at: datetime
    targets: List[TargetResponse]

    class Config:
        from_attributes = True


class MessageResponse(BaseModel):
    message: str


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@app.exception_handler(HTTPException)
async def http_exception_handler(request, exc):
    return JSONResponse(
        status_code=exc.status_code,
        content={"detail": exc.detail}
    )


@app.post(
    "/cats",
    response_model=SpyCatResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Spy Cats"],
)
def create_cat(cat: SpyCatCreate, db: Session = Depends(get_db)):
    db_cat = Cat(**cat.dict())
    db.add(db_cat)
    db.commit()
    db.refresh(db_cat)
    return db_cat


@app.get(
    "/cats",
    response_model=List[SpyCatBase],
    tags=["Spy Cats"],
)
def list_cats(db: Session = Depends(get_db)):
    return db.query(Cat).all()


@app.get(
    "/cats/{cat_id}",
    response_model=SpyCatResponse,
    tags=["Spy Cats"],
)
def get_cat(cat_id: int, db: Session = Depends(get_db)):
    cat = db.query(Cat).filter(Cat.id == cat_id).first()
    if not cat:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Cat with ID {cat_id} not found"
        )
    return cat


@app.patch(
    "/cats/{cat_id}",
    response_model=SpyCatResponse,
    tags=["Spy Cats"],
)
def update_cat(cat_id: int, update: SpyCatUpdate, db: Session = Depends(get_db)):
    cat = db.query(Cat).filter(Cat.id == cat_id).first()
    if not cat:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Cat with ID {cat_id} not found"
        )
    cat.salary = update.salary
    cat.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(cat)
    return cat


@app.delete(
    "/cats/{cat_id}",
    response_model=MessageResponse,
    tags=["Spy Cats"],
)
def delete_cat(cat_id: int, db: Session = Depends(get_db)):
    cat = db.query(Cat).filter(Cat.id == cat_id).first()
    if not cat:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Cat with ID {cat_id} not found"
        )
    active_mission = db.query(Mission).filter(
        Mission.cat_id == cat_id,
        Mission.completed == False
    ).first()
    if active_mission:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete cat with active mission"
        )
    db.delete(cat)
    db.commit()
    return {"message": f"Cat {cat.name} successfully deleted"}


@app.post(
    "/missions",
    response_model=MissionResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["Missions"],
)
def create_mission(mission: MissionBase, db: Session = Depends(get_db)):
    if mission.cat_id:
        cat = db.query(Cat).filter(Cat.id == mission.cat_id).first()
        if not cat:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Cat with ID {mission.cat_id} not found"
            )
        active = db.query(Mission).filter(
            Mission.cat_id == mission.cat_id,
            Mission.completed == False
        ).first()
        if active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cat already assigned to another active mission"
            )

    db_mission = Mission(cat_id=mission.cat_id)
    db.add(db_mission)
    db.commit()
    db.refresh(db_mission)

    for t in mission.targets:
        db_target = Target(mission_id=db_mission.id, **t.dict())
        db.add(db_target)
    db.commit()
    db.refresh(db_mission)
    return db_mission


@app.get(
    "/missions",
    response_model=List[MissionBase],
    tags=["Missions"],
)
def list_missions(db: Session = Depends(get_db)):
    return db.query(Mission).all()


@app.get(
    "/missions/{mission_id}",
    response_model=MissionResponse,
    tags=["Missions"],
)
def get_mission(mission_id: int, db: Session = Depends(get_db)):
    mission = db.query(Mission).filter(Mission.id == mission_id).first()
    if not mission:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Mission with ID {mission_id} not found"
        )
    return mission


@app.patch(
    "/missions/{mission_id}",
    response_model=MissionResponse,
    tags=["Missions"],
)
def assign_cat_to_mission(
        mission_id: int,
        update: MissionUpdate,
        db: Session = Depends(get_db)
):
    mission = db.query(Mission).filter(Mission.id == mission_id).first()
    if not mission:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Mission with ID {mission_id} not found"
        )

    if mission.completed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot modify completed mission"
        )

    if update.cat_id:
        cat = db.query(Cat).filter(Cat.id == update.cat_id).first()
        if not cat:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Cat with ID {update.cat_id} not found"
            )
        active = db.query(Mission).filter(
            Mission.cat_id == update.cat_id,
            Mission.completed == False,
            Mission.id != mission_id
        ).first()
        if active:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cat already assigned to another active mission"
            )

    mission.cat_id = update.cat_id
    mission.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(mission)
    return mission


@app.delete(
    "/missions/{mission_id}",
    response_model=MessageResponse,
    tags=["Missions"],
)
def delete_mission(mission_id: int, db: Session = Depends(get_db)):
    mission = db.query(Mission).filter(Mission.id == mission_id).first()
    if not mission:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Mission with ID {mission_id} not found"
        )
    if mission.cat_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete assigned mission"
        )
    db.delete(mission)
    db.commit()
    return {"message": f"Mission {mission_id} successfully deleted"}


@app.patch(
    "/targets/{target_id}",
    response_model=TargetResponse,
    tags=["Targets"],
)
def update_target(
        target_id: int,
        update: TargetUpdate,
        db: Session = Depends(get_db)
):
    target = db.query(Target).filter(Target.id == target_id).first()
    if not target:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Target with ID {target_id} not found"
        )

    mission = db.query(Mission).filter(Mission.id == target.mission_id).first()
    if mission.completed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot modify target of completed mission"
        )

    if update.notes is not None:
        target.notes = update.notes
    if update.complete is not None:
        target.complete = update.complete

    target.updated_at = datetime.utcnow()
    db.commit()
    db.refresh(target)

    all_targets = db.query(Target).filter(Target.mission_id == target.mission_id).all()
    if all(t.complete for t in all_targets):
        mission.completed = True
        mission.updated_at = datetime.utcnow()
        db.commit()

    return target


@app.get(
    "/targets/{target_id}",
    response_model=TargetResponse,
    tags=["Targets"],
)
def get_target(target_id: int, db: Session = Depends(get_db)):
    target = db.query(Target).filter(Target.id == target_id).first()
    if not target:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Target with ID {target_id} not found"
        )
    return target

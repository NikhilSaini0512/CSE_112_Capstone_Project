from pydantic import BaseModel, EmailStr
from typing import Optional

class LawyerCreate(BaseModel):
    name: str
    email: EmailStr
    department: str
    specialization: str
    experience_years: int
    bio: Optional[str] = None

class LawyerResponse(BaseModel):
    id: str
    name: str
    email: str
    department: str
    specialization: str
    experience_years: int
    bio: Optional[str]
    average_rating: float = 0.0
    total_reviews: int = 0
    appointment_count: int = 0 

class LawyerUpdate(BaseModel):
    name: Optional[str] = None
    department: Optional[str] = None
    specialization: Optional[str] = None
    experience_years: Optional[int] = None
    bio: Optional[str] = None
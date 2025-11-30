from pydantic import BaseModel
from datetime import datetime
from typing import Optional

class AppointmentCreate(BaseModel):
    lawyer_id: str
    datetime: datetime
    problem_description: str

class AppointmentResponse(BaseModel):
    id: str
    user_id: str
    lawyer_id: str
    datetime: datetime
    problem_description: str
    status: str
    created_at: datetime
    user_name: Optional[str] = None
    lawyer_name: Optional[str] = None
    reviewed: bool = False # <-- ADDED

class AppointmentUpdate(BaseModel):
    status: Optional[str] = None
    datetime: Optional[datetime] = None
    reviewed: Optional[bool] = None # <-- ADDED
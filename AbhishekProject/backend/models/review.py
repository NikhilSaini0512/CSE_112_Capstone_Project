from pydantic import BaseModel
from typing import Optional
from datetime import datetime

class ReviewCreate(BaseModel):
    lawyer_id: str
    rating: int  # 1-5
    comment: Optional[str] = None

class ReviewResponse(BaseModel):
    id: str
    user_id: str
    lawyer_id: str
    rating: int
    comment: Optional[str]
    created_at: datetime
    user_name: Optional[str] = None
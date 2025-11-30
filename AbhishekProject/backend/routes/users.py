from fastapi import APIRouter, HTTPException, status, Depends
from models.user import UserResponse, UserUpdate
from database.connection import get_database
from routes.auth import get_current_user
from bson import ObjectId
from typing import List

router = APIRouter()

@router.get("/profile", response_model=UserResponse)
async def get_user_profile(current_user: dict = Depends(get_current_user)):
    """Get current user's profile"""
    db = await get_database()
    
    user = await db.users.find_one({"_id": ObjectId(current_user["user_id"])})
    if not user:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="User not found"
        )
    
    return UserResponse(
        id=str(user["_id"]),
        name=user["name"],
        email=user["email"],
        role=user["role"]
    )

@router.get("/stats/dashboard")
async def get_user_stats(current_user: dict = Depends(get_current_user)):
    """Get dashboard statistics for current user"""
    db = await get_database()
    
    if current_user["role"] == "admin":
        total_users = await db.users.count_documents({})
        total_lawyers = await db.lawyers.count_documents({})
        total_appointments = await db.appointments.count_documents({})
        
        return {
            "role": "admin",
            "total_users": total_users,
            "total_lawyers": total_lawyers,
            "total_appointments": total_appointments
        }
    
    elif current_user["role"] == "lawyer":
        user = await db.users.find_one({"_id": ObjectId(current_user["user_id"])})
        lawyer_doc = await db.lawyers.find_one({"email": user["email"]})
        
        if not lawyer_doc:
            return {"role": "lawyer", "error": "Lawyer profile not found"}
        
        lawyer_id = str(lawyer_doc["_id"])
        total_appointments = await db.appointments.count_documents({"lawyer_id": lawyer_id})
        
        return {
            "role": "lawyer",
            "total_appointments": total_appointments
        }
    
    else:
        user_id = current_user["user_id"]
        total_appointments = await db.appointments.count_documents({"user_id": user_id})
        
        return {
            "role": "user",
            "total_appointments": total_appointments
        }
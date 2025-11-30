from fastapi import APIRouter, Depends, HTTPException, status
from database.connection import get_database
from routes.auth import get_current_user

router = APIRouter()

@router.get("/stats")
async def get_admin_stats(current_user: dict = Depends(get_current_user)):
    # Only admin can access this
    if current_user["role"] != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only admins can access stats"
        )

    db = await get_database()

    total_users = await db.users.count_documents({})
    total_lawyers = await db.lawyers.count_documents({})
    total_appointments = await db.appointments.count_documents({})

    return {
        "total_users": total_users,
        "total_lawyers": total_lawyers,
        "total_appointments": total_appointments,
    }

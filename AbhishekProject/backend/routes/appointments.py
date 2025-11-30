from fastapi import APIRouter, HTTPException, status, Depends
from models.appointment import AppointmentCreate, AppointmentResponse, AppointmentUpdate # <-- Import AppointmentUpdate
# Assuming 'database.connection' provides a function like get_database that returns an async MongoDB client
from database.connection import get_database 
from routes.auth import get_current_user
from bson import ObjectId
from datetime import datetime
from typing import List, Dict, Any

router = APIRouter()

# --- EXISTING ROUTES (create_appointment, get_my_appointments) ---
# Omitted for brevity, assume they are the same as provided above.
# The only necessary change is ensuring AppointmentResponse has the 'reviewed' field from the models.

@router.post("/", response_model=AppointmentResponse)
async def create_appointment(appointment: AppointmentCreate, current_user: dict = Depends(get_current_user)):
    db = await get_database()
    
    lawyer = await db.lawyers.find_one({"_id": ObjectId(appointment.lawyer_id)})
    if not lawyer:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Lawyer not found"
        )
    
    appointment_dict = {
        "user_id": current_user["user_id"],
        "lawyer_id": appointment.lawyer_id,
        "datetime": appointment.datetime,
        "problem_description": appointment.problem_description,
        "status": "scheduled",
        "created_at": datetime.utcnow(),
        "reviewed": False # Initialize new appointments as not reviewed
    }
    
    result = await db.appointments.insert_one(appointment_dict)
    user = await db.users.find_one({"_id": ObjectId(current_user["user_id"])})
    
    return AppointmentResponse(
        id=str(result.inserted_id),
        user_name=user["name"] if user else None,
        lawyer_name=lawyer["name"],
        **appointment_dict
    )

@router.get("/my-appointments", response_model=List[AppointmentResponse])
async def get_my_appointments(current_user: dict = Depends(get_current_user)):
    db = await get_database()
    
    appointments_cursor = db.appointments.find({"user_id": current_user["user_id"]}).sort("datetime", -1)
    appointments = await appointments_cursor.to_list(length=None)
    
    appointment_responses = []
    for appointment in appointments:
        user = await db.users.find_one({"_id": ObjectId(appointment["user_id"])})
        lawyer = await db.lawyers.find_one({"_id": ObjectId(appointment["lawyer_id"])})
        
        # Ensure 'reviewed' is present, defaulting to False if not in old documents
        reviewed_status = appointment.get("reviewed", False) 

        appointment_responses.append(AppointmentResponse(
            id=str(appointment["_id"]),
            user_id=appointment["user_id"],
            lawyer_id=appointment["lawyer_id"],
            datetime=appointment["datetime"],
            problem_description=appointment["problem_description"],
            status=appointment["status"],
            created_at=appointment["created_at"],
            reviewed=reviewed_status, # Include the reviewed status
            user_name=user["name"] if user else None,
            lawyer_name=lawyer["name"] if lawyer else None
        ))
    
    return appointment_responses

# -------------------------------------------------------------
# --- NEW ROUTE: MARK APPOINTMENT AS COMPLETED/REVIEWED -------
# -------------------------------------------------------------

@router.put("/{appointment_id}/complete")
async def mark_appointment_complete(appointment_id: str, current_user: dict = Depends(get_current_user)):
    """
    Allows the user to mark a past, scheduled appointment as completed.
    """
    db = await get_database()
    
    try:
        appt_obj_id = ObjectId(appointment_id)
    except:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid appointment ID.")

    user_id_str = current_user["user_id"]

    # 1. Find the appointment and verify ownership/status
    appointment = await db.appointments.find_one({
        "_id": appt_obj_id,
        "user_id": user_id_str,
        "status": "scheduled" # Only scheduled appointments can be marked complete
    })

    if not appointment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Appointment not found or is not scheduled."
        )

    # 2. Update status to 'completed'
    update_result = await db.appointments.update_one(
        {"_id": appt_obj_id},
        {"$set": {"status": "completed"}}
    )
    
    if update_result.modified_count == 0:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update appointment status."
        )
    
    return {"message": "Appointment status updated to completed."}

# -------------------------------------------------------------
# --- NEW ROUTES FOR DASHBOARD STATISTICS (THE FIX) -----------
# -------------------------------------------------------------

@router.get("/stats/admin", response_model=Dict[str, Any])
async def get_admin_dashboard_stats(current_user: dict = Depends(get_current_user)):
    """
    FIX: Fetches total, platform-wide counts for the Admin Dashboard.
    """
    db = await get_database()
    
    total_users = await db.users.count_documents({})
    total_lawyers = await db.lawyers.count_documents({})
    total_appointments = await db.appointments.count_documents({})
    
    return {
        "total_users": total_users,
        "total_lawyers": total_lawyers,
        "total_appointments": total_appointments,
    }

@router.get("/stats/lawyers", response_model=List[Dict[str, Any]])
async def get_lawyers_with_appointment_counts(current_user: dict = Depends(get_current_user)):
    """
    FIX: Aggregates appointment counts for all lawyers, correcting the ID type mismatch.
    """
    db = await get_database()

    pipeline = [
        # Group appointments by lawyer_id (string) and status to get initial counts
        {
            "$group": {
                "_id": {"lawyer_id": "$lawyer_id", "status": "$status"},
                "count": {"$sum": 1}
            }
        },
        # Group by lawyer_id (string) to consolidate status counts
        {
            "$group": {
                "_id": "$_id.lawyer_id",
                "total_appointments": {"$sum": "$count"},
                "scheduled_appointments": {
                    "$sum": {"$cond": [{"$eq": ["$_id.status", "scheduled"]}, "$count", 0]}
                },
                "completed_appointments": {
                    "$sum": {"$cond": [{"$eq": ["$_id.status", "completed"]}, "$count", 0]}
                },
            }
        },
        
        # CRITICAL FIX: Convert the string ID back to ObjectId for the $lookup
        {
            "$addFields": {
                "lawyerObjectId": {"$toObjectId": "$_id"}
            }
        },
        
        # Join with the lawyers collection using the converted ObjectId
        {
            "$lookup": {
                "from": "lawyers",
                "localField": "lawyerObjectId",
                "foreignField": "_id",
                "as": "lawyer_details"
            }
        },
        
        # Filter out results where the join failed
        {"$match": {"lawyer_details": {"$ne": []}}},
        
        # Unwind the lawyer details array
        {"$unwind": "$lawyer_details"},
        
        # Project the final document structure
        {
            "$project": {
                "_id": 0,
                "id": {"$toString": "$lawyer_details._id"},
                "name": "$lawyer_details.name",
                "email": "$lawyer_details.email",
                "department": "$lawyer_details.department",
                "specialization": "$lawyer_details.specialization",
                "experience_years": "$lawyer_details.experience_years",
                "total_appointments": 1,
                "scheduled_appointments": 1,
                "completed_appointments": 1,
                "total_reviews": "$lawyer_details.total_reviews",
                "average_rating": "$lawyer_details.average_rating",
            }
        }
    ]

    results = db.appointments.aggregate(pipeline)
    lawyers_with_appts_data = await results.to_list(length=None)
    
    all_lawyers_cursor = db.lawyers.find({})
    all_lawyers_raw = await all_lawyers_cursor.to_list(length=None)
    
    appts_map = {r['id']: r for r in lawyers_with_appts_data}
    
    final_list = []
    for lawyer in all_lawyers_raw:
        lawyer_id_str = str(lawyer["_id"])
        
        if lawyer_id_str in appts_map:
            final_list.append(appts_map[lawyer_id_str])
        else:
            final_list.append({
                "id": lawyer_id_str,
                "name": lawyer["name"],
                "email": lawyer["email"],
                "department": lawyer["department"],
                "specialization": lawyer["specialization"],
                "experience_years": lawyer.get("experience_years", 0),
                "total_appointments": 0, 
                "scheduled_appointments": 0,
                "completed_appointments": 0,
                "total_reviews": lawyer.get("total_reviews", 0),
                "average_rating": lawyer.get("average_rating", 0),
            })

    return final_list
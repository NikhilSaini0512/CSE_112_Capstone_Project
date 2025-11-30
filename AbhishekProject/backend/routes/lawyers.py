from fastapi import APIRouter, HTTPException, status, Depends
from models.lawyer import LawyerCreate, LawyerResponse # Assuming LawyerResponse is updated to include appointment_count
from database.connection import get_database
from routes.auth import get_current_user
from bson import ObjectId
from typing import List

router = APIRouter()

@router.post("/", response_model=LawyerResponse)
async def create_lawyer(lawyer: LawyerCreate, current_user: dict = Depends(get_current_user)):
    if current_user["role"] != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only admin can add lawyers"
        )
    
    db = await get_database()
    
    existing_lawyer = await db.lawyers.find_one({"email": lawyer.email})
    if existing_lawyer:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Lawyer email already exists"
        )
    
    lawyer_dict = lawyer.dict()
    result = await db.lawyers.insert_one(lawyer_dict)
    
    # NOTE: Assuming LawyerResponse model includes 'appointment_count: int = 0' now.
    return LawyerResponse(
        id=str(result.inserted_id),
        **lawyer_dict,
        average_rating=0.0,
        total_reviews=0,
        appointment_count=0  # Initialize new field
    )

@router.get("/", response_model=List[LawyerResponse])
async def get_lawyers():
    db = await get_database()
    
    # --- START: MODIFIED LOGIC USING AGGREGATION PIPELINE ---
    
    pipeline = [
        # 1. Lookup Reviews and calculate stats
        {
            "$lookup": {
                "from": "reviews",
                "localField": "_id",
                "foreignField": "lawyer_id",
                "as": "reviews"
            }
        },
        {
            "$addFields": {
                "total_reviews": {"$size": "$reviews"},
                "average_rating": {
                    "$avg": "$reviews.rating"
                }
            }
        },
        
        # 2. Lookup Appointments and calculate count (NEW REQUIREMENT)
        {
            "$lookup": {
                "from": "appointments", 
                "localField": "_id",
                "foreignField": "lawyer_id",
                "as": "appointments"
            }
        },
        {
            "$addFields": {
                "appointment_count": {"$size": "$appointments"}
            }
        },
        
        # 3. Project the final structure and clean up types
        {
            "$project": {
                "_id": 0, # Exclude default MongoDB _id
                "id": {"$toString": "$_id"}, # Convert _id to string 'id'
                "name": 1,
                "email": 1,
                "department": 1,
                "specialization": 1,
                "experience_years": 1,
                "bio": {"$ifNull": ["$bio", None]}, # Handle optional bio
                "total_reviews": 1,
                # Round and ensure it's a float/decimal
                "average_rating": {"$round": [{"$ifNull": ["$average_rating", 0]}, 1]}, 
                "appointment_count": 1, # Include the new count
                #"reviews": 0, 
                #"appointments": 0 
            }
        }
    ]

    lawyers_cursor = db.lawyers.aggregate(pipeline)
    lawyers_data = await lawyers_cursor.to_list(length=None)
    

    lawyer_responses = [LawyerResponse(**lawyer) for lawyer in lawyers_data]
    
    return lawyer_responses
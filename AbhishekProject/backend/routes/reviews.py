from fastapi import APIRouter, HTTPException, status, Depends
from models.review import ReviewCreate, ReviewResponse
# Import AppointmentUpdate from the updated model file
from models.appointment import AppointmentUpdate 
from database.connection import get_database
from routes.auth import get_current_user
from bson import ObjectId
from datetime import datetime
from typing import List

router = APIRouter()

@router.post("/", status_code=status.HTTP_201_CREATED)
async def create_review(review: ReviewCreate, current_user: dict = Depends(get_current_user)):
    db = await get_database()
    user_id_str = current_user["user_id"]
    
    # 1. Enforce Review Policy: Find a COMPLETED, UNREVIEWED appointment for this lawyer/user
    appointment = await db.appointments.find_one({
        "user_id": user_id_str,
        "lawyer_id": review.lawyer_id,
        "status": "completed",
        "reviewed": {"$ne": True} # Check for not reviewed
    })
    
    if not appointment:
        # Check if already reviewed (more specific error)
        already_reviewed = await db.appointments.find_one({
            "user_id": user_id_str,
            "lawyer_id": review.lawyer_id,
            "reviewed": True
        })
        if already_reviewed:
             raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="You have already reviewed a completed appointment with this lawyer."
            )
        
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Review submission failed: No completed appointment available for review."
        )

    # 2. Insert the new review
    review_dict = {
        "user_id": user_id_str,
        "lawyer_id": review.lawyer_id,
        "rating": review.rating,
        "comment": review.comment,
        "created_at": datetime.utcnow()
    }
    
    result = await db.reviews.insert_one(review_dict)

    # 3. Mark Appointment as Reviewed (CRITICAL for preventing double reviews)
    await db.appointments.update_one(
        {"_id": appointment["_id"]},
        {"$set": {"reviewed": True}}
    )

    # 4. Update Lawyer Stats (CRITICAL for dashboards)
    lawyer_id_obj = ObjectId(review.lawyer_id)
    
    # Calculate new average rating and total count using aggregation
    review_stats = await db.reviews.aggregate([
        {"$match": {"lawyer_id": review.lawyer_id}},
        {"$group": {
            "_id": "$lawyer_id",
            "total_reviews": {"$sum": 1},
            "average_rating_float": {"$avg": "$rating"}
        }}
    ]).to_list(length=1)

    if review_stats:
        stats = review_stats[0]
        # Update lawyers collection
        await db.lawyers.update_one(
            {"_id": lawyer_id_obj},
            {"$set": {
                "total_reviews": stats["total_reviews"],
                # Round to one decimal place for "X.X" display (e.g., 4.3)
                "average_rating": round(stats["average_rating_float"], 1) 
            }}
        )
    
    # Fetch user for final response
    user = await db.users.find_one({"_id": ObjectId(user_id_str)})
    
    return ReviewResponse(
        id=str(result.inserted_id),
        user_name=user["name"] if user else None,
        **review_dict
    )

@router.get("/lawyer/{lawyer_id}", response_model=List[ReviewResponse])
async def get_lawyer_reviews(lawyer_id: str):
    # ... (No change to this route) ...
    db = await get_database()
    
    reviews_cursor = db.reviews.find({"lawyer_id": lawyer_id})
    reviews = await reviews_cursor.to_list(length=None)
    
    review_responses = []
    for review in reviews:
        user = await db.users.find_one({"_id": ObjectId(review["user_id"])})
        
        review_responses.append(ReviewResponse(
            id=str(review["_id"]),
            user_id=review["user_id"],
            lawyer_id=review["lawyer_id"],
            rating=review["rating"],
            comment=review["comment"],
            created_at=review["created_at"],
            user_name=user["name"] if user else None
        ))
    
    return review_responses
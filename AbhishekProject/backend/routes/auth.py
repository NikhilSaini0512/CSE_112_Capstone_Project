from fastapi import APIRouter, HTTPException, status, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from models.user import UserCreate, UserLogin, UserResponse
from utils.password import hash_password, verify_password
from utils.auth import create_access_token, verify_token
from database.connection import get_database
from bson import ObjectId

router = APIRouter()
security = HTTPBearer()

@router.get("/auth")
async def auth_root():
    return {"message": "Auth routes working", "endpoints": ["/auth/register", "/auth/login"]}

@router.post("/auth/register", response_model=UserResponse)
async def register(user: UserCreate):
    print(f"Registration attempt for: {user.email}")
    
    db = await get_database()
    
    # Check if user exists
    existing_user = await db.users.find_one({"email": user.email})
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )
    
    # Hash password and create user
    hashed_password = hash_password(user.password)
    
    user_doc = {
        "name": user.name,
        "email": user.email,
        "password": hashed_password,
        "role": user.role
    }
    
    result = await db.users.insert_one(user_doc)
    print(f"User created with ID: {result.inserted_id}")
    
    return UserResponse(
        id=str(result.inserted_id),
        name=user.name,
        email=user.email,
        role=user.role
    )

@router.post("/auth/login")
async def login(user_credentials: UserLogin):
    print(f"Login attempt for: {user_credentials.email}")
    
    db = await get_database()
    
    user = await db.users.find_one({"email": user_credentials.email})
    if not user or not verify_password(user_credentials.password, user["password"]):
        print(f"Invalid credentials for: {user_credentials.email}")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials"
        )
    
    access_token = create_access_token(
        data={"sub": user["email"], "role": user["role"], "user_id": str(user["_id"])}
    )
    
    print(f"Login successful for: {user_credentials.email}")
    
    return {
        "access_token": access_token,
        "token_type": "bearer",
        "user": UserResponse(
            id=str(user["_id"]),
            name=user["name"],
            email=user["email"],
            role=user["role"]
        )
    }

async def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security)):
    token = credentials.credentials
    payload = verify_token(token)
    return payload
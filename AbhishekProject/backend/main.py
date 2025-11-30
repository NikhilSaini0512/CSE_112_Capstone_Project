from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from database.connection import connect_to_mongo, close_mongo_connection

# Lifespan event handler
@asynccontextmanager
async def lifespan(app: FastAPI):
    await connect_to_mongo()
    print("✅ Database connected")
    yield
    await close_mongo_connection()
    print("❌ Database disconnected")

app = FastAPI(
    title="Lawyer Booking API", 
    version="1.0.0",
    lifespan=lifespan
)

# CORS middleware - for development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routers
try:
    from routes import auth
    app.include_router(auth.router, prefix="/api/auth", tags=["Authentication"])
    print("✅ Auth routes loaded")
except ImportError as e:
    print(f"❌ Auth routes failed: {e}")

try:
    from routes import users
    app.include_router(users.router, prefix="/api/users", tags=["Users"])
    print("✅ Users routes loaded")
except ImportError as e:
    print(f"❌ Users routes failed: {e}")

try:
    from routes import lawyers
    app.include_router(lawyers.router, prefix="/api/lawyers", tags=["Lawyers"])
    print("✅ Lawyers routes loaded")
except ImportError as e:
    print(f"❌ Lawyers routes failed: {e}")

try:
    from routes import appointments
    app.include_router(appointments.router, prefix="/api/appointments", tags=["Appointments"])
    print("✅ Appointments routes loaded")
except ImportError as e:
    print(f"❌ Appointments routes failed: {e}")

try:
    from routes import reviews
    app.include_router(reviews.router, prefix="/api/reviews", tags=["Reviews"])
    print("✅ Reviews routes loaded")
except ImportError as e:
    print(f"❌ Reviews routes failed: {e}")

@app.get("/")
async def root():
    return {"message": "Lawyer Booking API is running"}

@app.get("/health")
async def health_check():
    return {"status": "healthy", "message": "API is working"}

if __name__ == "_main_":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
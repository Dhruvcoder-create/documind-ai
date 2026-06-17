import uvicorn
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .database import init_db
from .routes import auth, settings, documents, chat, study, analytics

app = FastAPI(
    title="DocuMind AI API",
    description="Backend services for the DocuMind AI Document Intelligence Platform",
    version="1.0.0"
)

# CORS configurations for React Vite frontend (defaults to localhost:5173)
origins = [
    "http://localhost:3000",
    "http://localhost:5173",
    "http://127.0.0.1:3000",
    "http://127.0.0.1:5173",
    "*"  # Fallback wildcard for local testing
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Initialize database schemas on startup
@app.on_event("startup")
def on_startup():
    init_db()

# Include endpoint routers
app.include_router(auth.router, prefix="/api")
app.include_router(settings.router, prefix="/api")
app.include_router(documents.router, prefix="/api")
app.include_router(chat.router, prefix="/api")
app.include_router(study.router, prefix="/api")
app.include_router(analytics.router, prefix="/api")

@app.get("/health", tags=["System"])
def health_check():
    return {"status": "healthy", "service": "DocuMind AI"}

if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)

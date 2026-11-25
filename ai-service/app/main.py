
from fastapi import FastAPI

app = FastAPI(
    title="Buildverse AI Service",
    description="AI-powered software experimentation engine",
    version="0.1.0"
)


@app.get("/")
def root():
    return {
        "message": "Welcome to Buildverse AI Service",
        "status": "running"
    }


@app.get("/health")
def health_check():
    return {
        "status": "UP",
        "service": "buildverse-ai-service"
    }

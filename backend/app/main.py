"""FastAPI application entry point.

Run (from the backend folder):  uvicorn app.main:app --reload
Swagger UI:  http://localhost:8000/docs      ReDoc: http://localhost:8000/redoc
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.errors import register_error_handlers
from app.routers import assets, dashboard, employees, meta, subscriptions

app = FastAPI(
    title="Smart IT Asset & Subscription Management API",
    version="1.0.0",
    description=(
        "REST API for employees, IT assets, software subscriptions and the technology dashboard. "
        "All money is INR. All 'today' calculations use Indian Standard Time (Asia/Kolkata).\n\n"
        "Errors always look like `{\"error\": {\"code\", \"message\", \"details\"}}`."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origin_list,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
    allow_headers=["*"],
)

register_error_handlers(app)

for module in (employees, assets, subscriptions, dashboard, meta):
    app.include_router(module.router)


@app.get("/", include_in_schema=False)
def root():
    return {"name": app.title, "docs": "/docs", "health": "/health"}

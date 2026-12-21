"""FastAPI application entry point.

Run (from the backend folder):  uvicorn app.main:app --reload
Swagger UI:  http://localhost:8000/docs      ReDoc: http://localhost:8000/redoc
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.errors import register_error_handlers
from app.routers import assets, auth, budget, dashboard, employees, meta, subscriptions, users

app = FastAPI(
    title="Smart IT Asset & Subscription Management API",
    version="1.1.0",
    description=(
        "REST API for employees, IT assets, software subscriptions and the technology dashboard. "
        "All money is INR. All 'today' calculations use Indian Standard Time (Asia/Kolkata).\n\n"
        "Errors always look like `{\"error\": {\"code\", \"message\", \"details\"}}`.\n\n"
        "**Sign in first:** call `POST /auth/login`, then click *Authorize* and paste the `access_token`. "
        "Admin users can create and change data; Viewer users can only read."
    ),
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().cors_origin_list,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "PUT", "OPTIONS"],
    allow_headers=["*"],
    # Lets the browser read the CSV file name on cross-origin downloads.
    expose_headers=["Content-Disposition"],
)

register_error_handlers(app)

for module in (auth, users, employees, assets, subscriptions, dashboard, budget, meta):
    app.include_router(module.router)


@app.get("/", include_in_schema=False)
def root():
    return {"name": app.title, "docs": "/docs", "health": "/health"}

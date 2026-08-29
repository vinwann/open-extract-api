"""Combines all API routers into one."""

from fastapi import APIRouter

from src.api import artifacts, health, parse

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(parse.router)
api_router.include_router(artifacts.router)

"""Minimal Pydantic v2 models for the demo-saas app."""

from pydantic import BaseModel


class User(BaseModel):
    username: str
    role: str = "user"

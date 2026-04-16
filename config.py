import os

class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "veterinaria_online_2026")
    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL")
    SQLALCHEMY_TRACK_MODIFICATIONS = False
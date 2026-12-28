"""FastAPI service for account, image storage, and recipe generation."""

import logging
import mimetypes
import os
import re
import shutil
import tempfile
import time
from pathlib import Path
from typing import Annotated
from uuid import uuid4

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field
from starlette.background import BackgroundTask

from ..utils import blob_storage, dbms, manage_db
from .graph import run_image_recipe_session

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env", override=True)

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger("recipe_api")

app = FastAPI(title="Image Recipe API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv(
        "FRONTEND_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173",
    ).split(","),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)
bearer_scheme = HTTPBearer(auto_error=False)
MAX_IMAGE_BYTES = 10 * 1024 * 1024
TOKEN_TTL_SECONDS = 12 * 60 * 60
ACTIVE_TOKENS: dict[str, tuple[str, float]] = {}
USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9_.-]{3,100}$")
ALLOWED_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp"}


class Credentials(BaseModel):
    username: str = Field(min_length=3, max_length=100)
    password: str = Field(min_length=1, max_length=256)


class PasswordChange(BaseModel):
    current_password: str = Field(min_length=1, max_length=256)
    new_password: str = Field(min_length=8, max_length=256)


class RecipeRequest(BaseModel):
    servings: int = Field(default=2, ge=1, le=20)


def _open_connection():
    try:
        return dbms.get_connection()
    except Exception as error:
        logger.exception("Could not connect to the user database")
        raise HTTPException(status_code=503, detail="Database is unavailable.") from error


def _issue_token(username: str) -> str:
    token = os.urandom(32).hex()
    ACTIVE_TOKENS[token] = (username, time.time() + TOKEN_TTL_SECONDS)
    return token


def current_username(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(bearer_scheme),
    ],
) -> str:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=401,
            detail="Bearer token required.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    session = ACTIVE_TOKENS.get(credentials.credentials)
    if session is None or session[1] <= time.time():
        ACTIVE_TOKENS.pop(credentials.credentials, None)
        raise HTTPException(
            status_code=401,
            detail="Session is invalid or expired. Please log in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return session[0]


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/auth/register", status_code=201)
def register(credentials: Credentials) -> dict[str, object]:
    username = credentials.username.strip()
    if not USERNAME_PATTERN.fullmatch(username):
        raise HTTPException(
            status_code=422,
            detail="Username must be 3-100 characters: letters, numbers, dot, dash, or underscore.",
        )
    if len(credentials.password) < 8:
        raise HTTPException(
            status_code=422,
            detail="Password must have at least 8 characters.",
        )

    connection = _open_connection()
    try:
        cursor = connection.cursor()
        if manage_db.find_hash(cursor, username):
            logger.info("Registration rejected for existing username=%s", username)
            raise HTTPException(
                status_code=409,
                detail="User name already exists in the database. Try another username.",
            )
        cursor.execute(
            "INSERT INTO dbo.user_credits (user_name, password_hash, ip_address) "
            "VALUES (?, ?, ?)",
            (username, dbms.hash_password(credentials.password), dbms.public_ip()),
        )
        connection.commit()
    except HTTPException:
        raise
    except Exception as error:
        connection.rollback()
        logger.exception("Registration failed for username=%s", username)
        raise HTTPException(status_code=500, detail="Registration failed.") from error
    finally:
        connection.close()

    token = _issue_token(username)
    logger.info("User registered username=%s", username)
    return {"registered": True, "authenticated": True, "username": username, "access_token": token}


@app.post("/auth/login")
def login(credentials: Credentials) -> dict[str, object]:
    username = credentials.username.strip()
    connection = _open_connection()
    try:
        stored_hash = manage_db.find_hash(connection.cursor(), username)
    finally:
        connection.close()

    if not stored_hash or not dbms.password_matches(credentials.password, stored_hash):
        logger.warning("Login rejected for username=%s", username)
        raise HTTPException(
            status_code=401,
            detail="Invalid username or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = _issue_token(username)
    logger.info("User logged in username=%s", username)
    return {"authenticated": True, "username": username, "access_token": token}


@app.post("/auth/logout")
def logout(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(bearer_scheme),
    ],
    username: Annotated[str, Depends(current_username)],
) -> dict[str, bool]:
    if credentials is not None:
        ACTIVE_TOKENS.pop(credentials.credentials, None)
    logger.info("User logged out username=%s", username)
    return {"logged_out": True}


@app.put("/users/me/password")
def update_password(
    password_change: PasswordChange,
    username: Annotated[str, Depends(current_username)],
) -> dict[str, bool]:
    if password_change.current_password == password_change.new_password:
        raise HTTPException(
            status_code=422,
            detail="New password must be different from the current password.",
        )

    connection = _open_connection()
    try:
        cursor = connection.cursor()
        stored_hash = manage_db.find_hash(cursor, username)
        if not stored_hash or not dbms.password_matches(
            password_change.current_password, stored_hash
        ):
            raise HTTPException(status_code=401, detail="Current password is incorrect.")
        cursor.execute(
            "UPDATE dbo.user_credits SET password_hash = ? WHERE user_name = ?",
            (dbms.hash_password(password_change.new_password), username),
        )
        connection.commit()
    except HTTPException:
        raise
    except Exception as error:
        connection.rollback()
        logger.exception("Password update failed for username=%s", username)
        raise HTTPException(status_code=500, detail="Password update failed.") from error
    finally:
        connection.close()

    expired_tokens = [
        token for token, session in ACTIVE_TOKENS.items() if session[0] == username
    ]
    for token in expired_tokens:
        ACTIVE_TOKENS.pop(token, None)
    logger.info("Password updated username=%s", username)
    return {"updated": True}


@app.get("/users/me/images")
def list_user_images(
    username: Annotated[str, Depends(current_username)],
) -> dict[str, object]:
    connection = _open_connection()
    try:
        cursor = connection.cursor()
        cursor.execute(
            "SELECT blob_id FROM dbo.user_images WHERE user_name = ? ORDER BY blob_id",
            (username,),
        )
        image_ids = [row[0] for row in cursor.fetchall()]
    finally:
        connection.close()
    return {"username": username, "image_ids": image_ids}


@app.get("/images/{image_id}/content")
def get_user_image(
    image_id: str,
    username: Annotated[str, Depends(current_username)],
) -> FileResponse:
    connection = _open_connection()
    try:
        cursor = connection.cursor()
        cursor.execute(
            "SELECT 1 FROM dbo.user_images WHERE user_name = ? AND blob_id = ?",
            (username, image_id),
        )
        owns_image = cursor.fetchone() is not None
    finally:
        connection.close()

    if not owns_image:
        logger.warning("Image preview denied username=%s image_id=%s", username, image_id)
        raise HTTPException(status_code=404, detail="Image not found for this user.")

    temporary_directory = tempfile.mkdtemp(prefix="image-preview-")
    try:
        image_path = Path(
            blob_storage.download_image(image_id, Path(temporary_directory) / image_id)
        )
    except FileNotFoundError as error:
        shutil.rmtree(temporary_directory, ignore_errors=True)
        raise HTTPException(status_code=404, detail="Stored image was not found.") from error
    except Exception as error:
        shutil.rmtree(temporary_directory, ignore_errors=True)
        logger.exception("Image preview download failed image_id=%s", image_id)
        raise HTTPException(status_code=502, detail="Could not load stored image.") from error

    logger.info("Serving image preview username=%s image_id=%s", username, image_id)
    return FileResponse(
        image_path,
        media_type=mimetypes.guess_type(image_path.name)[0] or "application/octet-stream",
        background=BackgroundTask(shutil.rmtree, temporary_directory, ignore_errors=True),
    )


@app.post("/images/upload", status_code=201)
def upload_user_image(
    image: Annotated[UploadFile, File(...)],
    username: Annotated[str, Depends(current_username)],
) -> dict[str, object]:
    original_name = Path(image.filename or "upload").name
    suffix = Path(original_name).suffix.lower()
    if suffix not in ALLOWED_SUFFIXES:
        raise HTTPException(status_code=415, detail="Upload a JPG, PNG, or WEBP image.")

    temp_path: str | None = None
    image_id: str | None = None
    try:
        with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as temporary_file:
            temp_path = temporary_file.name
            total_bytes = 0
            while chunk := image.file.read(1024 * 1024):
                total_bytes += len(chunk)
                if total_bytes > MAX_IMAGE_BYTES:
                    raise HTTPException(
                        status_code=413,
                        detail="Image exceeds the 10 MB upload limit.",
                    )
                temporary_file.write(chunk)

        logger.info(
            "Image upload requested username=%s filename=%s size_bytes=%s",
            username,
            original_name,
            total_bytes,
        )
        image_id = blob_storage.upload_image(temp_path)
        connection = _open_connection()
        try:
            connection.cursor().execute(
                "INSERT INTO dbo.user_images (user_name, blob_id) VALUES (?, ?)",
                (username, image_id),
            )
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()
    except HTTPException:
        if image_id:
            try:
                blob_storage.delete_image(image_id)
            except Exception:
                logger.exception("Could not remove unlinked blob image_id=%s", image_id)
        raise
    except Exception as error:
        logger.exception("Image upload failed username=%s", username)
        if image_id:
            try:
                blob_storage.delete_image(image_id)
            except Exception:
                logger.exception("Could not remove unlinked blob image_id=%s", image_id)
        raise HTTPException(status_code=502, detail="Image upload failed.") from error
    finally:
        image.file.close()
        if temp_path:
            Path(temp_path).unlink(missing_ok=True)

    logger.info("Image stored and linked username=%s image_id=%s", username, image_id)
    return {"uploaded": True, "image_id": str(image_id)}


@app.post("/recipes/{image_id}")
def create_recipe(
    image_id: str,
    request: RecipeRequest,
    username: Annotated[str, Depends(current_username)],
) -> dict[str, object]:
    connection = _open_connection()
    try:
        cursor = connection.cursor()
        cursor.execute(
            "SELECT 1 FROM dbo.user_images WHERE user_name = ? AND blob_id = ?",
            (username, image_id),
        )
        owns_image = cursor.fetchone() is not None
    finally:
        connection.close()

    if not owns_image:
        logger.warning("Recipe request denied username=%s image_id=%s", username, image_id)
        raise HTTPException(status_code=404, detail="Image not found for this user.")

    session_id = str(uuid4())
    try:
        with tempfile.TemporaryDirectory(prefix="recipe-image-") as temporary_directory:
            image_path = blob_storage.download_image(
                image_id,
                Path(temporary_directory) / image_id,
            )
            logger.info(
                "Starting recipe graph username=%s image_id=%s session_id=%s",
                username,
                image_id,
                session_id,
            )
            state = run_image_recipe_session(
                image_path,
                servings=request.servings,
                session_id=session_id,
            )
    except FileNotFoundError as error:
        logger.exception("Stored image missing image_id=%s", image_id)
        raise HTTPException(status_code=404, detail="Stored image was not found.") from error
    except Exception as error:
        logger.exception("Recipe workflow failed username=%s image_id=%s", username, image_id)
        raise HTTPException(status_code=502, detail="Recipe generation failed.") from error

    if state.get("error"):
        logger.error("Recipe graph returned an error session_id=%s", session_id)
        raise HTTPException(status_code=502, detail="Recipe generation failed.")

    logger.info("Recipe graph completed username=%s session_id=%s", username, session_id)
    return {
        "session_id": session_id,
        "image_id": image_id,
        "classification": state.get("classification", {}),
        "recipe": state.get("recipe", {}),
        "recipe_text": state.get("recipe_text", ""),
    }
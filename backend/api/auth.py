"""Authentication API routes."""
import logging
from fastapi import APIRouter, HTTPException, Depends, status
from models.schemas import LoginRequest, RegisterRequest, TokenResponse
from utils.auth import hash_password, verify_password, create_access_token, get_current_user
from services.database import execute_query, execute_write

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/auth", tags=["auth"])


def ensure_default_users():
    """Create default users if not present."""
    existing = execute_query("SELECT COUNT(*) as cnt FROM users")
    if existing and existing[0]["cnt"] > 0:
        return
    defaults = [
        ("dev", "dev@example.ai", "developer123", "Demo Developer", "admin"),
        ("auditor", "auditor@example.ai", "auditor123", "Senior Auditor", "auditor"),
        ("manager", "manager@example.ai", "manager123", "Operations Manager", "manager"),
    ]
    for username, email, pwd, full_name, role in defaults:
        execute_write(
            "INSERT INTO users (username, email, password_hash, full_name, role) VALUES (?, ?, ?, ?, ?)",
            (username, email, hash_password(pwd), full_name, role),
        )
    logger.info("Default users created")


@router.post("/login", response_model=TokenResponse)
async def login(req: LoginRequest):
    """Login - accepts email or username."""
    identifier = req.username.strip()
    rows = execute_query(
        "SELECT * FROM users WHERE username = ? OR email = ?",
        (identifier, identifier),
    )
    if not rows:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    user = rows[0]
    if not verify_password(req.password, user["password_hash"]):
        raise HTTPException(status_code=401, detail="Invalid credentials")

    token = create_access_token({
        "sub": user["username"],
        "user_id": user["id"],
        "email": user["email"],
        "role": user["role"],
        "full_name": user["full_name"],
    })
    return TokenResponse(
        access_token=token,
        user={
            "id": user["id"],
            "username": user["username"],
            "email": user["email"],
            "full_name": user["full_name"],
            "role": user["role"],
        },
    )


@router.post("/register", response_model=TokenResponse)
async def register(req: RegisterRequest):
    """Register a new user."""
    existing = execute_query(
        "SELECT id FROM users WHERE username = ? OR email = ?",
        (req.username, req.email),
    )
    if existing:
        raise HTTPException(status_code=409, detail="User already exists")

    user_id = execute_write(
        "INSERT INTO users (username, email, password_hash, full_name, role) VALUES (?, ?, ?, ?, ?)",
        (req.username, req.email, hash_password(req.password), req.full_name or req.username, req.role or "auditor"),
    )
    token = create_access_token({
        "sub": req.username,
        "user_id": user_id,
        "email": req.email,
        "role": req.role or "auditor",
        "full_name": req.full_name or req.username,
    })
    return TokenResponse(
        access_token=token,
        user={
            "id": user_id,
            "username": req.username,
            "email": req.email,
            "full_name": req.full_name or req.username,
            "role": req.role or "auditor",
        },
    )


@router.get("/me")
async def get_me(user=Depends(get_current_user)):
    """Get current user details."""
    return {
        "id": user.get("user_id"),
        "username": user.get("sub"),
        "email": user.get("email"),
        "role": user.get("role"),
        "full_name": user.get("full_name"),
    }

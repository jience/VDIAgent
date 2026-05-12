import jwt
import pytest
import os
from datetime import datetime, timedelta
from vdiagent.auth import get_user_id_from_token, create_access_token, JWT_SECRET

def test_jwt_extraction_valid():
    token = create_access_token(user_id="user_123")
    user_id = get_user_id_from_token(token)
    assert user_id == "user_123"

def test_jwt_extraction_invalid():
    token = "invalid.token.here"
    user_id = get_user_id_from_token(token)
    assert user_id is None

def test_jwt_extraction_expired():
    token = create_access_token(user_id="user_123", expires_delta=timedelta(minutes=-1))
    user_id = get_user_id_from_token(token)
    assert user_id is None

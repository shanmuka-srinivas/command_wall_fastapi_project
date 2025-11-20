from fastapi import FastAPI, Depends, HTTPException, Request
import httpx
from fastapi.security import HTTPAuthorizationCredentials

from src.core.config import config
from src.core.middleware.logging import AccessTokenBearer
from src.models.user_auth import AuthResponse, AuthUser, RolesWithUsersResponse, RolesData

access_bearer_token = AccessTokenBearer()
AUTH_BASE_URL = config.STAG_AUTH_BASE_URL

# async def get_current_user(request: Request):
#     # Extract cookies from the incoming request
#     cookies = request.cookies
#
#     async with httpx.AsyncClient(follow_redirects=True) as client:
#         try:
#             # Call Laravel to validate session & get user
#             resp = await client.get(
#                 f"{LARAVEL_BASE_URL}/user",
#                 cookies=cookies,   # forward session cookies
#                 timeout=10.0
#             )
#         except httpx.RequestError:
#             raise HTTPException(status_code=502, detail="Laravel auth server unreachable")
#
#     if resp.status_code != 200:
#         raise HTTPException(status_code=401, detail="Invalid session")
#
#     data = resp.json()
#     if data.get("status") != "success" or not data["data"].get("user"):
#         raise HTTPException(status_code=401, detail="Authentication failed")
#
#     # Return the user object from Laravel
#     return data["data"]["user"]
#

async def get_current_user(token_data: tuple[HTTPAuthorizationCredentials, str] = Depends(access_bearer_token)) -> AuthUser:

    creds, subdomain = token_data
    token = creds.credentials  # This is the actual JWT string
    
    if not token:
        raise HTTPException(status_code=401, detail="No authentication token provided")
    
    if not subdomain:
        raise HTTPException(status_code=400, detail="No subdomain provided in headers")

    # Prepare request payload
    payload = {
        "token": token,
        "subdomain": subdomain
    }

    async with httpx.AsyncClient(follow_redirects=True) as client:
        try:
            resp = await client.post(
                f"{AUTH_BASE_URL}/auth/verify-session",
                json=payload,
                timeout=10.0
            )
        except httpx.RequestError:
            raise HTTPException(status_code=502, detail="Auth service unreachable")
    
    print(f"Auth session response: {resp.json()}")
    
    if resp.status_code != 200:
        raise HTTPException(status_code=401, detail="Invalid session")

    try:
        auth_response = resp.json()
        
        # Handle different possible response formats
        if isinstance(auth_response, dict):
            # If response has a 'user' field directly
            if "user" in auth_response:
                user_data = auth_response["user"]
            # If response matches the AuthResponse format
            elif "data" in auth_response and "user" in auth_response["data"]:
                user_data = auth_response["data"]["user"]
            # If response is the user object directly
            elif "id" in auth_response and "name" in auth_response and "email" in auth_response and "date_of_acceptance" in auth_response\
                    and "role_id" in auth_response and "role_name" in auth_response and "departments" in auth_response and "department_units" in auth_response:
                user_data = auth_response
            else:
                raise HTTPException(status_code=401, detail="Authentication failed - unexpected response format")
        else:
            raise HTTPException(status_code=502, detail="Invalid auth response format")
            
        # Create a User object from the response
        user = AuthUser(**user_data)
        return user
    except Exception as e:
        print(f"Error parsing auth response: {e}")
        raise HTTPException(status_code=502, detail="Invalid auth response format")


async def get_org_roles(token_data: tuple[HTTPAuthorizationCredentials, str] = Depends(access_bearer_token)) -> RolesData:
    creds, subdomain = token_data
    token = creds.credentials  # This is the actual JWT string
    
    if not token:
        raise HTTPException(status_code=401, detail="No authentication token provided")
    
    if not subdomain:
        raise HTTPException(status_code=400, detail="No subdomain provided in headers")

    # Prepare request payload
    payload = {
        "token": token,
        "subdomain": subdomain
    }

    async with httpx.AsyncClient(follow_redirects=True) as client:
        try:
            resp = await client.post(
                f"{AUTH_BASE_URL}/command_wall/roles/verify",
                json=payload,
                timeout=10.0
            )
        except httpx.RequestError:
            raise HTTPException(status_code=502, detail="Auth service unreachable")
    
    print(f"Roles verification response: {resp.json()}")
    
    if resp.status_code != 200:
        raise HTTPException(status_code=401, detail="Invalid session")

    try:
        roles_response = resp.json()
        
        # Handle different possible response formats
        if isinstance(roles_response, dict):
            # If response has a 'roles' field directly
            if "roles" in roles_response:
                roles_data = RolesData(**roles_response)
            # If response matches the RolesWithUsersResponse format
            elif "data" in roles_response and isinstance(roles_response["data"], dict):
                roles_data = RolesData(**roles_response["data"])
            # If response is the roles data object directly
            elif "tenant_id" in roles_response:
                roles_data = RolesData(**roles_response)
            else:
                raise HTTPException(status_code=502, detail="Invalid roles response format")
        else:
            raise HTTPException(status_code=502, detail="Invalid roles response format")
            
        return roles_data
    except Exception as e:
        print(f"Error parsing roles response: {e}")
        raise HTTPException(status_code=502, detail="Invalid auth response format")


async def user_auth_check(token_data: tuple[HTTPAuthorizationCredentials, str] = Depends(access_bearer_token)):
    creds, subdomain = token_data
    token = creds.credentials  # This is the actual JWT string
    
    if not token:
        raise HTTPException(status_code=401, detail="No authentication token provided")
    
    if not subdomain:
        raise HTTPException(status_code=400, detail="No subdomain provided in headers")

    # Prepare request payload
    payload = {
        "token": token,
        "subdomain": subdomain
    }

    async with httpx.AsyncClient(follow_redirects=True) as client:
        try:
            # Call auth service to validate session
            resp = await client.post(
                f"{AUTH_BASE_URL}/auth/verify-session",
                json=payload,
                timeout=10.0
            )
        except httpx.RequestError:
            raise HTTPException(status_code=502, detail="Auth service unreachable")

    if resp.status_code != 200:
        raise HTTPException(status_code=401, detail="Invalid session")

    try:
        data = resp.json()
        
        # Handle different possible response formats
        if isinstance(data, dict):
            # If response has a 'user' field directly
            if "user" in data:
                return data["user"]
            # If response matches the AuthResponse format
            elif "data" in data and "user" in data["data"]:
                return data["data"]["user"]
            # If response is the user object directly
            elif "id" in data and "name" in data and "email" in data:
                return data
            else:
                raise HTTPException(status_code=401, detail="Authentication failed - unexpected response format")
        else:
            raise HTTPException(status_code=401, detail="Authentication failed - unexpected response format")
            
    except Exception as e:
        print(f"Error parsing auth check response: {e}")
        raise HTTPException(status_code=502, detail="Invalid auth response format")

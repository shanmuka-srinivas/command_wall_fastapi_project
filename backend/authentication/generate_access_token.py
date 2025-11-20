import base64
import httpx
import os
from fastapi import HTTPException
from src.service.tenant_service import update_configuration


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ENV_FILE = os.path.join(BASE_DIR, "..", ".env")


def update_env_var(key: str, value: str, env_file: str = ENV_FILE):
    if not os.path.exists(env_file):
        raise FileNotFoundError(f"{env_file} not found")
    updated = False
    lines = []
    with open(env_file, "r") as f:
        for line in f:
            stripped = line.strip()
            if stripped.startswith(f"{key}=") or stripped.startswith(f"{key} "):
                # Replace only the key, drop any old value or comment
                lines.append(f"{key}={value}\n")
                updated = True
            else:
                lines.append(line)
    if not updated:
        # Make sure there's a newline before adding new var
        if lines and not lines[-1].endswith("\n"):
            lines[-1] = lines[-1] + "\n"
        lines.append(f"{key}={value}\n")
    with open(env_file, "w") as f:
        f.writelines(lines)


async def get_access_token(client_id, client_secret, refresh_token, token_url, collection, source_id):
    try:
        # Prepare Basic Auth header (QuickBooks requires Base64(client_id:client_secret))
        basic_auth = base64.b64encode(f"{client_id}:{client_secret}".encode()).decode()
        headers = {
            "Authorization": f"Basic {basic_auth}",
            "Content-Type": "application/x-www-form-urlencoded"
        }

        data = {
            "grant_type": "refresh_token",
            "refresh_token": refresh_token
        }

        # Make the token refresh request
        with httpx.Client(timeout=30.0) as client:
            response = client.post(token_url, headers=headers, data=data)

        # If QuickBooks returns an error status
        if response.status_code != 200:
            raise HTTPException(
                status_code=response.status_code,
                detail=response.text
            )

        # Parse the new tokens
        tokens = response.json()
        access_token = tokens.get("access_token")
        new_refresh_token = tokens.get("refresh_token")

        # Persist the new tokens
        if new_refresh_token:
            update_env_var("REFRESH_TOKEN", new_refresh_token, ENV_FILE)

        if access_token:
            update_env_var("ACCESS_TOKEN", access_token, ENV_FILE)

        # Optionally update configuration in DB or settings
        await update_configuration(access_token, new_refresh_token, collection, source_id)

        # Return the new tokens
        return {
            "access_token": access_token,
            "refresh_token": new_refresh_token,
            "expires_in": tokens.get("expires_in")
        }

    # Important: re-raise HTTPException to avoid catching it below
    except HTTPException:
        raise

    except httpx.RequestError as e:
        raise HTTPException(status_code=500, detail=f"Request error: {str(e)}")

    except httpx.HTTPStatusError as e:
        raise HTTPException(status_code=e.response.status_code, detail=f"HTTP error: {str(e)}")

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Unexpected error: {str(e)}")
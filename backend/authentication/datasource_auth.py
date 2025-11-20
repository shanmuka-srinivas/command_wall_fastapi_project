import httpx
from authentication.generate_access_token import get_access_token

token_url = "https://oauth.platform.intuit.com/oauth2/v1/tokens/bearer"

async def check_authentication(configurator, base_url=None, collection=None,source_id = None):

    headers = {
        "Authorization": f"Bearer {configurator.access_token}",
        "Accept": "application/json"
    }

    check_url = f"{base_url}/preferences"
    try:
        with httpx.Client(timeout=15.0) as client:
            resp = client.get(check_url, headers=headers)
        if resp.status_code == 200:
            return True
        elif resp.status_code == 401:
            await get_access_token(
                configurator.client_id, configurator.client_secret,
                configurator.refresh_token, token_url, collection,
                source_id
            )
            return True
        else:
            return False

    except httpx.RequestError as e:
        return False

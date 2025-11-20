from typing import Optional, List
from fastapi import APIRouter, Query, Depends
import requests
import dotenv
import os
from src.core.middleware.auth import get_current_user
from src.models.user_auth import AuthUser

dotenv.load_dotenv()
BITRIX24_WEBHOOK_URL = os.environ.get("BITRIX24_WEBHOOK_URL")

router = APIRouter()

@router.get("/test_bitrix24_integration/")
async def test_bitrix24_integration(
    service_name: Optional[List[str]] = Query(None),
    current_user: AuthUser = Depends(get_current_user)
):

    default_path_list = [
        "tasks.task",
        "task.item",
        "sale.order",
        "sale.paysystem",
        "user.userfield",
        "bizproc.workflow.template",
        "crm.item",
        "catalog.product.service",
        "crm.timeline.logmessage",
        "tasks.task.history"
    ]
    path_list = service_name if service_name else default_path_list

    all_services_data = []

    for path in path_list:
        url = f"{BITRIX24_WEBHOOK_URL}{path}.list.json"

        try:
            response = requests.get(url, timeout=10)
            response.raise_for_status()
            deals = response.json()
            all_services_data.append({"service": path,"status": "success","data": deals})

        except requests.exceptions.RequestException as e:
            all_services_data.append({"service": path, "status": "failed", "error": f"Connection error: {str(e)}"})

        except ValueError:
            all_services_data.append({"service": path, "status": "failed", "error": "Invalid JSON response"})

    return {"status": "completed", "results": all_services_data}

import dotenv
import httpx
from connectors.base_connector import Connector


class QuickBooks(Connector):
    def get_data(self):
        base_url = f"https://sandbox-quickbooks.api.intuit.com/v3/company/{self.configurator.company_id}"

        path_list = self.configurator.services

        headers = {
            "Authorization": f"Bearer {self.configurator.access_token}",
            "Accept": "application/json"
        }
        all_services_data = []

        for path in path_list:
            url = f"{base_url}/query?query=select * from {path}"
            try:
                with httpx.Client(timeout=30.0) as client:
                    response = client.get(url, headers=headers)
                    response.raise_for_status()
                    query_response = response.json().get("QueryResponse", {})
                    data = query_response.get(path, [])
                all_services_data.append({"service": path, "status": "success", "data": data})

            except httpx.RequestError as e:
                all_services_data.append({"service": path, "status": "failed", "error": f"Connection error: {str(e)}"})

            except httpx.HTTPStatusError as e:
                all_services_data.append(
                    {"service": path, "status": "failed", "error": f"HTTP error: {e.response.text}"})

            except ValueError:
                all_services_data.append({"service": path, "status": "failed", "error": "Invalid JSON response"})

            except Exception as e:
                all_services_data.append({"service": path, "status": "failed", "error": f"Unexpected error: {str(e)}"})

        return all_services_data
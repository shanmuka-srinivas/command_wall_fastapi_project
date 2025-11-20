import requests
from connectors.base_connector import Connector


class Bitrix24(Connector):
    def get_data(self):
        path_list = self.configurator.services
        bitrix24_webhook_url = self.configurator.bitrix24_webhook_url

        all_services_data = []

        for path in path_list:
            url = f"{bitrix24_webhook_url}{path}.json"

            try:
                response = requests.get(url, timeout=10)
                response.raise_for_status()
                result = response.json().get('result', {})
                if isinstance(result, dict) and 'tasks' in result:
                    deals = result['tasks']
                else:
                    deals = result if isinstance(result, list) else []
                all_services_data.append({"service": path, "status": "success", "data": deals})

            except requests.exceptions.RequestException as e:
                all_services_data.append({"service": path, "status": "failed", "error": f"Connection error: {str(e)}"})

            except ValueError:
                all_services_data.append({"service": path, "status": "failed", "error": "Invalid JSON response"})

        return all_services_data
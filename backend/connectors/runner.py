import dotenv
import os
from connectors.bitrix24 import Bitrix24
from connectors.quickbooks import QuickBooks
from src.models.configure_api_models import Bitrix24Config, QuickBooksConfig


dotenv.load_dotenv()

BITRIX24_WEBHOOK_URL = os.environ.get("BITRIX24_WEBHOOK_URL")
ACCESS_TOKEN = os.environ.get("ACCESS_TOKEN")
COMPANY_ID = os.environ.get("COMPANY_ID")


def call_get_data(connector):
    return connector.get_data()


if __name__ == "__main__":

    bitrix_config = Bitrix24Config(
        bitrix24_webhook_url=BITRIX24_WEBHOOK_URL,
        services=['tasks.task', 'task.item']
    )

    quickbooks_config = QuickBooksConfig(
        access_token=ACCESS_TOKEN,
        company_id=COMPANY_ID,
        services=["Invoice", "Customer"]
    )


    bitrix_connector = Bitrix24(configurator=bitrix_config)
    quickbooks_connector = QuickBooks(configurator=quickbooks_config)


    print(call_get_data(bitrix_connector))
    print(call_get_data(quickbooks_connector))
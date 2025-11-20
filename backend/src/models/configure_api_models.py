from pydantic import BaseModel


default_bitrix24_path_dict = {
    "task": "tasks.task.list",
    "item": "task.item.list",
    "user_get": "user.get",
    "crm_deal_list": "crm.deal.list",
    "crm_contact_list": "crm.contact.list",
    "crm_company_list": "crm.company.list",
    "timeman_status": "timeman.status",
    "sonet_group_get": "sonet_group.get",
    "department_get": "department.get",
    "im_chat_get": "im.chat.get"
}


default_quickbooks_path_list = [
    "Invoice",
    "Customer",
    "Payment",
    "Vendor"
]

class Bitrix24Config(BaseModel):
    datasource_name: str = "Bitrix24"
    bitrix24_webhook_url: str = "bitrix24_webhook_url"
    services: list[str] = list(default_bitrix24_path_dict.keys())

    @classmethod
    def from_tenant_config(cls, tenant_config: dict):
        requested_keys = tenant_config.get("services",[])
        mapped_services = [
            default_bitrix24_path_dict[key]
            for key in requested_keys
            if key in default_bitrix24_path_dict
        ]
        return cls(
            bitrix24_webhook_url=tenant_config.get("bitrix24_webhook_url", "bitrix24_webhook_url"),
            services=mapped_services,
        )

class QuickBooksConfig(BaseModel):
    datasource_name: str = "QuickBooks"
    client_id: str = "client_id"
    client_secret: str = "client_secret"
    refresh_token: str = "refresh_token"
    access_token: str = "access_token"
    company_id: str = "company_id"
    services: list[str] = default_quickbooks_path_list
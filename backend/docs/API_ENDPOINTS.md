# Command Wall - API Endpoints Documentation

## Overview
This document provides a comprehensive list of all API endpoints in the Command Wall backend, including request/response schemas and target database collections.

## Base URL
- **Development**: `http://localhost:8000`
- **API Documentation**: `http://localhost:8000/docs` (Swagger UI)

## Database Collections
The following MongoDB collections are used across the API:

| Collection Name | Description |
|----------------|-------------|
| `super_kpis` | KPI templates/master KPIs |
| `kpi_packs` | Collections of related KPIs |
| `client_kpis` | Client-specific KPI instances |
| `kpi_agents` | Available agent types |
| `agents_config` | Client-specific agent configurations |
| `kpi_templates` | Dashboard visualization templates |
| `kpi_cards` | Dashboard cards within templates |
| `kpi_widgets` | Widgets within cards |
| `access_control` | Role-based access control rules |
| `alert_notifications` | Alert notification configurations |
| `audit_logs` | System audit trail |
| `action_items` | Action items for KPI deviations and recommendations |
| `action_item_history` | Audit trail for action item changes |
---

## 1. Super KPI Management (`/super_kpis`)

### 1.1 Create Super KPI
- **Method**: `POST`
- **Endpoint**: `/super_kpis/`
- **Description**: Create a new KPI template
- **Request Body**: `SuperKPICreate`
- **Response**: `BaseResponse[SuperKPI]`
- **Target Database**: `super_kpis` (primary), `audit_logs` (audit)
- **Status Code**: 201

### 1.2 Get Super KPIs (Paginated)
- **Method**: `GET`
- **Endpoint**: `/super_kpis/`
- **Description**: Retrieve list of Super KPIs with pagination
- **Query Parameters**: 
  - `page` (int, default: 1)
  - `page_size` (int, default: 10)
- **Response**: `BaseResponse[SuperKPIsResponseData]`
- **Target Database**: `super_kpis`
- **Status Code**: 200

### 1.3 Bulk Upload Super KPIs
- **Method**: `POST`
- **Endpoint**: `/super_kpis/bulk_upload`
- **Description**: Create multiple Super KPIs at once
- **Request Body**: `List[SuperKPICreate]`
- **Response**: `BaseResponse[List[SuperKPI]]`
- **Target Database**: `super_kpis` (primary), `audit_logs` (audit)
- **Status Code**: 201

### 1.4 Get Super KPI by ID
- **Method**: `GET`
- **Endpoint**: `/super_kpis/{kpi_id}`
- **Description**: Retrieve a single Super KPI by ID
- **Path Parameters**: `kpi_id` (ObjectId)
- **Response**: `BaseResponse[SuperKPI]`
- **Target Database**: `super_kpis`
- **Status Code**: 200

### 1.5 Update Super KPI
- **Method**: `PUT`
- **Endpoint**: `/super_kpis/{kpi_id}`
- **Description**: Update Super KPI details
- **Path Parameters**: `kpi_id` (ObjectId)
- **Request Body**: `SuperKPIUpdate`
- **Response**: `BaseResponse[SuperKPI]`
- **Target Database**: `super_kpis` (primary), `audit_logs` (audit)
- **Status Code**: 200

### 1.6 Delete Super KPI
- **Method**: `DELETE`
- **Endpoint**: `/super_kpis/{kpi_id}`
- **Description**: Delete a Super KPI template
- **Path Parameters**: `kpi_id` (ObjectId)
- **Response**: `BaseResponse`
- **Target Database**: `super_kpis` (primary), `audit_logs` (audit)
- **Status Code**: 200

---

## 2. KPI Packs Management (`/kpi_packs`)

### 2.1 Create KPI Pack
- **Method**: `POST`
- **Endpoint**: `/kpi_packs/`
- **Description**: Create a new KPI pack
- **Request Body**: `KPIPackCreate`
- **Response**: `BaseResponse[KPIPack]`
- **Target Database**: `kpi_packs` (primary), `audit_logs` (audit)
- **Status Code**: 201

### 2.2 Get KPI Packs
- **Method**: `GET`
- **Endpoint**: `/kpi_packs/`
- **Description**: Retrieve list of KPI packs
- **Query Parameters**: 
  - `client_id` (int, default: 0)
  - `sector` (List[str], optional)
  - `client_pack_id` (int, default: 0)
- **Response**: `BaseResponse[List[KPIPack]]`
- **Target Database**: `kpi_packs`, `kpi_collection`, `client_kpis`
- **Status Code**: 200

### 2.3 Get KPI Pack by ID
- **Method**: `GET`
- **Endpoint**: `/kpi_packs/{kpi_pack_id}`
- **Description**: Retrieve a single KPI pack by ID
- **Path Parameters**: `kpi_pack_id` (ObjectId)
- **Query Parameters**: `client_id` (int, default: 0)
- **Response**: `BaseResponse[KPIPack]`
- **Target Database**: `kpi_packs`, `kpi_collection`, `client_kpis`
- **Status Code**: 200

### 2.4 Update KPI Pack
- **Method**: `PUT`
- **Endpoint**: `/kpi_packs/{kpi_pack_id}`
- **Description**: Update KPI pack details
- **Path Parameters**: `kpi_pack_id` (ObjectId)
- **Request Body**: `KPIPackUpdate`
- **Response**: `BaseResponse[KPIPack]`
- **Target Database**: `kpi_packs` (primary), `audit_logs` (audit)
- **Status Code**: 200

### 2.5 Delete KPI Pack
- **Method**: `DELETE`
- **Endpoint**: `/kpi_packs/{kpi_pack_id}`
- **Description**: Delete a KPI pack
- **Path Parameters**: `kpi_pack_id` (ObjectId)
- **Response**: `BaseResponse`
- **Target Database**: `kpi_packs` (primary), `audit_logs` (audit)
- **Status Code**: 200

### 2.6 Get KPIs by Pack ID
- **Method**: `GET`
- **Endpoint**: `/kpi_packs/{kpi_pack_id}/kpis`
- **Description**: Retrieve KPIs for a specific pack
- **Path Parameters**: `kpi_pack_id` (ObjectId)
- **Query Parameters**: 
  - `client_id` (int, default: 0)
  - `client_pack_id` (int, default: 0)
- **Response**: `BaseResponse[List[SuperKPIImport]]`
- **Target Database**: `kpi_packs`, `kpi_collection`, `client_kpis`
- **Status Code**: 200

---

## 3. Client KPI Management (`/client_kpis`)

### 3.1 Import Client KPIs
- **Method**: `POST`
- **Endpoint**: `/client_kpis/import_client_kpis`
- **Description**: Import KPIs to client from a pack
- **Request Body**: `ClientImportCreate`
- **Response**: `BaseResponse`
- **Target Database**: `client_kpis` (primary), `kpi_packs`, `kpi_collection`, `audit_logs`
- **Status Code**: 201

### 3.2 Create Client KPI
- **Method**: `POST`
- **Endpoint**: `/client_kpis/client/{client_id}/kpi_packs/{kpi_pack_id}/kpis`
- **Description**: Create a new KPI for a client
- **Path Parameters**: 
  - `client_id` (int)
  - `kpi_pack_id` (ObjectId)
- **Request Body**: `ClientKPICreate`
- **Response**: `BaseResponse`
- **Target Database**: `client_kpis` (primary), `kpi_packs`, `audit_logs`
- **Status Code**: 201

### 3.3 Get Client KPIs
- **Method**: `GET`
- **Endpoint**: `/client_kpis/client/{client_id}/kpis`
- **Description**: Get all KPIs for a specific client
- **Path Parameters**: `client_id` (int)
- **Query Parameters**: `kpi_pack_id` (ObjectId, optional)
- **Response**: `Union[List[ClientKPIPack], ClientKPIPack]`
- **Target Database**: `client_kpis`
- **Status Code**: 200

### 3.4 Update Client KPI
- **Method**: `PUT`
- **Endpoint**: `/client_kpis/client/{client_id}/kpi_packs/{kpi_pack_id}/kpis/{kpi_id}`
- **Description**: Update a specific client KPI
- **Path Parameters**: 
  - `client_id` (int)
  - `kpi_pack_id` (ObjectId)
  - `kpi_id` (ObjectId)
- **Request Body**: `ClientKPIUpdate`
- **Response**: `BaseResponse`
- **Target Database**: `client_kpis` (primary), `agents_config`, `audit_logs`
- **Status Code**: 200

### 3.5 Get Client KPI
- **Method**: `GET`
- **Endpoint**: `/client_kpis/client/{client_id}/kpi_packs/{kpi_pack_id}/kpis/{kpi_id}`
- **Description**: Get a specific client KPI
- **Path Parameters**: 
  - `client_id` (int)
  - `kpi_pack_id` (ObjectId)
  - `kpi_id` (ObjectId)
- **Response**: `BaseResponse[ClientKPI]`
- **Target Database**: `client_kpis`
- **Status Code**: 200

### 3.6 Delete Client KPI
- **Method**: `DELETE`
- **Endpoint**: `/client_kpis/client/{client_id}/kpi_packs/{kpi_pack_id}/kpis/{kpi_id}`
- **Description**: Delete a specific client KPI
- **Path Parameters**: 
  - `client_id` (int)
  - `kpi_pack_id` (ObjectId)
  - `kpi_id` (ObjectId)
- **Response**: `BaseResponse`
- **Target Database**: `client_kpis` (primary), `audit_logs`
- **Status Code**: 200

---

## 4. Agents Management (`/agents`)

### 4.1 Get Agents
- **Method**: `GET`
- **Endpoint**: `/agents/`
- **Description**: Retrieve list of available agents
- **Response**: `BaseResponse[List[KPIAgent]]`
- **Target Database**: `kpi_agents`
- **Status Code**: 200

---

## 5. Agent Configuration (`/agents_config`)

### 5.1 Get Agent Status
- **Method**: `GET`
- **Endpoint**: `/agents_config/status`
- **Description**: Get agent status overview
- **Query Parameters**: `tenant_id` (int)
- **Response**: `BaseResponse[AgentStatusResponse]`
- **Target Database**: `kpi_agents`, `agents_config`
- **Status Code**: 200

### 5.2 Get Agents Configuration
- **Method**: `GET`
- **Endpoint**: `/agents_config/`
- **Description**: Get agents configuration with pagination
- **Query Parameters**: 
  - `tenant_id` (int)
  - `page` (int, optional)
  - `page_size` (int, optional)
- **Response**: `BaseResponse[Dict]`
- **Target Database**: `kpi_agents`, `agents_config`
- **Status Code**: 200

### 5.3 Get Agent Configuration by ID
- **Method**: `GET`
- **Endpoint**: `/agents_config/{config_id}`
- **Description**: Get single agent configuration
- **Path Parameters**: `config_id` (ObjectId)
- **Query Parameters**: `tenant_id` (int)
- **Response**: `BaseResponse[ClientAgentConfig]`
- **Target Database**: `agents_config`
- **Status Code**: 200

### 5.4 Link KPIs to Agent
- **Method**: `POST`
- **Endpoint**: `/agents_config/{config_id}/link_kpis`
- **Description**: Link KPIs to an agent
- **Path Parameters**: `config_id` (ObjectId)
- **Query Parameters**: `tenant_id` (int)
- **Request Body**: `List[PyObjectId]`
- **Response**: `BaseResponse`
- **Target Database**: `agents_config` (primary), `audit_logs`
- **Status Code**: 200

### 5.5 Get Allowed Agent KPIs
- **Method**: `GET`
- **Endpoint**: `/agents_config/allowed_agent_kpis/{tenant_id}`
- **Description**: Get allowed KPIs for specific agent
- **Path Parameters**: `tenant_id` (int)
- **Query Parameters**: `agent` (Agent enum)
- **Response**: `BaseResponse`
- **Target Database**: `client_kpis`
- **Status Code**: 200

### 5.6 Update Agent Configuration
- **Method**: `PUT`
- **Endpoint**: `/agents_config/{config_id}`
- **Description**: Update agent configuration
- **Path Parameters**: `config_id` (ObjectId)
- **Query Parameters**: `tenant_id` (int)
- **Request Body**: `ClientAgentUpdate`
- **Response**: `BaseResponse[ClientAgentConfig]`
- **Target Database**: `agents_config` (primary), `client_kpis`, `audit_logs`
- **Status Code**: 200

---

## 6. Access Control (`/access_control`)

### 6.1 Create Access Control
- **Method**: `POST`
- **Endpoint**: `/access_control/create_access_control`
- **Description**: Create new access control entry
- **Request Body**: `AccessControlCreate`
- **Response**: `BaseResponse[AccessControlBase]`
- **Target Database**: `access_control` (primary), `audit_logs`
- **Status Code**: 201

### 6.2 Get Access Control
- **Method**: `GET`
- **Endpoint**: `/access_control/get_access_control/{access_control_id}`
- **Description**: Get single access control entry
- **Path Parameters**: `access_control_id` (ObjectId)
- **Response**: `BaseResponse[AccessControlBase]`
- **Target Database**: `access_control`
- **Status Code**: 200

### 6.3 Get All Access Controls
- **Method**: `GET`
- **Endpoint**: `/access_control/get_all_access_controls/{tenant_id}`
- **Description**: Get all access controls for tenant
- **Path Parameters**: `tenant_id` (int)
- **Query Parameters**: 
  - `page` (int, default: 1)
  - `page_size` (int, default: 10)
- **Response**: `BaseResponse[Dict]`
- **Target Database**: `access_control`
- **Status Code**: 200

### 6.4 Update Access Control
- **Method**: `PUT`
- **Endpoint**: `/access_control/update_access_control/{access_control_id}`
- **Description**: Update access control entry
- **Path Parameters**: `access_control_id` (ObjectId)
- **Request Body**: `AccessControlUpdate`
- **Response**: `BaseResponse[AccessControlBase]`
- **Target Database**: `access_control` (primary), `audit_logs`
- **Status Code**: 200

### 6.5 Delete Access Control
- **Method**: `DELETE`
- **Endpoint**: `/access_control/delete_access_control/{access_control_id}`
- **Description**: Delete access control entry
- **Path Parameters**: `access_control_id` (ObjectId)
- **Response**: `BaseResponse`
- **Target Database**: `access_control` (primary), `audit_logs`
- **Status Code**: 200

---

## 7. Alert Notifications (`/alert_notifications`)

### 7.1 Get Alert Notifications
- **Method**: `GET`
- **Endpoint**: `/alert_notifications/{tenant_id}`
- **Description**: Retrieve alert notifications with pagination
- **Path Parameters**: `tenant_id` (int)
- **Query Parameters**: 
  - `page` (int, default: 1)
  - `page_size` (int, default: 10)
- **Response**: `BaseResponse[Dict]`
- **Target Database**: `client_kpis`
- **Status Code**: 200

### 7.2 Get Single Alert Notification
- **Method**: `GET`
- **Endpoint**: `/alert_notifications/notification/{tenant_id}`
- **Description**: Retrieve single alert notification
- **Path Parameters**: `tenant_id` (int)
- **Query Parameters**: `kpi_id` (ObjectId)
- **Response**: `BaseResponse[AlertNotificationBase]`
- **Target Database**: `client_kpis`
- **Status Code**: 200

### 7.3 Update Alert Notification
- **Method**: `PUT`
- **Endpoint**: `/alert_notifications/{tenant_id}`
- **Description**: Update alert notification message template
- **Path Parameters**: `tenant_id` (int)
- **Query Parameters**: `kpi_id` (ObjectId)
- **Request Body**: `AlertNotificationUpdate`
- **Response**: `BaseResponse`
- **Target Database**: `client_kpis` (primary), `audit_logs`
- **Status Code**: 200

### 7.4 Get Message Templates
- **Method**: `GET`
- **Endpoint**: `/alert_notifications/message-templates/`
- **Description**: Get available message template strings
- **Response**: `BaseResponse`
- **Target Database**: None (static data)
- **Status Code**: 200

---

## 8. Audit Logs (`/audit_logs`)

### 8.1 Create Audit Log
- **Method**: `POST`
- **Endpoint**: `/audit_logs/create_audit_log`
- **Description**: Create new audit log entry
- **Request Body**: `CreateAuditLog`
- **Response**: `BaseResponse[AuditLogs]`
- **Target Database**: `audit_logs`
- **Status Code**: 201

### 8.2 Get Audit Log
- **Method**: `GET`
- **Endpoint**: `/audit_logs/get_audit_log/{audit_log_id}`
- **Description**: Get single audit log entry
- **Path Parameters**: `audit_log_id` (ObjectId)
- **Response**: `BaseResponse[AuditLogs]`
- **Target Database**: `audit_logs`
- **Status Code**: 200

### 8.3 Get All Audit Logs
- **Method**: `GET`
- **Endpoint**: `/audit_logs/get_all_audit_logs/{tenant_id}`
- **Description**: Get all audit logs for tenant with pagination
- **Path Parameters**: `tenant_id` (int)
- **Query Parameters**: 
  - `page` (int, default: 1)
  - `page_size` (int, default: 10)
- **Response**: `BaseResponse[Dict]`
- **Target Database**: `audit_logs`
- **Status Code**: 200

---

## 9. Data Sources (`/datasources`)

### 9.1 Upload Excel File
- **Method**: `POST`
- **Endpoint**: `/datasources/upload-excel/`
- **Description**: Upload and parse Excel file for data preview
- **Request Body**: `UploadFile` (multipart/form-data)
- **Response**: `Dict` (file analysis results)
- **Target Database**: None (file processing only)
- **Status Code**: 200

---

## 10. KPI Visualizations (`/visualizations`)

### 10.1 KPI Templates CRUD

#### Create KPI Template
- **Method**: `POST`
- **Endpoint**: `/visualizations/templates`
- **Description**: Create KPI visualization template
- **Request Body**: `KPITemplateCreate`
- **Response**: `BaseResponse[KPITemplate]`
- **Target Database**: `kpi_templates` (primary), `audit_logs`
- **Status Code**: 201

#### Get All KPI Templates
- **Method**: `GET`
- **Endpoint**: `/visualizations/templates`
- **Description**: Get KPI templates with pagination
- **Query Parameters**: 
  - `client_id` (int, default: 0)
  - `page` (int, default: 1)
  - `page_size` (int, default: 10)
- **Response**: `BaseResponse[Dict]`
- **Target Database**: `kpi_templates`
- **Status Code**: 200

#### Get KPI Template by ID
- **Method**: `GET`
- **Endpoint**: `/visualizations/templates/{template_id}`
- **Description**: Get single KPI template
- **Path Parameters**: `template_id` (ObjectId)
- **Response**: `BaseResponse[KPITemplate]`
- **Target Database**: `kpi_templates`
- **Status Code**: 200

#### Update KPI Template
- **Method**: `PUT`
- **Endpoint**: `/visualizations/templates/{template_id}`
- **Description**: Update KPI template
- **Path Parameters**: `template_id` (ObjectId)
- **Request Body**: `KPITemplateUpdate`
- **Response**: `BaseResponse[KPITemplate]`
- **Target Database**: `kpi_templates` (primary), `audit_logs`
- **Status Code**: 200

#### Delete KPI Template
- **Method**: `DELETE`
- **Endpoint**: `/visualizations/templates/{template_id}`
- **Description**: Delete KPI template
- **Path Parameters**: `template_id` (ObjectId)
- **Response**: `BaseResponse`
- **Target Database**: `kpi_templates` (primary), `audit_logs`
- **Status Code**: 200

### 10.2 KPI Cards CRUD

#### Create KPI Card
- **Method**: `POST`
- **Endpoint**: `/visualizations/cards`
- **Description**: Create KPI card within template
- **Query Parameters**: `template_id` (ObjectId)
- **Request Body**: `KPICardCreate`
- **Response**: `BaseResponse[KPICard]`
- **Target Database**: `kpi_cards` (primary), `kpi_templates`, `audit_logs`
- **Status Code**: 201

#### Get All KPI Cards
- **Method**: `GET`
- **Endpoint**: `/visualizations/cards`
- **Description**: Get all KPI cards
- **Response**: `BaseResponse[List[KPICard]]`
- **Target Database**: `kpi_cards`
- **Status Code**: 200

#### Get KPI Card by ID
- **Method**: `GET`
- **Endpoint**: `/visualizations/cards/{card_id}`
- **Description**: Get single KPI card
- **Path Parameters**: `card_id` (ObjectId)
- **Response**: `BaseResponse[KPICard]`
- **Target Database**: `kpi_cards`
- **Status Code**: 200

#### Get KPI Cards by Template
- **Method**: `GET`
- **Endpoint**: `/visualizations/{template_id}/cards`
- **Description**: Get cards for specific template
- **Path Parameters**: `template_id` (ObjectId)
- **Query Parameters**: 
  - `page` (int, default: 1)
  - `page_size` (int, default: 10)
- **Response**: `BaseResponse[Dict]`
- **Target Database**: `kpi_cards`, `kpi_templates`
- **Status Code**: 200

#### Update KPI Card
- **Method**: `PUT`
- **Endpoint**: `/visualizations/cards/{card_id}`
- **Description**: Update KPI card
- **Path Parameters**: `card_id` (ObjectId)
- **Request Body**: `KPICardUpdate`
- **Response**: `BaseResponse[KPICard]`
- **Target Database**: `kpi_cards` (primary), `kpi_templates`, `audit_logs`
- **Status Code**: 200

#### Delete KPI Card
- **Method**: `DELETE`
- **Endpoint**: `/visualizations/cards/{card_id}`
- **Description**: Delete KPI card
- **Path Parameters**: `card_id` (ObjectId)
- **Response**: `BaseResponse`
- **Target Database**: `kpi_cards` (primary), `kpi_templates`, `audit_logs`
- **Status Code**: 200

### 10.3 KPI Widgets CRUD

#### Create KPI Widget
- **Method**: `POST`
- **Endpoint**: `/visualizations/widgets`
- **Description**: Create KPI widget within card
- **Query Parameters**: `card_id` (ObjectId)
- **Request Body**: `KPIWidgetCreate`
- **Response**: `BaseResponse[KPIWidget]`
- **Target Database**: `kpi_widgets` (primary), `kpi_cards`, `kpi_templates`, `audit_logs`
- **Status Code**: 201

#### Get All KPI Widgets
- **Method**: `GET`
- **Endpoint**: `/visualizations/widgets`
- **Description**: Get all KPI widgets
- **Response**: `BaseResponse[List[KPIWidget]]`
- **Target Database**: `kpi_widgets`
- **Status Code**: 200

#### Get KPI Widgets by Card
- **Method**: `GET`
- **Endpoint**: `/visualizations/{card_id}/widgets`
- **Description**: Get widgets for specific card
- **Path Parameters**: `card_id` (ObjectId)
- **Query Parameters**: 
  - `page` (int, default: 1)
  - `page_size` (int, default: 10)
- **Response**: `BaseResponse[Dict]`
- **Target Database**: `kpi_widgets`, `kpi_cards`
- **Status Code**: 200

#### Get KPI Widget by ID
- **Method**: `GET`
- **Endpoint**: `/visualizations/widgets/{widget_id}`
- **Description**: Get single KPI widget
- **Path Parameters**: `widget_id` (ObjectId)
- **Response**: `BaseResponse[KPIWidget]`
- **Target Database**: `kpi_widgets`
- **Status Code**: 200

#### Update KPI Widget
- **Method**: `PUT`
- **Endpoint**: `/visualizations/widgets/{widget_id}`
- **Description**: Update KPI widget
- **Path Parameters**: `widget_id` (ObjectId)
- **Request Body**: `KPIWidgetUpdate`
- **Response**: `BaseResponse[KPIWidget]`
- **Target Database**: `kpi_widgets` (primary), `kpi_cards`, `kpi_templates`, `audit_logs`
- **Status Code**: 200

#### Delete KPI Widget
- **Method**: `DELETE`
- **Endpoint**: `/visualizations/widgets/{widget_id}`
- **Description**: Delete KPI widget
- **Path Parameters**: `widget_id` (ObjectId)
- **Response**: `BaseResponse`
- **Target Database**: `kpi_widgets` (primary), `kpi_cards`, `kpi_templates`, `audit_logs`
- **Status Code**: 200

---

## 11. Laravel Integration (`/laravel`)

### 11.1 Get Laravel User
- **Method**: `GET`
- **Endpoint**: `/laravel/getUser`
- **Description**: Get current authenticated user from Laravel
- **Response**: `BaseResponse[User]`
- **Target Database**: None (external Laravel API)
- **Status Code**: 200

### 11.2 Get Organization Roles
- **Method**: `GET`
- **Endpoint**: `/laravel/orgRoles`
- **Description**: Get organization roles from Laravel
- **Response**: `BaseResponse[RolesData]`
- **Target Database**: None (external Laravel API)
- **Status Code**: 200


## 12. Action Items Management (`/action_items`)

### 12.1 Create Action Item
- **Method**: `POST`
- **Endpoint**: `/action_items/create`
- **Description**: Create a new action item
- **Request Body**: `ActionItemCreate` (includes tenant_id, created_by, created_by_name)
- **Response**: `BaseResponse[ActionItem]`
- **Target Database**: `action_items` (primary), `action_item_history`, `audit_logs`
- **Status Code**: 201

### 12.2 Get Action Item by ID
- **Method**: `POST`
- **Endpoint**: `/action_items/get-item`
- **Description**: Get a single action item with its history
- **Request Body**: `GetActionItemRequest` (tenant_id, action_item_id)
- **Response**: `BaseResponse[ActionItemResponse]`
- **Target Database**: `action_items`, `action_item_history`
- **Status Code**: 200

### 12.3 Get Action Items (Paginated)
- **Method**: `POST`
- **Endpoint**: `/action_items/list`
- **Description**: Get action items with filtering and pagination
- **Request Body**: `GetActionItemsRequest`
  - `tenant_id` (int) - Required
  - `page` (int, default: 1) - Page number
  - `page_size` (int, default: 10) - Page size
  - `status_filter` (List[ActionItemStatus], optional) - Filter by status
  - `priority_filter` (List[ActionItemPriority], optional) - Filter by priority
  - `assigned_to_type` (AssignmentType, optional) - Filter by assignment type
  - `assigned_to_id` (Union[int, str], optional) - Filter by assignment ID
  - `trigger_source_filter` (List[TriggerSource], optional) - Filter by trigger source
- **Response**: `BaseResponse[dict]`
- **Target Database**: `action_items`
- **Status Code**: 200

### 12.4 Get My Action Items
- **Method**: `POST`
- **Endpoint**: `/action_items/my-actions`
- **Description**: Get action items assigned to a specific user
- **Request Body**: `GetMyActionItemsRequest`
  - `tenant_id` (int) - Required
  - `user_id` (int) - Required
  - `page` (int, default: 1) - Page number
  - `page_size` (int, default: 10) - Page size
  - `status_filter` (List[ActionItemStatus], optional) - Filter by status
- **Response**: `BaseResponse[dict]`
- **Target Database**: `action_items`
- **Status Code**: 200

### 12.5 Get Action Items Summary
- **Method**: `POST`
- **Endpoint**: `/action_items/summary`
- **Description**: Get action items summary for dashboard
- **Request Body**: `GetSummaryRequest` (tenant_id)
- **Response**: `BaseResponse[ActionItemSummary]`
- **Target Database**: `action_items`
- **Status Code**: 200

### 12.6 Update Action Item
- **Method**: `PUT`
- **Endpoint**: `/action_items/update/{action_item_id}`
- **Description**: Update an action item
- **Path Parameters**: `action_item_id` (string) - Human-readable Action Item ID (e.g., "A-1", "A-2")
- **Request Body**: `ActionItemUpdate` (includes tenant_id, updated_by, updated_by_name)
- **Response**: `BaseResponse[ActionItem]`
- **Target Database**: `action_items` (primary), `action_item_history`, `audit_logs`
- **Status Code**: 200

### 12.7 Update Action Item Status
- **Method**: `PUT`
- **Endpoint**: `/action_items/update/{action_item_id}/status`
- **Description**: Update action item status with history tracking
- **Path Parameters**: `action_item_id` (string) - Human-readable Action Item ID (e.g., "A-1", "A-2")
- **Request Body**: `ActionItemStatusUpdate` (includes tenant_id, updated_by, updated_by_name)
- **Response**: `BaseResponse[ActionItem]`
- **Target Database**: `action_items` (primary), `action_item_history`, `audit_logs`
- **Status Code**: 200

### 12.8 Add Action Item Comment
- **Method**: `POST`
- **Endpoint**: `/action_items/add-comment/{action_item_id}`
- **Description**: Add a comment to an action item
- **Path Parameters**: `action_item_id` (string) - Human-readable Action Item ID (e.g., "A-1", "A-2")
- **Request Body**: `ActionItemComment` (includes tenant_id, added_by, added_by_name)
- **Response**: `BaseResponse[ActionItemHistory]`
- **Target Database**: `action_item_history` (primary), `action_items`
- **Status Code**: 201

### 12.9 Delete Action Item
- **Method**: `POST`
- **Endpoint**: `/action_items/delete`
- **Description**: Delete an action item and its history
- **Request Body**: `DeleteActionItemRequest` (tenant_id, action_item_id, deleted_by, deleted_by_name)
- **Response**: `BaseResponse`
- **Target Database**: `action_items` (primary), `action_item_history`, `audit_logs`
- **Status Code**: 200

### 12.10 Create Action Item with Files (Recommended)
- **Method**: `POST`
- **Endpoint**: `/action_items/create-with-files`
- **Description**: Create action item with direct file upload (multipart/form-data)
- **Content-Type**: `multipart/form-data`
- **Form Fields**:
  - `tenant_id` (int) - Required
  - `created_by` (int) - Required
  - `created_by_name` (string) - Required
  - `title` (string) - Required
  - `description` (string) - Required
  - `priority` (string) - Required - "High", "Medium", or "Low"
  - `trigger_source` (string) - Required - "KPI", "Agent", or "Manual"
  - `assigned_to` (string) - Required - JSON object as string
  - `trigger_source_id` (string) - Optional - ObjectId as string
  - `due_date` (string) - Optional - ISO 8601 format
  - `tags` (string) - Optional - JSON array as string
  - `files` (file[]) - Optional - Multiple file attachments
- **Response**: `BaseResponse[ActionItem]` with S3 URLs in attachments array
- **Target Database**: `action_items` (primary), `action_item_history`, `audit_logs`
- **File Upload**: Files uploaded to S3 internally, URLs stored in action item
- **Status Code**: 201

### 12.11 Update Action Item with Files
- **Method**: `PUT`
- **Endpoint**: `/action_items/update-with-files/{action_item_id}`
- **Description**: Update action item with direct file upload (multipart/form-data)
- **Content-Type**: `multipart/form-data`
- **Path Parameters**: `action_item_id` (string) - Human-readable Action Item ID (e.g., "A-1", "A-2")
- **Form Fields**:
  - `tenant_id` (int) - Required
  - `updated_by` (int) - Required
  - `updated_by_name` (string) - Required
  - `title` (string) - Optional
  - `description` (string) - Optional
  - `priority` (string) - Optional - "High", "Medium", or "Low"
  - `assigned_to` (string) - Optional - JSON object as string
  - `due_date` (string) - Optional - ISO 8601 format
  - `tags` (string) - Optional - JSON array as string
  - `files` (file[]) - Optional - Multiple file attachments
- **Response**: `BaseResponse[ActionItem]` with updated S3 URLs
- **Target Database**: `action_items` (primary), `action_item_history`, `audit_logs`
- **File Upload**: New files appended to existing attachments
- **Status Code**: 200

### 12.12 Get Activity Feed
- **Method**: `POST`
- **Endpoint**: `/action_items/activity-feed`
- **Description**: Get detailed activity feed with comprehensive change tracking
- **Request Body**: `GetActivityFeedRequest`
  - `tenant_id` (int) - Required
  - `action_item_id` (string) - Optional - Filter by specific action item (e.g., "A-1", "A-2")
  - `page` (int, default: 1) - Page number
  - `page_size` (int, default: 20) - Page size
  - `action_types` (List[str], optional) - Filter by action types
- **Response**: `BaseResponse[ActivityFeedResponse]`
- **Target Database**: `action_item_history`
- **Status Code**: 200

### Action Items - Key Points

**All endpoints use POST/PUT methods with request body**
- ✅ No authentication required
- ✅ tenant_id required in all requests
- ✅ User context (created_by, updated_by, etc.) required for write operations
- ✅ All parameters in request body for clean URLs
- ✅ Complete audit trail with history tracking
- ✅ Multi-tenant isolation enforced
- ✅ Last updated by tracking (updated_by, updated_by_name) in all responses
- ✅ Action item IDs (A-1, A-2, etc.) generated automatically for easy reference
- ✅ Comprehensive activity tracking with detailed field-level changes
- ✅ Activity feed endpoint for complete audit trail and change history
- ✅ Enhanced trigger object with KPI and Agent details (kpi_id, kpi_name, kpi_agent_id, kpi_agent_name)

**Endpoint Pattern**:
- Create: `POST /action_items/create` (JSON) or `/create-with-files` (multipart/form-data with files)
- Read: `POST /action_items/get-item`, `/list`, `/my-actions`, `/summary`
- Update: `PUT /action_items/update/{id}` (JSON) or `/update-with-files/{id}` (multipart/form-data with files)
- Status Update: `PUT /action_items/update/{id}/status`
- Comment: `POST /action_items/add-comment/{id}`
- Delete: `POST /action_items/delete`

**File Attachments**:
- ✅ Direct Upload: Use `/create-with-files` and `/update-with-files/{id}` endpoints (recommended)
- ✅ Pre-Upload: Upload files to S3 separately, then pass URLs in `attachments` array
- ✅ Backend handles S3 upload internally for `-with-files` endpoints
- ✅ New files are appended to existing attachments on update
- ✅ S3 URL format: `https://commandwall-bucket.s3.amazonaws.com/{tenant_id}/action-items/{timestamp}_{filename}`

---

## 13. Health & System Endpoints

### 13.1 Root Endpoint
- **Method**: `GET`
- **Endpoint**: `/`
- **Description**: Basic API health check
- **Response**: `{"message": "Hello from the command wall"}`
- **Target Database**: None
- **Status Code**: 200

### 13.2 Health Check
- **Method**: `GET`
- **Endpoint**: `/health`
- **Description**: Comprehensive health check with database connectivity
- **Response**: `{"status": "ok", "database_connection": "ok"}`
- **Target Database**: MongoDB (ping test)
- **Status Code**: 200 (OK) or 503 (Service Unavailable)

---

## Common Response Format

All endpoints return responses in the following format:

```json
{
  "status": boolean,
  "message": string,
  "data": object | array | null
}
```

## Error Handling

- **400 Bad Request**: Invalid request data or parameters
- **404 Not Found**: Resource not found
- **500 Internal Server Error**: Database or server errors

## Authentication

Most endpoints require authentication through Laravel middleware integration. User context is passed via dependency injection.

## Rate Limiting

Rate limiting may be implemented at the application level. Check with the development team for current limits.

---

**Last Updated**: 2024  
**Version**: 1.0.0

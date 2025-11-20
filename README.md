# Command Wall - KPI Management Platform

## Project Overview

Command Wall is a comprehensive Key Performance Indicator (KPI) management platform built with FastAPI (backend) and Angular (frontend). The platform provides enterprise-grade KPI management capabilities including template creation, client-specific configurations, agent monitoring, access control, and audit logging.

## Architecture

The project follows a microservices architecture with the following components:

- **Backend**: FastAPI-based REST API with MongoDB
- **Frontend**: Angular 20+ SPA with modern UI components
- **Database**: MongoDB with structured collections
- **Containerization**: Docker with Docker Compose orchestration

## Tech Stack

### Backend
- **Framework**: FastAPI 0.116.1
- **Database**: MongoDB 6 with Motor (async driver)
- **Authentication**: Custom middleware with Laravel integration
- **Validation**: Pydantic V2 with custom ObjectId support
- **API Documentation**: Auto-generated OpenAPI/Swagger docs

### Frontend
- **Framework**: Angular 20.1.0
- **Language**: TypeScript 5.8.2
- **Styling**: SCSS with CSS custom properties
- **Build Tool**: Angular CLI with modern build pipeline
- **Testing**: Karma with Jasmine

### Infrastructure
- **Containerization**: Docker with multi-stage builds
- **Orchestration**: Docker Compose with custom networking
- **Database**: MongoDB 6 with persistent volumes

## Project Structure

```
command_wall/
├── backend/                    # FastAPI backend application
│   ├── src/
│   │   ├── api/               # API routes and endpoints
│   │   │   └── routers/       # Modular route definitions
│   │   ├── core/              # Core configuration and utilities
│   │   ├── models/            # Pydantic data models
│   │   ├── schemas/           # Database schema definitions
│   │   └── utils/             # Utility functions and helpers
│   ├── migrations/            # Database migration scripts
│   └── requirements.txt       # Python dependencies
├── frontend/                  # Angular frontend application
│   ├── src/
│   │   └── app/              # Angular application components
│   ├── package.json          # Node.js dependencies
│   └── angular.json          # Angular CLI configuration
└── docker-compose.yaml       # Container orchestration
```

## Core Features

### 1. KPI Management System

#### Super KPIs (Templates)
- **Template Creation**: Create reusable KPI templates with configurable thresholds
- **Threshold Configuration**: Green, yellow, and red ranges with target values
- **Alert Rules**: Configurable alert severity levels (Critical, High, Medium, Low, Info, Warning)
- **Bulk Operations**: Import/export multiple KPIs at once
- **Audit Trail**: Complete change tracking for compliance

#### Client KPIs (Instances)
- **Instance Management**: Create client-specific KPI instances from templates
- **Data Source Integration**: Connect to various data sources
- **Status Management**: Draft, Active, Inactive status workflows
- **Override Capabilities**: Client-specific threshold overrides
- **Linkage Management**: Connect related KPIs for cascading alerts

### 2. Agent Monitoring System

#### Agent Types
- **Monitoring Agent**: Continuous KPI data collection and monitoring
- **Anomaly Agent**: Detect unusual patterns and outliers
- **RCA Agent**: Root Cause Analysis for performance issues

#### Agent Configuration
- **Frequency Control**: Hourly, Daily, Weekly, Monthly execution
- **Output Channels**: Executive Summary, Alert Feed, Co-pilot, Dashboard Widget
- **Notification Channels**: Email, Slack, WhatsApp, Teams integration
- **Execution Controls**: Test mode, circuit breaker, auto-healing
- **Retry Policies**: Configurable retry mechanisms

### 3. Access Control & Security

#### Role-Based Access Control (RBAC)
- **Module Permissions**: View, Edit, Configure, Admin permissions per module
- **Entity Mapping**: Hierarchical organization structure support
- **Time Restrictions**: Configurable access time windows
- **Override Rules**: Entity and user-specific permission overrides

#### Audit & Compliance
- **Comprehensive Logging**: All CRUD operations logged with change details
- **Tenant Isolation**: Multi-tenant architecture with data segregation
- **Change Tracking**: Detailed before/after change documentation

### 4. Data Management

#### KPI Packs
- **Sector-Specific Packs**: Pre-configured KPI collections for different industries
- **Import/Export**: Bulk KPI pack management
- **Client Linking**: Associate packs with specific clients

#### Data Sources
- **Multi-Source Support**: Integration with various data providers
- **Real-time Updates**: Live data streaming capabilities
- **Data Validation**: Input validation and data quality checks

## API Endpoints

### Core KPI Management
```
POST   /super_kpis/                    # Create SuperKPI template
GET    /super_kpis/                    # List SuperKPIs with pagination
GET    /super_kpis/{id}                # Get specific SuperKPI
PUT    /super_kpis/{id}                # Update SuperKPI
DELETE /super_kpis/{id}                # Delete SuperKPI
POST   /super_kpis/bulk_upload         # Bulk create SuperKPIs

POST   /client_kpis/                   # Create client KPI instance
GET    /client_kpis/                   # List client KPIs
GET    /client_kpis/{id}               # Get specific client KPI
PUT    /client_kpis/{id}               # Update client KPI
DELETE /client_kpis/{id}               # Delete client KPI
```

### Agent Management
```
GET    /agents/                        # List available agents
POST   /agents/                        # Create agent configuration
PUT    /agents/{id}                    # Update agent configuration
DELETE /agents/{id}                    # Delete agent configuration
GET    /agents/status                  # Get agent status overview
```

### Access Control
```
POST   /access_control/create_access_control      # Create access control
GET    /access_control/get_access_control/{id}    # Get access control
GET    /access_control/get_all_access_controls/{tenant_id}  # List access controls
PUT    /access_control/update_access_control/{id} # Update access control
DELETE /access_control/delete_access_control/{id} # Delete access control
```

### Audit & Monitoring
```
GET    /audit_logs/                    # List audit logs with filtering
GET    /alert_notifications/           # List alert notifications
POST   /alert_notifications/           # Create alert notification
```

## Database Schema

### Core Collections

#### super_kpis
```json
{
  "_id": "ObjectId",
  "name": "string",
  "description": "string",
  "unit": "string",
  "frequency": "string",
  "sector": "string",
  "category": "string",
  "tags": ["string"],
  "calculation_logic": "string",
  "kpi_threshold_config": {
    "target_value": "number",
    "red_range": {"min": "number", "max": "number"},
    "yellow_range": {"min": "number", "max": "number"},
    "green_range": {"min": "number", "max": "number"},
    "allow_override": "boolean"
  },
  "created_at": "datetime",
  "updated_at": "datetime"
}
```

#### client_kpis
```json
{
  "_id": "ObjectId",
  "super_kpi_id": "ObjectId",
  "name": "string",
  "code": "string",
  "datasource": "string",
  "status": "enum[DRAFT, ACTIVE, INACTIVE]",
  "is_active": "boolean",
  "alert_escalation_logic": "object",
  "ownership_visibility": "object",
  "kpi_linkage": "object",
  "agent_config": "object",
  "kpi_threshold_config": "object",
  "created_at": "datetime",
  "updated_at": "datetime"
}
```

#### agents
```json
{
  "_id": "ObjectId",
  "tenant_id": "number",
  "name": "string",
  "display_name": "string",
  "description": "string",
  "status": "enum[ACTIVE, INACTIVE, MAINTENANCE]",
  "linked_kpi_ids": ["ObjectId"],
  "agent_frequency": "string",
  "output_config": {
    "output_channels": ["string"],
    "notification_channels": ["string"]
  },
  "created_at": "datetime",
  "updated_at": "datetime"
}
```

#### access_control
```json
{
  "_id": "ObjectId",
  "tenant_id": "number",
  "role": {
    "role_name": "string",
    "role_description": "string"
  },
  "entity_mapping": ["HierarchyNode"],
  "permissions": [{
    "module_name": "string",
    "view_permission": "boolean",
    "edit_permission": "boolean",
    "configure_permission": "boolean",
    "admin_permission": "boolean"
  }],
  "time_restrictions": {
    "start_datetime": "string",
    "end_datetime": "string"
  },
  "override_enabled": "boolean",
  "override_rules": ["OverrideRule"]
}
```

## Getting Started

### Prerequisites
- Docker and Docker Compose
- Node.js 18+ (for local frontend development)
- Python 3.9+ (for local backend development)

### Environment Setup

1. **Clone the repository**
   ```bash
   git clone <repository-url>
   cd command_wall
   ```

2. **Create environment file**
   ```bash
   cp .env.example .env
   ```
   Configure the following variables:
   ```
   MONGO_DB_URI=mongodb://mongo:27017
   DB_NAME=command_wall
   ```

3. **Start the application**
   ```bash
   docker-compose up -d
   ```

### Services

- **Backend API**: http://localhost:8000
- **Frontend**: http://localhost:4300
- **MongoDB**: localhost:27017
- **API Documentation**: http://localhost:8000/docs

### Development

#### Backend Development
```bash
cd backend
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
uvicorn src.main:app --reload --host 0.0.0.0 --port 8000
```

#### Frontend Development
```bash
cd frontend
npm install
ng serve --host 0.0.0.0 --port 4300
```

## Docker Configuration

### Services Overview

#### Backend Service
- **Base Image**: Custom Python image
- **Port**: 8000
- **Dependencies**: MongoDB
- **Environment**: MongoDB connection strings
- **Restart Policy**: Always

#### Frontend Service
- **Base Image**: Node.js 22.12 Alpine
- **Port**: 4300
- **Dependencies**: Backend service
- **Build Context**: Root directory
- **Restart Policy**: Always

#### MongoDB Service
- **Base Image**: MongoDB 6
- **Port**: 27017
- **Volumes**: Persistent data storage
- **Restart Policy**: Always

### Networking
- **Custom Network**: `command_wall_network`
- **Service Discovery**: Services communicate using service names
- **Isolation**: Network isolated from other Docker networks

## Security Features

### Authentication & Authorization
- **Multi-tenant Architecture**: Complete tenant data isolation
- **Role-Based Access Control**: Granular permission management
- **Time-based Restrictions**: Configurable access windows
- **Audit Logging**: Comprehensive activity tracking

### Data Protection
- **Input Validation**: Pydantic model validation
- **SQL Injection Prevention**: MongoDB with parameterized queries
- **CORS Configuration**: Configurable cross-origin policies
- **Environment Variables**: Sensitive data protection

## Monitoring & Observability

### Health Checks
- **API Health**: `/health` endpoint with database connectivity check
- **Service Status**: Container health monitoring
- **Database Connectivity**: MongoDB ping verification

### Logging
- **Structured Logging**: JSON-formatted logs with correlation IDs
- **Audit Trails**: Complete CRUD operation logging
- **Error Tracking**: Detailed error logging with stack traces
- **Performance Metrics**: Request/response timing

## Deployment

### Production Considerations
- **Environment Variables**: Secure configuration management
- **Database Security**: MongoDB authentication and encryption
- **Load Balancing**: Multiple backend instances
- **SSL/TLS**: HTTPS termination
- **Backup Strategy**: Automated MongoDB backups
- **Monitoring**: Application performance monitoring

### Scaling
- **Horizontal Scaling**: Multiple backend replicas
- **Database Sharding**: MongoDB cluster setup
- **Caching**: Redis for session and data caching
- **CDN**: Static asset delivery optimization

## Contributing

### Development Guidelines
1. Follow PEP 8 for Python code
2. Use TypeScript strict mode for frontend
3. Write comprehensive tests
4. Update documentation for new features
5. Follow semantic versioning

### Code Quality
- **Linting**: ESLint (frontend), Black/Flake8 (backend)
- **Testing**: Jest (frontend), Pytest (backend)
- **Type Checking**: TypeScript, mypy
- **Security**: Dependency vulnerability scanning

## License

This project is proprietary software. All rights reserved.

## Support

For technical support and feature requests, please contact the development team.

---

**Version**: 1.0.0  
**Last Updated**: 2024  
**Maintainer**: Development Team

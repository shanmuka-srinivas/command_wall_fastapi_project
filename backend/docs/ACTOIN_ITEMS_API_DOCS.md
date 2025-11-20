# Action Items API Documentation

## Overview
The Action Items API provides comprehensive functionality for managing action items within the Command Wall system. Action items are structured tasks created when KPI deviations or Agent recommendations occur, or when manually created by users.

### What are Action Items?
Action Items are structured tasks that help organizations track and manage work that needs to be done based on:
- **KPI Alerts**: When KPIs move from Green to Yellow/Red status
- **Agent Recommendations**: When AI agents suggest corrective actions
- **Manual Creation**: When users create tasks for specific purposes

### Key Features
- **Multi-level Assignment**: Assign to Users, Roles, or Departments
- **Priority Management**: High, Medium, Low priority levels
- **Status Tracking**: Complete lifecycle from Open to Closed
- **Audit Trail**: Full history of all changes and comments
- **Tenant Isolation**: Secure multi-tenant architecture
- **Real-time Updates**: Live status changes and notifications
- **Dashboard Integration**: Summary views and analytics

## Base URL
- **Development**: `http://localhost:8000/action_items`
- **API Documentation**: `http://localhost:8000/docs` (Swagger UI)

## Authentication

### Overview
**Action Items API endpoints do NOT require authentication.** All parameters including `tenant_id` and user context are passed in the request body or query parameters.

### Multi-Tenant Implementation

#### How It Works
1. **Frontend Manages Context**: Frontend tracks current tenant and user
2. **Request Body**: All parameters passed in request body (for POST/PUT)
3. **No Authentication**: No session cookies or tokens required
4. **Tenant Isolation**: tenant_id used to scope all database queries

#### Data Flow
```
Client Request → FastAPI Backend → MongoDB
     ↓                  ↓               ↓
Request Body → Extract tenant_id → Query with tenant_id filter
     ↓                  ↓               ↓
User Context → Audit Logging → Return tenant-specific data
```

### What You Need to Pass

#### Required in Request Body (POST/PUT operations)
```json
{
  "tenant_id": 789,
  "created_by": 123,
  "created_by_name": "John Doe",
  ...other fields
}
```

#### Example Request
```bash
curl -X POST "http://localhost:8000/action_items/create" \
  -H "Content-Type: application/json" \
  -d '{
    "tenant_id": 789,
    "created_by": 123,
    "created_by_name": "John Doe",
    "title": "Fix Revenue KPI",
    "description": "Revenue dropped",
    "priority": "High",
    "trigger": {
      "source": "Manual",
      "kpi_id": null,
      "kpi_name": null,
      "kpi_agent_id": null,
      "kpi_agent_name": null,
      "trigger_reason": "Manual creation by user",
      "trigger_timestamp": "2025-10-23T12:00:00Z"
    },
    "assigned_to": {
      "type": "User",
      "id": 124,
      "name": "Jane Smith"
    }
  }'
```

### Tenant Isolation
The `tenant_id` passed in requests is used to:
- ✅ Scope all database queries to the specified tenant
- ✅ Prevent cross-tenant data access
- ✅ Ensure multi-tenant security
- ✅ Track actions per tenant in audit logs

### Trigger Object Structure

The Action Items API uses a comprehensive `trigger` object that provides detailed information about what triggered the action item creation. This replaces the simple `trigger_source` and `trigger_source_id` fields.

#### Trigger Object Schema
```json
{
  "trigger": {
    "source": "KPI|Agent|Manual",
    "kpi_id": "ObjectId|null",
    "kpi_name": "string|null",
    "kpi_agent_id": "ObjectId|null", 
    "kpi_agent_name": "string|null",
    "trigger_reason": "string|null",
    "trigger_timestamp": "datetime|null"
  }
}
```

#### Field Descriptions

| Field | Type | Description | Required |
|-------|------|-------------|----------|
| `source` | string | Source type: "KPI", "Agent", or "Manual" | ✅ Required |
| `kpi_id` | ObjectId | ID of the KPI that triggered this (for KPI source) | Optional |
| `kpi_name` | string | Name of the KPI (for KPI source) | Optional |
| `kpi_agent_id` | ObjectId | ID of the Agent that triggered this (for Agent source) | Optional |
| `kpi_agent_name` | string | Name of the Agent (for Agent source) | Optional |
| `trigger_reason` | string | Additional context about why it was triggered | Optional |
| `trigger_timestamp` | datetime | When the trigger occurred | Optional |

#### Trigger Source Examples

**1. KPI-Triggered Action Item**
```json
{
  "trigger": {
    "source": "KPI",
    "kpi_id": "507f1f77bcf86cd799439011",
    "kpi_name": "Monthly Revenue",
    "kpi_agent_id": null,
    "kpi_agent_name": null,
    "trigger_reason": "Revenue dropped 15% below target",
    "trigger_timestamp": "2025-10-23T12:00:00Z"
  }
}
```

**2. Agent-Triggered Action Item**
```json
{
  "trigger": {
    "source": "Agent",
    "kpi_id": null,
    "kpi_name": null,
    "kpi_agent_id": "507f1f77bcf86cd799439022",
    "kpi_agent_name": "Marketing Optimization Agent",
    "trigger_reason": "AI detected inefficient marketing spend patterns",
    "trigger_timestamp": "2025-10-23T12:05:00Z"
  }
}
```

**3. Manual Action Item**
```json
{
  "trigger": {
    "source": "Manual",
    "kpi_id": null,
    "kpi_name": null,
    "kpi_agent_id": null,
    "kpi_agent_name": null,
    "trigger_reason": "Manual creation by user",
    "trigger_timestamp": "2025-10-23T12:00:00Z"
  }
}
```

#### Activity Feed Display

In the activity feed, trigger information is displayed in a user-friendly format:

- **KPI-triggered**: "KPI: Monthly Revenue"
- **Agent-triggered**: "Agent: Marketing Optimization Agent"  
- **Manual**: "Manual"

### Frontend Integration

#### JavaScript/TypeScript Example
```javascript
// Store tenant and user context
const currentTenant = 789;
const currentUser = { id: 123, name: "John Doe" };

// Create action item
const createActionItem = async (data) => {
  const response = await fetch('http://localhost:8000/action_items/create', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      tenant_id: currentTenant,
      created_by: currentUser.id,
      created_by_name: currentUser.name,
      ...data
    })
  });
  return response.json();
};

// Get action items
const getActionItems = async (page = 1) => {
  const response = await fetch('http://localhost:8000/action_items/list', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      tenant_id: currentTenant,
      page,
      page_size: 10
    })
  });
  return response.json();
};
```

#### Angular HTTP Client Example
```typescript
import { HttpClient } from '@angular/common/http';

export class ActionItemsService {
  constructor(
    private http: HttpClient,
    private tenantId: number,
    private userId: number,
    private userName: string
  ) {}

  createActionItem(data: any) {
    return this.http.post('/action_items/create', {
      tenant_id: this.tenantId,
      created_by: this.userId,
      created_by_name: this.userName,
      ...data
    });
  }
  
  getActionItems(filters: any) {
    return this.http.post('/action_items/list', {
      tenant_id: this.tenantId,
      ...filters
    });
  }
}
```

### Important Notes

✅ **No authentication required** - All endpoints are open
✅ **tenant_id in request body** - For all POST/PUT operations
✅ **User context required** - Frontend must pass user info
✅ **Clean URLs** - No query parameters for most operations
✅ **RESTful design** - All data in request body

---

## Attachments Handling

### Overview
Attachments can be handled in **two ways**:

#### Option 1: Direct File Upload (Recommended)
Use the dedicated file upload endpoints that handle both file upload to S3 and action item creation in a single request:
- `POST /action_items/create-with-files` - Create action item with file attachments
- `PUT /action_items/update-with-files/{action_item_id}` - Update action item with file attachments

#### Option 2: Two-Step Process
1. **Upload files to S3 bucket** (separate file upload endpoint)
2. **Include S3 URLs in action items** (as array of strings in regular create/update endpoints)

The backend handles S3 file uploads internally when using the `-with-files` endpoints.

### Attachment Workflow

#### Option 1: Direct File Upload (Single Request)
```
┌─────────────┐
│   Frontend  │
│  (Select     │
│   Files)    │
└──────┬──────┘
       │ 1. Send Files + Form Data (multipart/form-data)
       ↓
┌─────────────────────┐
│ Action Items API    │
│ create-with-files   │
│ - Upload to S3      │
│ - Create Action Item│
└──────┬──────────────┘
       │ 2. Return Action Item with S3 URLs
       ↓
┌─────────────┐
│   Frontend  │
│  (Display)  │
└─────────────┘
```

#### Option 2: Two-Step Process (Separate Upload)
```
┌─────────────┐
│   Frontend  │
│  (Select    │
│   Files)    │
└──────┬──────┘
       │ 1. Upload Files
       ↓
┌─────────────┐
│  File Upload│
│  Endpoint   │
│  (S3 Bucket)│
└──────┬──────┘
       │ 2. Return S3 URLs
       ↓
┌─────────────┐
│   Frontend  │
│  (Store URLs)│
└──────┬──────┘
       │ 3. Create Action Item with URLs
       ↓
┌─────────────┐
│ Action Items│
│     API     │
└─────────────┘
```

### Attachment Format

**Type**: `Array of strings` (S3 URLs)
**Content**: S3 bucket URLs pointing to uploaded files
**Optional**: Yes
**Max Files**: Recommended limit: 10 files per action item

### Expected Format - S3 URLs

```json
{
  "attachments": [
    "https://your-bucket.s3.amazonaws.com/tenant_789/action_items/document1.pdf",
    "https://your-bucket.s3.region.amazonaws.com/tenant_789/action_items/screenshot.png",
    "https://your-bucket.s3.amazonaws.com/tenant_789/action_items/report.xlsx"
  ]
}
```

### Complete Implementation Flow

#### Step 1: Upload Files to S3

**Endpoint**: `POST /files/upload` (You need to create this endpoint)

**Request**:
```bash
curl -X POST "http://localhost:8000/files/upload" \
  -F "tenant_id=789" \
  -F "file=@/path/to/document.pdf" \
  -F "file=@/path/to/screenshot.png"
```

**Expected Response**:
```json
{
  "status": true,
  "message": "Files uploaded successfully",
  "data": {
    "uploaded_files": [
      {
        "filename": "document.pdf",
        "s3_url": "https://your-bucket.s3.amazonaws.com/tenant_789/action_items/20240115_document.pdf",
        "file_size": 245760,
        "content_type": "application/pdf"
      },
      {
        "filename": "screenshot.png",
        "s3_url": "https://your-bucket.s3.amazonaws.com/tenant_789/action_items/20240115_screenshot.png",
        "file_size": 156234,
        "content_type": "image/png"
      }
    ]
  }
}
```

#### Step 2: Create Action Item with S3 URLs

**Request**:
```bash
POST /action_items/create
Content-Type: application/json

{
  "tenant_id": 789,
  "created_by": 123,
  "created_by_name": "John Doe",
  "title": "Review Documents",
  "description": "Please review the attached documents",
  "priority": "High",
  "trigger_source": "Manual",
  "assigned_to": {
    "type": "User",
    "id": 124,
    "name": "Jane Smith"
  },
  "attachments": [
    "https://your-bucket.s3.amazonaws.com/tenant_789/action_items/20240115_document.pdf",
    "https://your-bucket.s3.amazonaws.com/tenant_789/action_items/20240115_screenshot.png"
  ]
}
```

### S3 Upload Workflow - Complete Example

#### Step 1: Upload Files to S3 Bucket

**Frontend Code**:
```javascript
// Upload files to S3
const uploadFilesToS3 = async (tenantId, files) => {
  const formData = new FormData();
  formData.append('tenant_id', tenantId);
  
  // Add multiple files
  files.forEach(file => {
    formData.append('files', file);
  });
  
  const response = await fetch('/files/upload-to-s3', {
    method: 'POST',
    body: formData  // multipart/form-data
  });
  
  const result = await response.json();
  
  if (result.status) {
    // Returns array of S3 URLs
    return result.data.uploaded_files.map(f => f.s3_url);
  }
  
  throw new Error('File upload failed');
};
```

**Expected S3 Upload Response**:
```json
{
  "status": true,
  "message": "Files uploaded to S3 successfully",
  "data": {
    "uploaded_files": [
      {
        "filename": "quarterly-report.pdf",
        "s3_url": "https://commandwall-bucket.s3.us-east-1.amazonaws.com/tenant_789/action_items/2024/01/15/quarterly-report.pdf",
        "file_size": 245760,
        "content_type": "application/pdf",
        "uploaded_at": "2024-01-15T09:30:00.000Z"
      },
      {
        "filename": "revenue-chart.png",
        "s3_url": "https://commandwall-bucket.s3.us-east-1.amazonaws.com/tenant_789/action_items/2024/01/15/revenue-chart.png",
        "file_size": 156234,
        "content_type": "image/png",
        "uploaded_at": "2024-01-15T09:30:00.000Z"
      }
    ]
  }
}
```

#### Step 2: Create Action Item with S3 URLs

**Frontend Code**:
```javascript
const createActionItemWithFiles = async (actionItemData, selectedFiles) => {
  // 1. Upload files to S3 first
  const s3Urls = selectedFiles.length > 0 
    ? await uploadFilesToS3(actionItemData.tenant_id, selectedFiles) 
    : [];
  
  // 2. Create action item with S3 URLs
  const response = await fetch('/action_items/create', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      tenant_id: actionItemData.tenant_id,
      created_by: actionItemData.created_by,
      created_by_name: actionItemData.created_by_name,
      title: actionItemData.title,
      description: actionItemData.description,
      priority: actionItemData.priority,
      trigger_source: actionItemData.trigger_source,
      assigned_to: actionItemData.assigned_to,
      attachments: s3Urls,  // Array of S3 URLs
      tags: actionItemData.tags
    })
  });
  
  return response.json();
};

// Usage
const files = [file1, file2, file3];  // From file input
const actionItem = {
  tenant_id: 789,
  created_by: 123,
  created_by_name: "John Doe",
  title: "Review Financial Report",
  description: "Please review attached documents",
  priority: "High",
  trigger_source: "Manual",
  assigned_to: { type: "User", id: 124, name: "Jane" },
  tags: ["financial"]
};

const result = await createActionItemWithFiles(actionItem, files);
```

### Complete React/Angular Examples

#### React Hook Example
```typescript
import { useState } from 'react';

const useActionItems = () => {
  const [uploading, setUploading] = useState(false);
  
  const createWithAttachments = async (data, files: File[]) => {
    setUploading(true);
    
    try {
      // Step 1: Upload files to S3
      let s3Urls = [];
      if (files && files.length > 0) {
        const formData = new FormData();
        formData.append('tenant_id', data.tenant_id);
        files.forEach(file => formData.append('files', file));
        
        const uploadResponse = await fetch('/files/upload-to-s3', {
          method: 'POST',
          body: formData
        });
        
        const uploadResult = await uploadResponse.json();
        s3Urls = uploadResult.data.uploaded_files.map(f => f.s3_url);
      }
      
      // Step 2: Create action item with S3 URLs
      const response = await fetch('/action_items/create', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          ...data,
          attachments: s3Urls
        })
      });
      
      return response.json();
    } finally {
      setUploading(false);
    }
  };
  
  return { createWithAttachments, uploading };
};
```

### Option 1: Direct File Upload Endpoints (Recommended)

These endpoints accept files directly and handle the S3 upload internally.

#### Create Action Item with Files

**Endpoint**: `POST /action_items/create-with-files`
**Content-Type**: `multipart/form-data`

**Form Fields**:
```
tenant_id: integer (required)
created_by: integer (required)
created_by_name: string (required)
title: string (required)
description: string (required)
priority: string (required) - "High", "Medium", or "Low"
trigger_source: string (required) - "KPI", "Agent", or "Manual"
assigned_to: string (required) - JSON object as string
trigger_source_id: string (optional) - ObjectId as string
due_date: string (optional) - ISO 8601 format
tags: string (optional) - JSON array as string
files: file[] (optional) - Multiple files
```

**Example Request (cURL)**:
```bash
curl -X POST "http://localhost:8000/action_items/create-with-files" \
  -F "tenant_id=789" \
  -F "created_by=123" \
  -F "created_by_name=John Doe" \
  -F "title=Fix Revenue KPI" \
  -F "description=Revenue dropped below threshold" \
  -F "priority=High" \
  -F "trigger_source=Manual" \
  -F 'assigned_to={"type":"User","id":124,"name":"Jane Smith"}' \
  -F "due_date=2025-10-25T10:00:00" \
  -F 'tags=["urgent","finance"]' \
  -F "files=@/path/to/document.pdf" \
  -F "files=@/path/to/screenshot.png"
```

**Example Request (JavaScript)**:
```javascript
const createActionItemWithFiles = async (data, files) => {
  const formData = new FormData();
  
  // Add form fields
  formData.append('tenant_id', data.tenant_id);
  formData.append('created_by', data.created_by);
  formData.append('created_by_name', data.created_by_name);
  formData.append('title', data.title);
  formData.append('description', data.description);
  formData.append('priority', data.priority);
  formData.append('trigger_source', data.trigger_source);
  formData.append('assigned_to', JSON.stringify(data.assigned_to));
  
  // Optional fields
  if (data.trigger_source_id) formData.append('trigger_source_id', data.trigger_source_id);
  if (data.due_date) formData.append('due_date', data.due_date);
  if (data.tags) formData.append('tags', JSON.stringify(data.tags));
  
  // Add files
  files.forEach(file => formData.append('files', file));
  
  const response = await fetch('/action_items/create-with-files', {
    method: 'POST',
    body: formData  // No Content-Type header needed, browser sets it automatically
  });
  
  return response.json();
};

// Usage
const files = document.querySelector('#fileInput').files;
const data = {
  tenant_id: 789,
  created_by: 123,
  created_by_name: "John Doe",
  title: "Fix Revenue KPI",
  description: "Revenue dropped below threshold",
  priority: "High",
  trigger_source: "Manual",
  assigned_to: { type: "User", id: 124, name: "Jane Smith" },
  due_date: "2025-10-25T10:00:00",
  tags: ["urgent", "finance"]
};

const result = await createActionItemWithFiles(data, Array.from(files));
```

**Response**:

```json
{
  "status": true,
  "message": "Action item created successfully with 2 attachment(s)",
  "data": {
    "_id": "507f1f77bcf86cd799439011",
    "tenant_id": 789,
    "title": "Fix Revenue KPI",
    "description": "Revenue dropped below threshold",
    "priority": "High",
    "status": "Open",
    "trigger_source": "Manual",
    "assigned_to": {
      "type": "User",
      "werdqqqqqq": 124,
      "name": "Jane Smith"
    },
    "created_by": 123,
    "created_by_name": "John Doe",
    "updated_by": 123,
    "updated_by_name": "John Doe",
    "action_item_id": "A-1",
    "attachments": [
      "https://commandwall-bucket.s3.amazonaws.com/789/action-items/20251021_120530_document.pdf",
      "https://commandwall-bucket.s3.amazonaws.com/789/action-items/20251021_120530_screenshot.png"
    ],
    "tags": [
      "urgent",
      "finance"
    ],
    "due_date": "2025-10-25T10:00:00",
    "created_at": "2025-10-21T12:05:30",
    "updated_at": "2025-10-21T12:05:30"
  }
}
```

#### Update Action Item with Files

**Endpoint**: `PUT /action_items/update-with-files/{action_item_id}`
**Content-Type**: `multipart/form-data`

**Form Fields**:
```
tenant_id: integer (required)
updated_by: integer (required)
updated_by_name: string (required)
title: string (optional)
description: string (optional)
priority: string (optional) - "High", "Medium", or "Low"
assigned_to: string (optional) - JSON object as string
due_date: string (optional) - ISO 8601 format
tags: string (optional) - JSON array as string
files: file[] (optional) - Multiple files
```

**Note**: New files are **appended** to existing attachments, not replaced.

**Example Request (cURL)**:
```bash
curl -X PUT "http://localhost:8000/action_items/update-with-files/507f1f77bcf86cd799439011" \
  -F "tenant_id=789" \
  -F "updated_by=123" \
  -F "updated_by_name=John Doe" \
  -F "priority=Medium" \
  -F "files=@/path/to/additional-doc.pdf"
```

**Example Request (JavaScript)**:
```javascript
const updateActionItemWithFiles = async (actionItemId, data, files) => {
  const formData = new FormData();
  
  // Required fields
  formData.append('tenant_id', data.tenant_id);
  formData.append('updated_by', data.updated_by);
  formData.append('updated_by_name', data.updated_by_name);
  
  // Optional update fields
  if (data.title) formData.append('title', data.title);
  if (data.description) formData.append('description', data.description);
  if (data.priority) formData.append('priority', data.priority);
  if (data.assigned_to) formData.append('assigned_to', JSON.stringify(data.assigned_to));
  if (data.due_date) formData.append('due_date', data.due_date);
  if (data.tags) formData.append('tags', JSON.stringify(data.tags));
  
  // Add files
  if (files && files.length > 0) {
    files.forEach(file => formData.append('files', file));
  }
  
  const response = await fetch(`/action_items/update-with-files/${actionItemId}`, {
    method: 'PUT',
    body: formData
  });
  
  return response.json();
};

// Usage - Update priority and add a new attachment
const result = await updateActionItemWithFiles(
  '507f1f77bcf86cd799439011',
  {
    tenant_id: 789,
    updated_by: 123,
    updated_by_name: "John Doe",
    priority: "Medium"
  },
  [newFile]
);
```

**Response**:

```json
{
  "status": true,
  "message": "Action item updated successfully with 1 new attachment(s)",
  "data": {
    "_id": "507f1f77bcf86cd799439011",
    "tenant_id": 789,
    "title": "Fix Revenue KPI",
    "description": "Revenue dropped below threshold",
    "priority": "Medium",
    "status": "Open",
    "trigger_source": "Manual",
    "assigned_to": {
      "type": "User",
      "werdqqqqqq": 124,
      "name": "Jane Smith"
    },
    "created_by": 123,
    "created_by_name": "John Doe",
    "updated_by": 123,
    "updated_by_name": "John Doe",
    "action_item_id": "A-1",
    "attachments": [
      "https://commandwall-bucket.s3.amazonaws.com/789/action-items/20251021_120530_document.pdf",
      "https://commandwall-bucket.s3.amazonaws.com/789/action-items/20251021_120530_screenshot.png",
      "https://commandwall-bucket.s3.amazonaws.com/789/action-items/20251021_143022_additional-doc.pdf"
    ],
    "tags": [
      "urgent",
      "finance"
    ],
    "due_date": "2025-10-25T10:00:00",
    "created_at": "2025-10-21T12:05:30",
    "updated_at": "2025-10-21T14:30:22"
  }
}
```

#### Angular Service Example
```typescript
import { Injectable } from '@angular/core';
import { HttpClient } from '@angular/common/http';
import { Observable, switchMap, of } from 'rxjs';

@Injectable({ providedIn: 'root' })
export class ActionItemsService {
  constructor(private http: HttpClient) {}
  
  uploadFilesToS3(tenantId: number, files: File[]): Observable<string[]> {
    const formData = new FormData();
    formData.append('tenant_id', tenantId.toString());
    files.forEach(file => formData.append('files', file));
    
    return this.http.post<any>('/files/upload-to-s3', formData).pipe(
      map(result => result.data.uploaded_files.map(f => f.s3_url))
    );
  }
  
  createActionItemWithAttachments(data: any, files: File[]): Observable<any> {
    if (files && files.length > 0) {
      // Upload files first, then create action item
      return this.uploadFilesToS3(data.tenant_id, files).pipe(
        switchMap(s3Urls => {
          return this.http.post('/action_items/create', {
            ...data,
            attachments: s3Urls
          });
        })
      );
    } else {
      // No files, create action item directly
      return this.http.post('/action_items/create', data);
    }
  }
}
```

### Attachments Field Format

**In Request Body**:
```json
{
  "attachments": [
    "https://bucket.s3.region.amazonaws.com/path/file1.pdf",
    "https://bucket.s3.region.amazonaws.com/path/file2.png"
  ]
}
```

**Field Specification**:
- **Type**: `array` of `string`
- **Required**: No (optional field)
- **Default**: `null` or `[]`
- **Content**: S3 URLs only (after upload)
- **Max Items**: Recommended 10 files
- **Each URL**: Valid HTTPS URL to S3 bucket

### S3 URL Structure

**Recommended S3 Path Pattern**:
```
https://{bucket-name}.s3.{region}.amazonaws.com/{tenant_id}/action-items/{year}/{month}/{day}/{filename}
```

**Example**:
```
https://commandwall-files.s3.us-east-1.amazonaws.com/789/action-items/2024/01/15/revenue-report.pdf
```

**Benefits**:
- ✅ Tenant isolation (separate folder per tenant)
- ✅ Organized by date
- ✅ Easy to manage and backup
- ✅ Can set S3 lifecycle policies per folder

### File Upload Endpoint (To Be Created)

**Endpoint**: `POST /files/upload-to-s3`

**Request** (multipart/form-data):
```bash
curl -X POST "http://localhost:8000/files/upload-to-s3" \
  -F "tenant_id=789" \
  -F "files=@/path/to/document.pdf" \
  -F "files=@/path/to/image.png" \
  -F "files=@/path/to/spreadsheet.xlsx"
```

**Response**:
```json
{
  "status": true,
  "message": "3 files uploaded to S3 successfully",
  "data": {
    "uploaded_files": [
      {
        "filename": "document.pdf",
        "original_name": "document.pdf",
        "s3_url": "https://commandwall-files.s3.us-east-1.amazonaws.com/789/action-items/2024/01/15/document.pdf",
        "s3_key": "789/action-items/2024/01/15/document.pdf",
        "file_size": 245760,
        "content_type": "application/pdf",
        "uploaded_at": "2024-01-15T09:30:00.000Z"
      },
      {
        "filename": "image.png",
        "original_name": "image.png",
        "s3_url": "https://commandwall-files.s3.us-east-1.amazonaws.com/789/action-items/2024/01/15/image.png",
        "s3_key": "789/action-items/2024/01/15/image.png",
        "file_size": 156234,
        "content_type": "image/png",
        "uploaded_at": "2024-01-15T09:30:05.000Z"
      },
      {
        "filename": "spreadsheet.xlsx",
        "original_name": "spreadsheet.xlsx",
        "s3_url": "https://commandwall-files.s3.us-east-1.amazonaws.com/789/action-items/2024/01/15/spreadsheet.xlsx",
        "s3_key": "789/action-items/2024/01/15/spreadsheet.xlsx",
        "file_size": 512000,
        "content_type": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        "uploaded_at": "2024-01-15T09:30:10.000Z"
      }
    ],
    "tenant_id": 789
  }
}
```

### Update Attachments

#### Add Attachments to Existing Action Item
```json
{
  "tenant_id": 789,
  "updated_by": 123,
  "updated_by_name": "John Doe",
  "attachments": [
    "https://bucket.s3.region.amazonaws.com/789/action-items/existing-file1.pdf",
    "https://bucket.s3.region.amazonaws.com/789/action-items/existing-file2.png",
    "https://bucket.s3.region.amazonaws.com/789/action-items/new-file3.pdf"
  ]
}
```

**Note**: The update replaces all attachments. To add new files:
1. Get current action item
2. Extract existing attachment URLs
3. Upload new files to S3
4. Combine old URLs + new S3 URLs
5. Update with combined array

#### Remove All Attachments
```json
{
  "tenant_id": 789,
  "updated_by": 123,
  "updated_by_name": "John Doe",
  "attachments": []
}
```

### Supported File Types & Size Limits

| File Type | Extensions | Max Size | S3 Content-Type |
|-----------|------------|----------|-----------------|
| **Documents** | .pdf, .doc, .docx, .txt | 10 MB | application/pdf, application/msword |
| **Spreadsheets** | .xls, .xlsx, .csv | 10 MB | application/vnd.ms-excel |
| **Images** | .jpg, .jpeg, .png, .gif | 5 MB | image/jpeg, image/png |
| **Presentations** | .ppt, .pptx | 20 MB | application/vnd.ms-powerpoint |
| **Archives** | .zip, .rar | 50 MB | application/zip |

### Complete Frontend Flow Example

```javascript
// Complete implementation with error handling
const createActionItemWithFiles = async (formData, fileList) => {
  try {
    let attachmentUrls = [];
    
    // Step 1: Upload files to S3 if any
    if (fileList && fileList.length > 0) {
      console.log(`Uploading ${fileList.length} files to S3...`);
      
      const uploadFormData = new FormData();
      uploadFormData.append('tenant_id', formData.tenant_id);
      
      Array.from(fileList).forEach(file => {
        uploadFormData.append('files', file);
      });
      
      const uploadResponse = await fetch('/files/upload-to-s3', {
        method: 'POST',
        body: uploadFormData
      });
      
      const uploadResult = await uploadResponse.json();
      
      if (!uploadResult.status) {
        throw new Error('File upload failed: ' + uploadResult.message);
      }
      
      // Extract S3 URLs
      attachmentUrls = uploadResult.data.uploaded_files.map(f => f.s3_url);
      console.log('Files uploaded to S3:', attachmentUrls);
    }
    
    // Step 2: Create action item with S3 URLs
    console.log('Creating action item with attachments...');
    
    const actionItemResponse = await fetch('/action_items/create', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        tenant_id: formData.tenant_id,
        created_by: formData.created_by,
        created_by_name: formData.created_by_name,
        title: formData.title,
        description: formData.description,
        priority: formData.priority,
        trigger_source: formData.trigger_source,
        assigned_to: formData.assigned_to,
        attachments: attachmentUrls,  // S3 URLs
        tags: formData.tags,
        due_date: formData.due_date
      })
    });
    
    const actionItemResult = await actionItemResponse.json();
    
    if (!actionItemResult.status) {
      throw new Error('Action item creation failed: ' + actionItemResult.message);
    }
    
    console.log('Action item created successfully with attachments');
    return actionItemResult.data;
    
  } catch (error) {
    console.error('Error:', error);
    throw error;
  }
};

// Usage
const fileInput = document.querySelector('#file-input');
const files = fileInput.files;

const actionItem = {
  tenant_id: 789,
  created_by: 123,
  created_by_name: "John Doe",
  title: "Review Q4 Report",
  description: "Please review the attached financial reports",
  priority: "High",
  trigger_source: "Manual",
  assigned_to: { type: "User", id: 124, name: "Jane Smith" },
  tags: ["financial", "q4"]
};

const result = await createActionItemWithFiles(actionItem, files);
```

### Attachments in Create/Update Requests

#### Create with Attachments

```json
{
  "tenant_id": 789,
  "created_by": 456,
  "created_by_name": "Jane Doe",
  "title": "Review Quarterly Report",
  "description": "Please review the attached Q4 financial report",
  "priority": "High",
  "due_date": "2024-02-15T17:00:00Z",
  "trigger_source": "Manual",
  "assigned_to": {
    "type": "User",
    "werdqqqqqq": 123,
    "name": "John Smith"
  },
  "attachments": [
    "https://bucket.s3.region.amazonaws.com/789/action-items/2024/01/15/q4-report.pdf",
    "https://bucket.s3.region.amazonaws.com/789/action-items/2024/01/15/financial-summary.xlsx"
  ],
  "tags": [
    "quarterly-review",
    "financial"
  ]
}
```

#### Update with New Attachments
```json
{
  "tenant_id": 789,
  "updated_by": 123,
  "updated_by_name": "John Doe",
  "attachments": [
    "https://bucket.s3.region.amazonaws.com/789/action-items/2024/01/15/old-file.pdf",
    "https://bucket.s3.region.amazonaws.com/789/action-items/2024/01/16/new-file.pdf"
  ]
}
```

**Note**: Updating attachments replaces the entire array. To append, fetch current attachments first and merge with new ones.

### Security & Best Practices

#### S3 Security
1. **Presigned URLs**: Use presigned URLs for temporary access
2. **Private Buckets**: Keep S3 bucket private, not public
3. **Access Control**: Implement IAM roles for S3 access
4. **Encryption**: Enable S3 server-side encryption
5. **Versioning**: Enable S3 versioning for file recovery

#### File Validation
1. **File Type**: Validate file extensions and MIME types
2. **File Size**: Enforce maximum file size limits
3. **Virus Scan**: Scan files for malware before S3 upload
4. **Tenant Isolation**: Store in tenant-specific S3 prefixes

#### Example S3 Configuration
```javascript
// S3 Upload Configuration
const S3_CONFIG = {
  bucket: 'commandwall-files',
  region: 'us-east-1',
  maxFileSize: 10 * 1024 * 1024, // 10 MB
  allowedTypes: [
    'application/pdf',
    'image/png',
    'image/jpeg',
    'application/vnd.ms-excel',
    'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
  ],
  pathPattern: '{tenant_id}/action-items/{year}/{month}/{day}/{filename}'
};
```

---

## User Roles & Endpoint Access

### Role-Based Access Control

The Action Items API supports different user roles with varying levels of access:

#### 1. **Executive/Leadership Users**
**Access Level**: Full organizational visibility
**Endpoints Available**:
- ✅ `GET /action_items/` - View all action items across organization
- ✅ `GET /action_items/summary/` - Organization-wide dashboard summary
- ✅ `GET /action_items/{action_item_id}` - View any action item details
- ✅ `POST /action_items/` - Create action items
- ✅ `PUT /action_items/{action_item_id}` - Update any action item
- ✅ `PUT /action_items/{action_item_id}/status` - Update status of any item
- ✅ `POST /action_items/{action_item_id}/comments` - Add comments to any item
- ✅ `DELETE /action_items/{action_item_id}` - Delete any action item
- ❌ `GET /action_items/my-actions/` - Not typically used (see all items)

**Use Cases**:
- Monitor organizational performance through action items
- Track critical issues and their resolution
- Oversee department-level action items
- Create strategic action items for departments

#### 2. **Department Managers**
**Access Level**: Department-scoped visibility
**Endpoints Available**:
- ✅ `GET /action_items/` - View action items in their department
- ✅ `GET /action_items/summary/` - Department-level summary
- ✅ `GET /action_items/{action_item_id}` - View department action items
- ✅ `POST /action_items/` - Create action items for department
- ✅ `PUT /action_items/{action_item_id}` - Update department action items
- ✅ `PUT /action_items/{action_item_id}/status` - Update department item status
- ✅ `POST /action_items/{action_item_id}/comments` - Add comments
- ✅ `DELETE /action_items/{action_item_id}` - Delete department items
- ✅ `GET /action_items/my-actions/` - View their personal action items

**Use Cases**:
- Manage department-level action items
- Assign tasks to team members
- Track team performance
- Escalate issues to leadership

#### 3. **Team Leads/Supervisors**
**Access Level**: Team-scoped visibility
**Endpoints Available**:
- ✅ `GET /action_items/` - View team action items
- ✅ `GET /action_items/summary/` - Team-level summary
- ✅ `GET /action_items/{action_item_id}` - View team action items
- ✅ `POST /action_items/` - Create action items for team
- ✅ `PUT /action_items/{action_item_id}` - Update team action items
- ✅ `PUT /action_items/{action_item_id}/status` - Update team item status
- ✅ `POST /action_items/{action_item_id}/comments` - Add comments
- ✅ `DELETE /action_items/{action_item_id}` - Delete team items
- ✅ `GET /action_items/my-actions/` - View their personal action items

**Use Cases**:
- Manage team workload
- Assign tasks to team members
- Track individual and team progress
- Coordinate with other teams

#### 4. **Individual Contributors**
**Access Level**: Personal and assigned action items
**Endpoints Available**:
- ❌ `GET /action_items/` - Limited to assigned items only
- ❌ `GET /action_items/summary/` - Personal summary only
- ✅ `GET /action_items/{action_item_id}` - View assigned action items
- ✅ `POST /action_items/` - Create personal action items
- ✅ `PUT /action_items/{action_item_id}` - Update assigned items
- ✅ `PUT /action_items/{action_item_id}/status` - Update status of assigned items
- ✅ `POST /action_items/{action_item_id}/comments` - Add comments to assigned items
- ❌ `DELETE /action_items/{action_item_id}` - Cannot delete assigned items
- ✅ `GET /action_items/my-actions/` - View their personal action items

**Use Cases**:
- Track personal tasks and responsibilities
- Update progress on assigned action items
- Create personal action items for self-improvement
- Collaborate through comments

#### 5. **KPI Analysts/Data Scientists**
**Access Level**: KPI-related action items
**Endpoints Available**:
- ✅ `GET /action_items/` - View KPI-related action items
- ✅ `GET /action_items/summary/` - KPI-focused summary
- ✅ `GET /action_items/{action_item_id}` - View KPI action items
- ✅ `POST /action_items/` - Create KPI-related action items
- ✅ `PUT /action_items/{action_item_id}` - Update KPI action items
- ✅ `PUT /action_items/{action_item_id}/status` - Update KPI item status
- ✅ `POST /action_items/{action_item_id}/comments` - Add technical comments
- ✅ `DELETE /action_items/{action_item_id}` - Delete KPI items
- ✅ `GET /action_items/my-actions/` - View their KPI-related items

**Use Cases**:
- Create action items from KPI analysis
- Track data quality issues
- Monitor KPI improvement initiatives
- Document analytical findings

#### 6. **System Administrators**
**Access Level**: Full system access
**Endpoints Available**:
- ✅ All endpoints with full access
- ✅ Cross-tenant visibility (if configured)
- ✅ System-level action items management

**Use Cases**:
- System maintenance action items
- Cross-tenant issue resolution
- Platform monitoring and alerts

### Assignment Types & Permissions

#### User Assignment

```json
{
  "type": "User",
  "werdqqqqqq": 123,
  "name": "John Smith"
}
```
- **Who can assign**: Managers, Team Leads, Executives
- **Who can be assigned**: Any user in the organization
- **Visibility**: Assigned user + their manager + executives

#### Role Assignment

```json
{
  "type": "Role",
  "werdqqqqqq": "customer_success_manager",
  "name": "Customer Success Manager"
}
```
- **Who can assign**: Executives, Department Managers
- **Who can be assigned**: Users with the specified role
- **Visibility**: All users with that role + their managers + executives

#### Department Assignment

```json
{
  "type": "Department",
  "werdqqqqqq": "sales",
  "name": "Sales Department"
}
```
- **Who can assign**: Executives, Department Managers
- **Who can be assigned**: All users in the department
- **Visibility**: Department members + department manager + executives

### Priority Levels & Business Impact

#### High Priority
- **Criteria**: Critical business impact, SLA violations, revenue impact
- **Response Time**: 24 hours
- **Escalation**: Immediate notification to management
- **Examples**: 
  - Revenue KPI dropping below threshold
  - Customer satisfaction critical issues
  - System outages affecting operations

#### Medium Priority
- **Criteria**: Important but not critical, process improvements
- **Response Time**: 3-5 business days
- **Escalation**: Weekly management review
- **Examples**:
  - Process optimization opportunities
  - Training needs identification
  - Performance improvement initiatives

#### Low Priority
- **Criteria**: Nice-to-have improvements, long-term initiatives
- **Response Time**: 1-2 weeks
- **Escalation**: Monthly review
- **Examples**:
  - Documentation updates
  - Tool evaluations
  - Future planning items

### Status Workflow & Business Rules

#### Status Transitions
```
Open → In Progress → Completed → Closed
  ↓         ↓           ↓
  └─────────┴───────────┘
    (Can revert to Open if needed)
```

#### Business Rules by Status

**Open Status**:
- Newly created action items
- Awaiting assignment or acceptance
- Can be updated, reassigned, or deleted
- Visible to assignee and creator

**In Progress Status**:
- Work has started on the action item
- Regular updates expected
- Comments should be added for progress tracking
- Cannot be deleted (only closed)

**Completed Status**:
- Work is finished
- Requires verification/approval
- Automatically sets completion timestamp
- Can be reopened if issues found

**Closed Status**:
- Action item is fully resolved
- No further work required
- Sets closure timestamp
- Cannot be reopened (create new item if needed)

### Integration Points

#### KPI Integration
- **Automatic Creation**: When KPI status changes from Green to Yellow/Red
- **Trigger Fields**: `trigger_source: "KPI"`, `trigger_source_id: <kpi_id>`
- **Default Assignment**: Based on KPI ownership or department
- **Priority Mapping**: 
  - Red KPI → High Priority
  - Yellow KPI → Medium Priority

#### Agent Integration
- **Automatic Creation**: When AI agents recommend actions
- **Trigger Fields**: `trigger_source: "Agent"`, `trigger_source_id: <agent_id>`
- **Smart Assignment**: Based on agent configuration and context
- **Priority Mapping**: Based on agent confidence and impact assessment

#### Notification Integration
- **Creation Notifications**: Email/SMS to assignee
- **Status Change Notifications**: Email to stakeholders
- **Due Date Reminders**: Daily notifications for overdue items
- **Escalation Notifications**: Management alerts for high-priority items

## Data Models

### Enums

#### ActionItemPriority
```json
{
  "HIGH": "High",
  "MEDIUM": "Medium", 
  "LOW": "Low"
}
```

#### ActionItemStatus
```json
{
  "OPEN": "Open",
  "IN_PROGRESS": "In Progress",
  "COMPLETED": "Completed",
  "CLOSED": "Closed"
}
```

#### TriggerSource
```json
{
  "KPI": "KPI",
  "AGENT": "Agent",
  "MANUAL": "Manual"
}
```

#### AssignmentType
```json
{
  "USER": "User",
  "ROLE": "Role",
  "DEPARTMENT": "Department"
}
```

### Core Models

#### Assignment

```json
{
  "type": "User|Role|Department",
  "werdqqqqqq": "int|string",
  "name": "string"
}
```

#### ActionItem

```json
{
  "werdqqqqqq": "ObjectId",
  "title": "string",
  "description": "string",
  "priority": "High|Medium|Low",
  "status": "Open|In Progress|Completed|Closed",
  "due_date": "datetime|null",
  "trigger_source": "KPI|Agent|Manual",
  "trigger_source_id": "ObjectId|null",
  "assigned_to": {
    "type": "User|Role|Department",
    "werdqqqqqq": "int|string",
    "name": "string"
  },
  "created_by": "int",
  "created_by_name": "string|null",
  "tenant_id": "int",
  "created_at": "datetime",
  "updated_at": "datetime",
  "completed_at": "datetime|null",
  "closed_at": "datetime|null",
  "attachments": [
    "string"
  ]
  |
  null,
  "tags": [
    "string"
  ]
  |
  null
}
```

#### ActionItemHistory

```json
{
  "werdqqqqqq": "ObjectId",
  "action_item_id": "ObjectId",
  "status_change": "string|null",
  "comment": "string|null",
  "changed_by": "int",
  "changed_by_name": "string|null",
  "timestamp": "datetime",
  "field_changes": "object|null"
}
```

---

## API Endpoints

### 1. Create Action Item

**Endpoint**: `POST /action_items/create`

**Description**: Create a new action item

**Request Body**:

```json
{
  "tenant_id": 789,
  "created_by": 456,
  "created_by_name": "Jane Doe",
  "title": "Fix KPI Alert: Revenue Drop",
  "description": "Revenue has dropped by 15% this month. Need to investigate and implement corrective measures.",
  "priority": "High",
  "due_date": "2024-02-15T10:00:00Z",
  "trigger_source": "KPI",
  "trigger_source_id": "507f1f77bcf86cd799439011",
  "assigned_to": {
    "type": "User",
    "werdqqqqqq": 123,
    "name": "John Smith"
  },
  "tags": [
    "revenue",
    "urgent",
    "kpi-alert"
  ]
}
```

**Response** (201 Created):

```json
{
  "status": true,
  "message": "Action item created successfully",
  "data": {
    "werdqqqqqq": "507f1f77bcf86cd799439012",
    "title": "Fix KPI Alert: Revenue Drop",
    "description": "Revenue has dropped by 15% this month. Need to investigate and implement corrective measures.",
    "priority": "High",
    "status": "Open",
    "due_date": "2024-02-15T10:00:00Z",
    "trigger_source": "KPI",
    "trigger_source_id": "507f1f77bcf86cd799439011",
    "assigned_to": {
      "type": "User",
      "werdqqqqqq": 123,
      "name": "John Smith"
    },
    "created_by": 456,
    "created_by_name": "Jane Doe",
    "tenant_id": 789,
    "created_at": "2024-01-15T09:30:00Z",
    "updated_at": "2024-01-15T09:30:00Z",
    "completed_at": null,
    "closed_at": null,
    "attachments": null,
    "tags": [
      "revenue",
      "urgent",
      "kpi-alert"
    ]
  }
}
```

### 2. Get Action Item by ID

**Endpoint**: `POST /action_items/get-item`

**Description**: Get a single action item with its complete history, recent activities, and audit logs

**Request Body**:
```json
{
  "tenant_id": 789,
  "action_item_id": "507f1f77bcf86cd799439012"
}
```

**Response** (200 OK):

```json
{
  "status": true,
  "message": "Action item retrieved successfully",
  "data": {
    "action_item": {
      "werdqqqqqq": "507f1f77bcf86cd799439012",
      "title": "Fix KPI Alert: Revenue Drop",
      "description": "Revenue has dropped by 15% this month. Need to investigate and implement corrective measures.",
      "priority": "High",
      "status": "In Progress",
      "due_date": "2024-02-15T10:00:00Z",
      "trigger_source": "KPI",
      "trigger_source_id": "507f1f77bcf86cd799439011",
      "assigned_to": {
        "type": "User",
        "werdqqqqqq": 123,
        "name": "John Smith"
      },
      "created_by": 456,
      "created_by_name": "Jane Doe",
      "tenant_id": 789,
      "created_at": "2024-01-15T09:30:00Z",
      "updated_at": "2024-01-16T14:20:00Z",
      "completed_at": null,
      "closed_at": null,
      "attachments": null,
      "tags": [
        "revenue",
        "urgent",
        "kpi-alert"
      ]
    },
    "history": [
      {
        "werdqqqqqq": "507f1f77bcf86cd799439013",
        "action_item_id": "507f1f77bcf86cd799439012",
        "status_change": "Created -> Open",
        "comment": "Action item created",
        "changed_by": 456,
        "changed_by_name": "Jane Doe",
        "timestamp": "2024-01-15T09:30:00Z",
        "field_changes": null
      },
      {
        "werdqqqqqq": "507f1f77bcf86cd799439014",
        "action_item_id": "507f1f77bcf86cd799439012",
        "status_change": "Open -> In Progress",
        "comment": "Started working on the issue",
        "changed_by": 123,
        "changed_by_name": "John Smith",
        "timestamp": "2024-01-16T14:20:00Z",
        "field_changes": {
          "status": {
            "old": "Open",
            "new": "In Progress"
          }
        }
      }
    ],
    "recent_activities": [
      {
        "werdqqqqqq": "507f1f77bcf86cd799439014",
        "action_type": "updated",
        "action_description": "John Smith updated Priority, Status for action item A-1",
        "changed_by": "John Smith",
        "changed_by_email": "john.smith@company.com",
        "timestamp": "2024-01-16T14:20:00.000Z",
        "field_changes": [
          {
            "field_name": "status",
            "old_value": "Open",
            "new_value": "In Progress",
            "change_type": "updated",
            "display_name": "Status"
          }
        ],
        "metadata": null,
        "human_readable_id": "A-1"
      },
      {
        "werdqqqqqq": "507f1f77bcf86cd799439013",
        "action_type": "created",
        "action_description": "Jane Doe created action item A-1",
        "changed_by": "Jane Doe",
        "changed_by_email": "jane.doe@company.com",
        "timestamp": "2024-01-15T09:30:00.000Z",
        "field_changes": null,
        "metadata": null,
        "human_readable_id": "A-1"
      }
    ],
    "recent_audit_logs": [
      {
        "werdqqqqqq": "507f1f77bcf86cd799439015",
        "action_type": "UPDATE",
        "description": "Updated action item A-1: Fix KPI Alert: Revenue Drop",
        "performed_by": "John Smith",
        "performed_by_email": null,
        "timestamp": "2024-01-16T14:20:00.000Z",
        "affected_entity": "ActionItem",
        "changes": [
          {
            "field": "status",
            "previous_value": "Open",
            "new_value": "In Progress"
          }
        ]
      },
      {
        "werdqqqqqq": "507f1f77bcf86cd799439016",
        "action_type": "CREATE",
        "description": "Created action item A-1: Fix KPI Alert: Revenue Drop",
        "performed_by": "Jane Doe",
        "performed_by_email": null,
        "timestamp": "2024-01-15T09:30:00.000Z",
        "affected_entity": "ActionItem",
        "changes": [
          {
            "field": "title",
            "previous_value": null,
            "new_value": "Fix KPI Alert: Revenue Drop"
          }
        ]
      }
    ]
  }
}
```

**Note**: The response now includes:
- **history**: Complete history of all changes to the action item
- **recent_activities**: Last 10 activity items (comments, status changes, updates)
- **recent_audit_logs**: Last 10 audit log entries for system-level tracking

### 3. Get Action Items (Paginated)

**Endpoint**: `POST /action_items/list`

**Description**: Get action items with filtering and pagination

**Request Body**:
```json
{
  "tenant_id": 789,
  "page": 1,
  "page_size": 5,
  "status_filter": ["Open"],
  "priority_filter": ["High"],
  "assigned_to_type": "User"
}
```

**Response** (200 OK):

```json
{
  "status": true,
  "message": "Action items retrieved successfully",
  "data": {
    "records": [
      {
        "werdqqqqqq": "507f1f77bcf86cd799439012",
        "title": "Fix KPI Alert: Revenue Drop",
        "description": "Revenue has dropped by 15% this month.",
        "priority": "High",
        "status": "Open",
        "due_date": "2024-02-15T10:00:00Z",
        "trigger_source": "KPI",
        "trigger_source_id": "507f1f77bcf86cd799439011",
        "assigned_to": {
          "type": "User",
          "werdqqqqqq": 123,
          "name": "John Smith"
        },
        "created_by": 456,
        "created_by_name": "Jane Doe",
        "tenant_id": 789,
        "created_at": "2024-01-15T09:30:00Z",
        "updated_at": "2024-01-15T09:30:00Z",
        "completed_at": null,
        "closed_at": null,
        "attachments": null,
        "tags": [
          "revenue",
          "urgent",
          "kpi-alert"
        ]
      }
    ],
    "total_items": 1,
    "page": 1,
    "page_size": 5
  }
}
```

### 4. Get My Action Items

**Endpoint**: `POST /action_items/my-actions`

**Description**: Get action items assigned to a specific user

**Request Body**:
```json
{
  "tenant_id": 789,
  "user_id": 123,
  "page": 1,
  "page_size": 10,
  "status_filter": ["Open", "In Progress"]
}
```

**Response** (200 OK):

```json
{
  "status": true,
  "message": "My action items retrieved successfully",
  "data": {
    "records": [
      {
        "werdqqqqqq": "507f1f77bcf86cd799439012",
        "title": "Fix KPI Alert: Revenue Drop",
        "description": "Revenue has dropped by 15% this month.",
        "priority": "High",
        "status": "Open",
        "due_date": "2024-02-15T10:00:00Z",
        "trigger_source": "KPI",
        "trigger_source_id": "507f1f77bcf86cd799439011",
        "assigned_to": {
          "type": "User",
          "werdqqqqqq": 123,
          "name": "John Smith"
        },
        "created_by": 456,
        "created_by_name": "Jane Doe",
        "tenant_id": 789,
        "created_at": "2024-01-15T09:30:00Z",
        "updated_at": "2024-01-15T09:30:00Z",
        "completed_at": null,
        "closed_at": null,
        "attachments": null,
        "tags": [
          "revenue",
          "urgent",
          "kpi-alert"
        ]
      }
    ],
    "total_items": 1,
    "page": 1,
    "page_size": 10
  }
}
```

### 5. Get Action Items Summary

**Endpoint**: `POST /action_items/summary`

**Description**: Get action items summary for dashboard including last 10 activity items

**Request Body**:
```json
{
  "tenant_id": 789
}
```

**Response** (200 OK):

```json
{
  "status": true,
  "message": "Action items summary retrieved successfully",
  "data": {
    "total": 25,
    "open": 8,
    "in_progress": 12,
    "completed": 3,
    "closed": 2,
    "overdue": 3,
    "high_priority": 5,
    "medium_priority": 15,
    "low_priority": 5,
    "recent_activities": [
      {
        "werdqqqqqq": "507f1f77bcf86cd799439020",
        "action_type": "created",
        "action_description": "John Doe created action item A-1",
        "changed_by": "John Doe",
        "changed_by_email": "john.doe@company.com",
        "timestamp": "2025-10-21T14:30:22.000Z",
        "field_changes": [
          {
            "field_name": "title",
            "new_value": "Fix Revenue KPI",
            "change_type": "created",
            "display_name": "Title"
          },
          {
            "field_name": "priority",
            "new_value": "High",
            "change_type": "created",
            "display_name": "Priority"
          }
        ],
        "metadata": null,
        "human_readable_id": "A-1"
      },
      {
        "werdqqqqqq": "507f1f77bcf86cd799439021",
        "action_type": "updated",
        "action_description": "Jane Smith updated Priority, Status for action item A-1",
        "changed_by": "Jane Smith",
        "changed_by_email": "jane.smith@company.com",
        "timestamp": "2025-10-21T15:45:10.000Z",
        "field_changes": [
          {
            "field_name": "priority",
            "old_value": "High",
            "new_value": "Medium",
            "change_type": "updated",
            "display_name": "Priority"
          },
          {
            "field_name": "status",
            "old_value": "Open",
            "new_value": "In Progress",
            "change_type": "updated",
            "display_name": "Status"
          }
        ],
        "metadata": null,
        "human_readable_id": "A-1"
      },
      {
        "werdqqqqqq": "507f1f77bcf86cd799439022",
        "action_type": "commented",
        "action_description": "Jane Smith added a comment to action item A-1",
        "changed_by": "Jane Smith",
        "changed_by_email": "jane.smith@company.com",
        "timestamp": "2025-10-21T16:20:15.000Z",
        "field_changes": null,
        "metadata": {
          "comment": "Working on the revenue analysis. Will have results by EOD."
        },
        "human_readable_id": "A-1"
      },
      {
        "werdqqqqqq": "507f1f77bcf86cd799439023",
        "action_type": "created",
        "action_description": "Mike Johnson created action item A-2",
        "changed_by": "Mike Johnson",
        "changed_by_email": "mike.johnson@company.com",
        "timestamp": "2025-10-21T11:00:00.000Z",
        "field_changes": [
          {
            "field_name": "title",
            "new_value": "Customer Satisfaction Review",
            "change_type": "created",
            "display_name": "Title"
          }
        ],
        "metadata": null,
        "human_readable_id": "A-2"
      },
      {
        "werdqqqqqq": "507f1f77bcf86cd799439024",
        "action_type": "status_changed",
        "action_description": "Mike Johnson changed status to Open -> In Progress for action item A-2",
        "changed_by": "Mike Johnson",
        "changed_by_email": "mike.johnson@company.com",
        "timestamp": "2025-10-21T11:30:00.000Z",
        "field_changes": [
          {
            "field_name": "status",
            "old_value": "Open",
            "new_value": "In Progress",
            "change_type": "updated",
            "display_name": "Status"
          }
        ],
        "metadata": null,
        "human_readable_id": "A-2"
      }
    ]
  }
}
```

**Response Fields:**

| Field | Type | Description |
|-------|------|-------------|
| `total` | int | Total number of action items |
| `open` | int | Number of open action items |
| `in_progress` | int | Number of in-progress action items |
| `completed` | int | Number of completed action items |
| `closed` | int | Number of closed action items |
| `overdue` | int | Number of overdue action items |
| `high_priority` | int | Number of high-priority items |
| `medium_priority` | int | Number of medium-priority items |
| `low_priority` | int | Number of low-priority items |
| `recent_activities` | array | Last 10 activity items (optional) |
| `recent_audit_logs` | array | Last 10 audit logs (optional) |

**Recent Activities Object:**

| Field | Type | Description |
|-------|------|-------------|
| `id` | string | Activity history item ID |
| `action_type` | string | Type of action (created, updated, status_changed, commented, etc.) |
| `action_description` | string | Human-readable description of the action |
| `changed_by` | string | Name of the user who made the change |
| `changed_by_email` | string | Email of the user (optional) |
| `timestamp` | datetime | When the action occurred |
| `field_changes` | array | Detailed field changes (if applicable) |
| `metadata` | object | Additional metadata (comments, file info, etc.) |
| `human_readable_id` | string | Human-readable action item ID (e.g., "A-1") |

**Recent Activities Behavior:**
- Returns the last 10 activity items across all action items for the tenant
- Sorted by most recent first (descending timestamp)
- Includes activities from all action items (not limited to a single item)
- Provides quick overview of recent activity for the dashboard
- If no activities exist or history fetch fails, `recent_activities` will be `null`

**Recent Audit Logs Object:**

| Field | Type | Description |
|-------|------|-------------|
| `id` | string | Audit log ID |
| `action_type` | string | Type of action (CREATE, UPDATE, DELETE, etc.) |
| `description` | string | Description of the audit event |
| `performed_by` | string | Name of the user who performed the action |
| `performed_by_email` | string | Email of the user (optional) |
| `timestamp` | datetime | When the audit event occurred |
| `affected_entity` | string | Entity type (ActionItem, etc.) |
| `changes` | array | Detailed changes (field, previous_value, new_value) |

**Recent Audit Logs Behavior:**
- Returns the last 10 audit logs for action items
- Sorted by most recent first (descending timestamp)
- Includes system-level audit trails for compliance
- If no audit logs exist or fetch fails, `recent_audit_logs` will be `null`

### 6. Update Action Item

**Endpoint**: `PUT /action_items/update/{action_item_id}`

**Description**: Update an action item

**Path Parameters**:
- `action_item_id` (string): The human-readable ID of the action item (e.g., "A-1", "A-2")

**Request Body**:

```json
{
  "tenant_id": 789,
  "updated_by": 123,
  "updated_by_name": "John Doe",
  "title": "Fix KPI Alert: Revenue Drop - Updated",
  "description": "Revenue has dropped by 15% this month. Need to investigate and implement corrective measures. Added more context.",
  "priority": "Medium",
  "due_date": "2024-02-20T10:00:00Z",
  "assigned_to": {
    "type": "User",
    "werdqqqqqq": 124,
    "name": "Mike Johnson"
  },
  "tags": [
    "revenue",
    "updated",
    "kpi-alert"
  ]
}
```

**Response** (200 OK):

```json
{
  "status": true,
  "message": "Action item updated successfully",
  "data": {
    "werdqqqqqq": "507f1f77bcf86cd799439012",
    "title": "Fix KPI Alert: Revenue Drop - Updated",
    "description": "Revenue has dropped by 15% this month. Need to investigate and implement corrective measures. Added more context.",
    "priority": "Medium",
    "status": "Open",
    "due_date": "2024-02-20T10:00:00Z",
    "trigger_source": "KPI",
    "trigger_source_id": "507f1f77bcf86cd799439011",
    "assigned_to": {
      "type": "User",
      "werdqqqqqq": 124,
      "name": "Mike Johnson"
    },
    "created_by": 456,
    "created_by_name": "Jane Doe",
    "tenant_id": 789,
    "created_at": "2024-01-15T09:30:00Z",
    "updated_at": "2024-01-17T11:45:00Z",
    "completed_at": null,
    "closed_at": null,
    "attachments": null,
    "tags": [
      "revenue",
      "updated",
      "kpi-alert"
    ]
  }
}
```

### 7. Update Action Item Status

**Endpoint**: `PUT /action_items/update/{action_item_id}/status`

**Description**: Update action item status with history tracking

**Path Parameters**:
- `action_item_id` (string): The human-readable ID of the action item (e.g., "A-1", "A-2")

**Request Body**:
```json
{
  "tenant_id": 789,
  "updated_by": 124,
  "updated_by_name": "Mike Johnson",
  "status": "Completed",
  "comment": "Successfully implemented the corrective measures. Revenue is now back on track."
}
```

**Response** (200 OK):

```json
{
  "status": true,
  "message": "Action item status updated successfully",
  "data": {
    "werdqqqqqq": "507f1f77bcf86cd799439012",
    "title": "Fix KPI Alert: Revenue Drop - Updated",
    "description": "Revenue has dropped by 15% this month. Need to investigate and implement corrective measures. Added more context.",
    "priority": "Medium",
    "status": "Completed",
    "due_date": "2024-02-20T10:00:00Z",
    "trigger_source": "KPI",
    "trigger_source_id": "507f1f77bcf86cd799439011",
    "assigned_to": {
      "type": "User",
      "werdqqqqqq": 124,
      "name": "Mike Johnson"
    },
    "created_by": 456,
    "created_by_name": "Jane Doe",
    "tenant_id": 789,
    "created_at": "2024-01-15T09:30:00Z",
    "updated_at": "2024-01-18T16:30:00Z",
    "completed_at": "2024-01-18T16:30:00Z",
    "closed_at": null,
    "attachments": null,
    "tags": [
      "revenue",
      "updated",
      "kpi-alert"
    ]
  }
}
```

### 8. Add Action Item Comment

**Endpoint**: `POST /action_items/add-comment/{action_item_id}`

**Description**: Add a comment to an action item

**Path Parameters**:
- `action_item_id` (string): The human-readable ID of the action item (e.g., "A-1", "A-2")

**Request Body**:
```json
{
  "tenant_id": 789,
  "added_by": 124,
  "added_by_name": "Mike Johnson",
  "comment": "Found the root cause. The issue was with the payment processing system. Working on a fix now."
}
```

**Response** (201 Created):

```json
{
  "status": true,
  "message": "Comment added successfully",
  "data": {
    "werdqqqqqq": "507f1f77bcf86cd799439015",
    "action_item_object_id": "507f1f77bcf86cd799439012",
    "action_item_id": "A-1",
    "action_type": "commented",
    "status_change": null,
    "comment": "Found the root cause. The issue was with the payment processing system. Working on a fix now.",
    "changed_by": 124,
    "changed_by_name": "Mike Johnson",
    "changed_by_email": null,
    "timestamp": "2024-01-17T14:20:00Z",
    "field_changes": null,
    "metadata": null,
    "tenant_id": 789
  }
}
```

### 9. Delete Action Item

**Endpoint**: `POST /action_items/delete`

**Description**: Delete an action item and its history

**Request Body**:
```json
{
  "tenant_id": 789,
  "action_item_id": "507f1f77bcf86cd799439012",
  "deleted_by": 123,
  "deleted_by_name": "John Doe"
}
```

**Response** (200 OK):
```json
{
  "status": true,
  "message": "Action item deleted successfully",
  "data": null
}
```

---

## Error Responses

### 400 Bad Request
```json
{
  "status": false,
  "message": "Invalid request data",
  "data": null
}
```

### 401 Unauthorized
```json
{
  "status": false,
  "message": "Authentication failed",
  "data": null
}
```

### 404 Not Found
```json
{
  "status": false,
  "message": "Action item not found",
  "data": null
}
```

### 500 Internal Server Error
```json
{
  "status": false,
  "message": "Internal server error",
  "data": null
}
```

---

## Usage Examples

### Creating an Action Item from KPI Alert
```bash
curl -X POST "http://localhost:8000/action_items/create" \
  -H "Content-Type: application/json" \
  -d '{
    "tenant_id": 789,
    "created_by": 456,
    "created_by_name": "Jane Doe",
    "title": "KPI Alert: Customer Satisfaction Below Threshold",
    "description": "Customer satisfaction score dropped to 3.2/5, below our target of 4.0/5",
    "priority": "High",
    "due_date": "2024-02-10T17:00:00Z",
    "trigger_source": "KPI",
    "trigger_source_id": "507f1f77bcf86cd799439016",
    "assigned_to": {
      "type": "Role",
      "id": "customer_success_manager",
      "name": "Customer Success Manager"
    },
    "tags": ["customer-satisfaction", "kpi-alert", "urgent"]
  }'
```

### Getting Action Items with Filters
```bash
curl -X POST "http://localhost:8000/action_items/list" \
  -H "Content-Type: application/json" \
  -d '{
    "tenant_id": 789,
    "page": 1,
    "page_size": 10,
    "status_filter": ["Open", "In Progress"],
    "priority_filter": ["High"],
    "due_date_filter": "2024-02-15T10:00:00Z",
    "source_filter": [
      {
        "agent_id": "507f1f77bcf86cd799439011",
        "agent_name": "Marketing Optimization Agent"
      }
    ]
  }'
```

### Updating Action Item Status
```bash
curl -X PUT "http://localhost:8000/action_items/update/507f1f77bcf86cd799439012/status" \
  -H "Content-Type: application/json" \
  -d '{
    "tenant_id": 789,
    "updated_by": 123,
    "updated_by_name": "John Doe",
    "status": "In Progress",
    "comment": "Started investigation into the root cause"
  }'
```

### Adding a Comment
```bash
curl -X POST "http://localhost:8000/action_items/add-comment/A-1" \
  -H "Content-Type: application/json" \
  -d '{
    "tenant_id": 789,
    "added_by": 124,
    "added_by_name": "Mike Johnson",
    "comment": "Found the issue. Working on a solution now."
  }'
```

### Getting My Action Items
```bash
curl -X POST "http://localhost:8000/action_items/my-actions" \
  -H "Content-Type: application/json" \
  -d '{
    "tenant_id": 789,
    "user_id": 123,
    "page": 1,
    "page_size": 5,
    "status_filter": ["Open"]
  }'
```

### Getting Action Items Summary

Get summary with counts and last 10 activity items:

```bash
curl -X POST "http://localhost:8000/action_items/summary" \
  -H "Content-Type: application/json" \
  -d '{
    "tenant_id": 789
  }'
```

**Response includes:**
- Total counts by status (open, in progress, completed, closed)
- Counts by priority (high, medium, low)
- Overdue count
- Last 10 recent activities across all action items

### Deleting an Action Item
```bash
curl -X POST "http://localhost:8000/action_items/delete" \
  -H "Content-Type: application/json" \
  -d '{
    "tenant_id": 789,
    "action_item_id": "507f1f77bcf86cd799439012",
    "deleted_by": 123,
    "deleted_by_name": "John Doe"
  }'
```

## Advanced Filtering Options

### Due Date Filter

The `due_date_filter` allows you to filter action items by a specific due date. The filter uses day-level precision, meaning it will match all action items due on the specified date regardless of the time.

**Usage Example**:
```json
{
  "tenant_id": 789,
  "due_date_filter": "2024-02-15T10:00:00Z"
}
```

**How it works**:
- Filters action items where `due_date` falls on the specified date
- Uses day-level precision (00:00:00 to 23:59:59 of the specified date)
- Accepts ISO 8601 datetime format
- Optional parameter - if not provided, no due date filtering is applied

### Source Filter (Agent Filter)

The `source_filter` allows you to filter action items by specific agents that triggered them. This is useful for tracking action items created by specific AI agents.

**Usage Example**:
```json
{
  "tenant_id": 789,
  "source_filter": [
    {
      "agent_id": "507f1f77bcf86cd799439011",
      "agent_name": "Marketing Optimization Agent"
    },
    {
      "agent_id": "507f1f77bcf86cd799439012",
      "agent_name": "Revenue Analysis Agent"
    }
  ]
}
```

**How it works**:
- Filters action items where `trigger.kpi_agent_id` matches any provided agent ID
- OR where `trigger.kpi_agent_name` matches any provided agent name
- Uses MongoDB `$or` operator to match either agent ID or agent name
- Optional parameter - if not provided, no agent filtering is applied
- Each agent object must contain both `agent_id` and `agent_name`

**Filter Logic**:
```javascript
// MongoDB query logic
{
  "$or": [
    {"trigger.kpi_agent_id": "507f1f77bcf86cd799439011"},
    {"trigger.kpi_agent_name": "Marketing Optimization Agent"},
    {"trigger.kpi_agent_id": "507f1f77bcf86cd799439012"},
    {"trigger.kpi_agent_name": "Revenue Analysis Agent"}
  ]
}
```

### Combined Filtering

You can combine multiple filters to create complex queries:

```json
{
  "tenant_id": 789,
  "page": 1,
  "page_size": 20,
  "status_filter": ["Open", "In Progress"],
  "priority_filter": ["High", "Medium"],
  "due_date_filter": "2024-02-15T10:00:00Z",
  "source_filter": [
    {
      "agent_id": "507f1f77bcf86cd799439011",
      "agent_name": "Marketing Optimization Agent"
    }
  ],
  "assigned_to_type": "User"
}
```

This query will return action items that:
- Are in "Open" or "In Progress" status
- Have "High" or "Medium" priority
- Are due on February 15, 2024
- Were triggered by the "Marketing Optimization Agent"
- Are assigned to individual users (not roles or departments)

## Additional Endpoint Suggestions

### Advanced Features (Future Enhancements)

#### 1. **Bulk Operations**
```http
POST /action_items/bulk-create
POST /action_items/bulk-update
POST /action_items/bulk-delete
POST /action_items/bulk-assign
```

**Use Cases**:
- Mass creation from KPI alerts
- Bulk status updates during reviews
- Department-wide task assignments
- End-of-quarter cleanup operations

#### 2. **Advanced Filtering & Search**
```http
GET /action_items/search?q=revenue&filters={"priority":"High","status":"Open"}
GET /action_items/analytics?group_by=department&timeframe=30d
GET /action_items/timeline?start_date=2024-01-01&end_date=2024-12-31
GET /action_items/trends?metric=completion_rate&period=monthly
```

**Use Cases**:
- Executive dashboards with custom filters
- Performance analytics and reporting
- Historical trend analysis
- Cross-department comparisons

#### 3. **Workflow Management**
```http
POST /action_items/{id}/approve
POST /action_items/{id}/reject
POST /action_items/{id}/escalate
POST /action_items/{id}/delegate
POST /action_items/{id}/merge
```

**Use Cases**:
- Approval workflows for completed items
- Escalation procedures for overdue items
- Task delegation and reassignment
- Merging duplicate action items

#### 4. **Integration Endpoints**
```http
POST /action_items/from-kpi/{kpi_id}
POST /action_items/from-agent/{agent_id}
POST /action_items/from-template/{template_id}
GET /action_items/export?format=csv&filters={}
POST /action_items/import
```

**Use Cases**:
- Automated KPI-triggered action items
- AI agent recommendations
- Template-based action item creation
- Data export for external analysis
- Bulk import from external systems

#### 5. **Dashboard & Reporting**
```http
GET /action_items/dashboard/executive
GET /action_items/dashboard/manager
GET /action_items/dashboard/team-lead
GET /action_items/reports/performance
GET /action_items/metrics/sla-compliance
GET /action_items/heatmap/priority-by-department
```

**Use Cases**:
- Role-specific dashboard views
- Performance reporting and KPIs
- SLA compliance monitoring
- Visual heatmaps for priority distribution

#### 6. **Collaboration Features**
```http
POST /action_items/{id}/subscribe
POST /action_items/{id}/unsubscribe
GET /action_items/{id}/subscribers
POST /action_items/{id}/mentions
GET /action_items/notifications/unread
```

**Use Cases**:
- Stakeholder subscription to action items
- @mention notifications in comments
- Unread notification management
- Collaborative task management

#### 7. **Advanced Analytics**
```http
GET /action_items/analytics/response-times
GET /action_items/analytics/completion-rates
GET /action_items/analytics/overdue-analysis
GET /action_items/analytics/workload-distribution
GET /action_items/analytics/priority-trends
```

**Use Cases**:
- Performance metrics and KPIs
- Workload balancing analysis
- Overdue item root cause analysis
- Priority trend identification

#### 8. **Mobile & Real-time Features**
```http
GET /action_items/mobile/summary
POST /action_items/{id}/quick-update
GET /action_items/real-time/updates
POST /action_items/{id}/location-checkin
```

**Use Cases**:
- Mobile-optimized views
- Quick status updates from mobile
- Real-time notifications
- Location-based check-ins

#### 9. **Compliance & Audit**
```http
GET /action_items/audit/{id}/history
GET /action_items/compliance/check
POST /action_items/{id}/archive
GET /action_items/archived
```

**Use Cases**:
- Complete audit trail access
- Compliance verification
- Long-term archival
- Historical data access

#### 10. **AI & Automation**
```http
POST /action_items/ai/suggest-assignment
POST /action_items/ai/predict-completion
POST /action_items/ai/auto-categorize
GET /action_items/ai/insights
```

**Use Cases**:
- AI-powered assignment suggestions
- Completion time predictions
- Automatic categorization
- Intelligent insights and recommendations

## Implementation Priority Matrix

### Phase 1 (Core Functionality) - Immediate Implementation
- ✅ Basic CRUD operations (already implemented)
- ✅ Authentication and tenant isolation
- ✅ Status management and comments
- ✅ Basic filtering and pagination

### Phase 2 (Enhanced Features) - Short Term (1-2 months)
- 🔄 Bulk operations for efficiency
- 🔄 Advanced search and filtering
- 🔄 Dashboard and summary endpoints
- 🔄 Export/import functionality

### Phase 3 (Advanced Features) - Medium Term (3-6 months)
- 🔄 Workflow management and approvals
- 🔄 Advanced analytics and reporting
- 🔄 Mobile optimization
- 🔄 Real-time notifications

### Phase 4 (AI & Automation) - Long Term (6+ months)
- 🔄 AI-powered suggestions
- 🔄 Predictive analytics
- 🔄 Automated categorization
- 🔄 Intelligent insights

---

## Notes

1. **No Authentication Required**: All endpoints are open - no session cookies needed
2. **tenant_id in Request Body**: All POST/PUT operations include tenant_id in the request body
3. **User Context Required**: Frontend must pass user information (user_id, user_name) in all requests
4. **Tenant Isolation**: All operations are scoped to the specified tenant_id
5. **Audit Trail**: All changes are automatically logged in the audit system
6. **History Tracking**: Status changes and comments are tracked in the action item history
7. **Automatic Timestamps**: Completion and closure timestamps are automatically set when status changes
8. **Field Change Tracking**: Updates are tracked with before/after values for audit purposes
9. **Priority Levels**: High, Medium, Low priorities for action items
10. **Status Flow**: Open → In Progress → Completed → Closed
11. **Assignment Types**: Can assign to User, Role, or Department
12. **Trigger Sources**: Action items can be triggered by KPI alerts, Agent recommendations, or Manual creation
13. **All Methods POST/PUT**: Even read operations use POST for consistency with request body

---

## Recent Activity Feed

### Overview

The Action Items API provides comprehensive activity tracking that captures detailed information about all changes made to action items. This includes:

- **Who** made the change (user name and ID)
- **When** the change occurred (timestamp)
- **What** changed (specific fields and values)
- **Why** the change was made (comments and context)

### Activity Feed Endpoint

**Endpoint**: `POST /action_items/activity-feed`
**Description**: Get detailed activity feed for action items with comprehensive change tracking

**Request Format**:
```json
{
  "tenant_id": 789,
  "action_item_id": "507f1f77bcf86cd799439012",  // Optional: filter by specific action item
  "page": 1,
  "page_size": 20,
  "action_types": ["created", "updated", "status_changed"]  // Optional: filter by action types
}
```

**Response Format** (200 OK):

```json
{
  "status": true,
  "message": "Activity feed retrieved successfully",
  "data": {
    "activities": [
      {
        "werdqqqqqq": "507f1f77bcf86cd799439020",
        "action_type": "created",
        "action_description": "John Doe created action item A-1",
        "changed_by": "John Doe",
        "changed_by_email": "john.doe@company.com",
        "timestamp": "2025-10-21T12:05:30.000Z",
        "field_changes": [
          {
            "field_name": "title",
            "new_value": "Fix Revenue KPI",
            "change_type": "created",
            "display_name": "Title"
          },
          {
            "field_name": "priority",
            "new_value": "High",
            "change_type": "created",
            "display_name": "Priority"
          },
          {
            "field_name": "assigned_to",
            "new_value": "Jane Smith (User)",
            "change_type": "created",
            "display_name": "Assigned To"
          }
        ],
        "metadata": null,
        "action_item_id": "A-1"
      },
      {
        "werdqqqqqq": "507f1f77bcf86cd799439021",
        "action_type": "updated",
        "action_description": "Jane Smith updated Priority, Status for action item A-1",
        "changed_by": "Jane Smith",
        "changed_by_email": "jane.smith@company.com",
        "timestamp": "2025-10-21T14:30:22.000Z",
        "field_changes": [
          {
            "field_name": "priority",
            "old_value": "High",
            "new_value": "Medium",
            "change_type": "updated",
            "display_name": "Priority"
          },
          {
            "field_name": "status",
            "old_value": "Open",
            "new_value": "In Progress",
            "change_type": "updated",
            "display_name": "Status"
          }
        ],
        "metadata": null,
        "action_item_id": "A-1"
      },
      {
        "werdqqqqqq": "507f1f77bcf86cd799439022",
        "action_type": "commented",
        "action_description": "Jane Smith added a comment to action item A-1",
        "changed_by": "Jane Smith",
        "changed_by_email": "jane.smith@company.com",
        "timestamp": "2025-10-21T15:45:10.000Z",
        "field_changes": null,
        "metadata": {
          "comment": "Working on the revenue analysis. Will have results by EOD."
        },
        "action_item_id": "A-1"
      }
    ],
    "total_count": 3,
    "page": 1,
    "page_size": 20,
    "has_more": false
  }
}
```

### Activity Types

The system tracks the following activity types:

| Action Type | Description | Field Changes Included |
|-------------|-------------|----------------------|
| `created` | Action item was created | All initial field values |
| `updated` | Action item fields were updated | Changed fields with old/new values |
| `status_changed` | Status was changed | Status field with old/new values |
| `commented` | Comment was added | Comment text in metadata |
| `assigned` | Assignment was changed | Assigned To field with old/new values |
| `file_attached` | Files were attached | File count and names in metadata |
| `deleted` | Action item was deleted | Deletion confirmation |

### Field Change Details

Each field change includes:

- **`field_name`**: Technical field name (e.g., "priority", "status")
- **`display_name`**: Human-readable field name (e.g., "Priority", "Status")
- **`old_value`**: Previous value (null for created items)
- **`new_value`**: New value (null for deleted items)
- **`change_type`**: Type of change ("created", "updated", "deleted")

### Frontend Integration

#### Display Activity Feed
```javascript
// Fetch activity feed
const getActivityFeed = async (tenantId, actionItemId = null) => {
  const response = await fetch('/action_items/activity-feed', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      tenant_id: tenantId,
      action_item_id: actionItemId,
      page: 1,
      page_size: 20
    })
  });
  
  return response.json();
};

// Display activity items
const displayActivityFeed = (activities) => {
  activities.forEach(activity => {
    console.log(`${activity.action_description} at ${activity.timestamp}`);
    
    if (activity.field_changes) {
      activity.field_changes.forEach(change => {
        console.log(`  - ${change.display_name}: ${change.old_value} → ${change.new_value}`);
      });
    }
  });
};
```

#### React Component Example
```jsx
const ActivityFeed = ({ actionItemId, tenantId }) => {
  const [activities, setActivities] = useState([]);
  
  useEffect(() => {
    const fetchActivities = async () => {
      const result = await getActivityFeed(tenantId, actionItemId);
      setActivities(result.data.activities);
    };
    
    fetchActivities();
  }, [actionItemId, tenantId]);
  
  return (
    <div className="activity-feed">
      <h3>Recent Activity</h3>
      {activities.map(activity => (
        <div key={activity.id} className="activity-item">
          <div className="activity-header">
            <span className="user">{activity.changed_by}</span>
            <span className="action">{activity.action_description}</span>
            <span className="timestamp">{formatDate(activity.timestamp)}</span>
          </div>
          
          {activity.field_changes && (
            <div className="field-changes">
              {activity.field_changes.map(change => (
                <div key={change.field_name} className="field-change">
                  <span className="field">{change.display_name}:</span>
                  <span className="old-value">{change.old_value}</span>
                  <span className="arrow">→</span>
                  <span className="new-value">{change.new_value}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      ))}
    </div>
  );
};
```

### Filtering and Pagination

#### Filter by Action Types
```javascript
// Get only creation and update activities
const result = await getActivityFeed(tenantId, null, {
  action_types: ["created", "updated"]
});
```

#### Pagination
```javascript
// Get second page of activities
const result = await getActivityFeed(tenantId, null, {
  page: 2,
  page_size: 10
});

// Check if more activities available
if (result.data.has_more) {
  // Load more button
}
```

### Benefits

✅ **Complete Audit Trail**: Track every change with full context
✅ **User Accountability**: Know exactly who made what changes
✅ **Change Details**: See specific field-level changes
✅ **Timeline View**: Chronological activity feed
✅ **Filtering**: Filter by action type or specific action item
✅ **Pagination**: Handle large activity histories efficiently
✅ **Human-Readable**: Easy-to-understand descriptions and field names

---

## Complete Request/Response Reference

### 1. Create Action Item

**Endpoint**: `POST /action_items/create`

**Request Format**:

```json
{
  "tenant_id": 789,
  "created_by": 456,
  "created_by_name": "Jane Doe",
  "title": "Fix KPI Alert: Revenue Drop",
  "description": "Revenue has dropped by 15% this month. Need to investigate and implement corrective measures.",
  "priority": "High",
  "due_date": "2024-02-15T10:00:00Z",
  "trigger_source": "KPI",
  "trigger_source_id": "507f1f77bcf86cd799439011",
  "assigned_to": {
    "type": "User",
    "werdqqqqqq": 123,
    "name": "John Smith"
  },
  "tags": [
    "revenue",
    "urgent",
    "kpi-alert"
  ]
}
```

**Response Format** (201 Created):

```json
{
  "status": true,
  "message": "Action item created successfully",
  "data": {
    "werdqqqqqq": "507f1f77bcf86cd799439012",
    "title": "Fix KPI Alert: Revenue Drop",
    "description": "Revenue has dropped by 15% this month. Need to investigate and implement corrective measures.",
    "priority": "High",
    "status": "Open",
    "due_date": "2024-02-15T10:00:00Z",
    "trigger_source": "KPI",
    "trigger_source_id": "507f1f77bcf86cd799439011",
    "assigned_to": {
      "type": "User",
      "werdqqqqqq": 123,
      "name": "John Smith"
    },
    "created_by": 456,
    "created_by_name": "Jane Doe",
    "updated_by": 456,
    "updated_by_name": "Jane Doe",
    "action_item_id": "A-1",
    "tenant_id": 789,
    "created_at": "2024-01-15T09:30:00.000Z",
    "updated_at": "2024-01-15T09:30:00.000Z",
    "completed_at": null,
    "closed_at": null,
    "attachments": null,
    "tags": [
      "revenue",
      "urgent",
      "kpi-alert"
    ]
  }
}
```

### Field Descriptions

#### User Tracking Fields

**`created_by`** (integer, required)
- User ID of the person who created the action item
- Set when action item is first created

**`created_by_name`** (string, optional)
- Display name of the person who created the action item
- Used for audit trails and UI display

**`updated_by`** (integer, optional)
- User ID of the person who last updated the action item
- Set automatically on every update operation
- Initially set to same value as `created_by` when action item is created

**`updated_by_name`** (string, optional)
- Display name of the person who last updated the action item
- Used for audit trails and UI display
- Initially set to same value as `created_by_name` when action item is created

**`action_item_id`** (string, optional)
- Action item identifier in format "A-<number>" (e.g., "A-1", "A-2", "A-123")
- Generated automatically when action item is created
- Unique within each tenant
- Used for easy reference in UI and communications
- Example: "A-1", "A-2", "A-15"

#### Usage Notes

- **Creation**: Both `created_by` and `updated_by` are set to the creator's information
- **Updates**: Only `updated_by` and `updated_by_name` are updated, `created_by` remains unchanged
- **Audit Trail**: These fields provide complete user tracking for compliance and accountability
- **Frontend Display**: Use `updated_by_name` to show "Last updated by [Name]" in the UI
- **Action Item ID**: `action_item_id` is generated automatically and never changes after creation
- **ID Format**: Action item IDs follow pattern "A-<number>" where number increments per tenant
- **UI Reference**: Use `action_item_id` for user-friendly references instead of MongoDB ObjectId

---

### 2. Get Action Item by ID

**Endpoint**: `POST /action_items/get-item`

**Request Format**:
```json
{
  "tenant_id": 789,
  "action_item_id": "507f1f77bcf86cd799439012"
}
```

**Response Format** (200 OK):

```json
{
  "status": true,
  "message": "Action item retrieved successfully",
  "data": {
    "action_item": {
      "werdqqqqqq": "507f1f77bcf86cd799439012",
      "title": "Fix KPI Alert: Revenue Drop",
      "description": "Revenue has dropped by 15% this month. Need to investigate and implement corrective measures.",
      "priority": "High",
      "status": "In Progress",
      "due_date": "2024-02-15T10:00:00.000Z",
      "trigger_source": "KPI",
      "trigger_source_id": "507f1f77bcf86cd799439011",
      "assigned_to": {
        "type": "User",
        "werdqqqqqq": 123,
        "name": "John Smith"
      },
      "created_by": 456,
      "created_by_name": "Jane Doe",
      "tenant_id": 789,
      "created_at": "2024-01-15T09:30:00.000Z",
      "updated_at": "2024-01-16T14:20:00.000Z",
      "completed_at": null,
      "closed_at": null,
      "attachments": null,
      "tags": [
        "revenue",
        "urgent",
        "kpi-alert"
      ]
    },
    "history": [
      {
        "werdqqqqqq": "507f1f77bcf86cd799439013",
        "action_item_id": "507f1f77bcf86cd799439012",
        "status_change": "Created -> Open",
        "comment": "Action item created",
        "changed_by": 456,
        "changed_by_name": "Jane Doe",
        "timestamp": "2024-01-15T09:30:00.000Z",
        "field_changes": null
      },
      {
        "werdqqqqqq": "507f1f77bcf86cd799439014",
        "action_item_id": "507f1f77bcf86cd799439012",
        "status_change": "Open -> In Progress",
        "comment": "Started working on the issue",
        "changed_by": 123,
        "changed_by_name": "John Smith",
        "timestamp": "2024-01-16T14:20:00.000Z",
        "field_changes": {
          "status": {
            "old": "Open",
            "new": "In Progress"
          }
        }
      }
    ]
  }
}
```

---

### 3. Get Action Items (List with Filters)

**Endpoint**: `POST /action_items/list`

**Request Format**:
```json
{
  "tenant_id": 789,
  "page": 1,
  "page_size": 10,
  "status_filter": ["Open", "In Progress"],
  "priority_filter": ["High"],
  "assigned_to_type": "User",
  "assigned_to_id": 123,
  "trigger_source_filter": ["KPI"],
  "due_date_filter": "2024-02-15T10:00:00Z",
  "source_filter": [
    {
      "agent_id": "507f1f77bcf86cd799439011",
      "agent_name": "Marketing Optimization Agent"
    },
    {
      "agent_id": "507f1f77bcf86cd799439012",
      "agent_name": "Revenue Analysis Agent"
    }
  ]
}
```

**Request Format** (Minimal):
```json
{
  "tenant_id": 789
}
```

**Response Format** (200 OK):

```json
{
  "status": true,
  "message": "Action items retrieved successfully",
  "data": {
    "records": [
      {
        "werdqqqqqq": "507f1f77bcf86cd799439012",
        "title": "Fix KPI Alert: Revenue Drop",
        "description": "Revenue has dropped by 15% this month.",
        "priority": "High",
        "status": "Open",
        "due_date": "2024-02-15T10:00:00.000Z",
        "trigger_source": "KPI",
        "trigger_source_id": "507f1f77bcf86cd799439011",
        "assigned_to": {
          "type": "User",
          "werdqqqqqq": 123,
          "name": "John Smith"
        },
        "created_by": 456,
        "created_by_name": "Jane Doe",
        "tenant_id": 789,
        "created_at": "2024-01-15T09:30:00.000Z",
        "updated_at": "2024-01-15T09:30:00.000Z",
        "completed_at": null,
        "closed_at": null,
        "attachments": null,
        "tags": [
          "revenue",
          "urgent",
          "kpi-alert"
        ]
      }
    ],
    "total_items": 1,
    "page": 1,
    "page_size": 10
  }
}
```

**Response Format** (No Results):
```json
{
  "status": true,
  "message": "No action items found",
  "data": {
    "records": [],
    "total_items": 0,
    "page": 1,
    "page_size": 10
  }
}
```

---

### 4. Get My Action Items

**Endpoint**: `POST /action_items/my-actions`

**Request Format**:
```json
{
  "tenant_id": 789,
  "user_id": 123,
  "page": 1,
  "page_size": 10,
  "status_filter": ["Open", "In Progress"]
}
```

**Request Format** (Minimal):
```json
{
  "tenant_id": 789,
  "user_id": 123
}
```

**Response Format** (200 OK):

```json
{
  "status": true,
  "message": "My action items retrieved successfully",
  "data": {
    "records": [
      {
        "werdqqqqqq": "507f1f77bcf86cd799439012",
        "title": "Fix KPI Alert: Revenue Drop",
        "description": "Revenue has dropped by 15% this month.",
        "priority": "High",
        "status": "Open",
        "due_date": "2024-02-15T10:00:00.000Z",
        "trigger_source": "KPI",
        "trigger_source_id": "507f1f77bcf86cd799439011",
        "assigned_to": {
          "type": "User",
          "werdqqqqqq": 123,
          "name": "John Smith"
        },
        "created_by": 456,
        "created_by_name": "Jane Doe",
        "tenant_id": 789,
        "created_at": "2024-01-15T09:30:00.000Z",
        "updated_at": "2024-01-15T09:30:00.000Z",
        "completed_at": null,
        "closed_at": null,
        "attachments": null,
        "tags": [
          "revenue",
          "urgent",
          "kpi-alert"
        ]
      }
    ],
    "total_items": 1,
    "page": 1,
    "page_size": 10
  }
}
```

---

### 5. Get Action Items Summary

**Endpoint**: `POST /action_items/summary`

**Description**: Get action items summary for dashboard including last 10 activity items

**Request Format**:
```json
{
  "tenant_id": 789
}
```

**Response Format** (200 OK):

```json
{
  "status": true,
  "message": "Action items summary retrieved successfully",
  "data": {
    "total": 25,
    "open": 8,
    "in_progress": 12,
    "completed": 3,
    "closed": 2,
    "overdue": 3,
    "high_priority": 5,
    "medium_priority": 15,
    "low_priority": 5,
    "recent_activities": [
      {
        "werdqqqqqq": "507f1f77bcf86cd799439020",
        "action_type": "created",
        "action_description": "John Doe created action item A-1",
        "changed_by": "John Doe",
        "changed_by_email": "john.doe@company.com",
        "timestamp": "2025-10-21T14:30:22.000Z",
        "field_changes": [
          {
            "field_name": "title",
            "new_value": "Fix Revenue KPI",
            "change_type": "created",
            "display_name": "Title"
          }
        ],
        "metadata": null,
        "human_readable_id": "A-1"
      }
    ]
  }
}
```

**Note**: The `recent_activities` field contains the last 10 activity items across all action items for the tenant, sorted by most recent first.

---

### 6. Update Action Item

**Endpoint**: `PUT /action_items/update/{action_item_id}`

**Path Parameters**: `action_item_id` - Human-readable ID of the action item (e.g., "A-1", "A-2")

**Request Format** (Full Update):

```json
{
  "tenant_id": 789,
  "updated_by": 123,
  "updated_by_name": "John Doe",
  "title": "Fix KPI Alert: Revenue Drop - Updated",
  "description": "Updated description with more details",
  "priority": "Medium",
  "due_date": "2024-02-20T10:00:00Z",
  "assigned_to": {
    "type": "User",
    "werdqqqqqq": 124,
    "name": "Mike Johnson"
  },
  "tags": [
    "revenue",
    "updated",
    "kpi-alert"
  ]
}
```

**Request Format** (Partial Update):
```json
{
  "tenant_id": 789,
  "updated_by": 123,
  "updated_by_name": "John Doe",
  "priority": "Medium"
}
```

**Response Format** (200 OK):

```json
{
  "status": true,
  "message": "Action item updated successfully",
  "data": {
    "werdqqqqqq": "507f1f77bcf86cd799439012",
    "title": "Fix KPI Alert: Revenue Drop - Updated",
    "description": "Updated description with more details",
    "priority": "Medium",
    "status": "Open",
    "due_date": "2024-02-20T10:00:00.000Z",
    "trigger_source": "KPI",
    "trigger_source_id": "507f1f77bcf86cd799439011",
    "assigned_to": {
      "type": "User",
      "werdqqqqqq": 124,
      "name": "Mike Johnson"
    },
    "created_by": 456,
    "created_by_name": "Jane Doe",
    "tenant_id": 789,
    "created_at": "2024-01-15T09:30:00.000Z",
    "updated_at": "2024-01-17T11:45:00.000Z",
    "completed_at": null,
    "closed_at": null,
    "attachments": null,
    "tags": [
      "revenue",
      "updated",
      "kpi-alert"
    ]
  }
}
```

---

### 7. Update Action Item Status

**Endpoint**: `PUT /action_items/update/{action_item_id}/status`

**Path Parameters**: `action_item_id` - Human-readable ID of the action item (e.g., "A-1", "A-2")

**Request Format** (With Comment):
```json
{
  "tenant_id": 789,
  "updated_by": 124,
  "updated_by_name": "Mike Johnson",
  "status": "Completed",
  "comment": "Successfully implemented the corrective measures. Revenue is now back on track."
}
```

**Request Format** (Without Comment):
```json
{
  "tenant_id": 789,
  "updated_by": 124,
  "updated_by_name": "Mike Johnson",
  "status": "In Progress"
}
```

**Response Format** (200 OK):

```json
{
  "status": true,
  "message": "Action item status updated successfully",
  "data": {
    "werdqqqqqq": "507f1f77bcf86cd799439012",
    "title": "Fix KPI Alert: Revenue Drop",
    "description": "Revenue has dropped by 15% this month.",
    "priority": "High",
    "status": "Completed",
    "due_date": "2024-02-15T10:00:00.000Z",
    "trigger_source": "KPI",
    "trigger_source_id": "507f1f77bcf86cd799439011",
    "assigned_to": {
      "type": "User",
      "werdqqqqqq": 124,
      "name": "Mike Johnson"
    },
    "created_by": 456,
    "created_by_name": "Jane Doe",
    "tenant_id": 789,
    "created_at": "2024-01-15T09:30:00.000Z",
    "updated_at": "2024-01-18T16:30:00.000Z",
    "completed_at": "2024-01-18T16:30:00.000Z",
    "closed_at": null,
    "attachments": null,
    "tags": [
      "revenue",
      "urgent",
      "kpi-alert"
    ]
  }
}
```

---

### 8. Add Action Item Comment

**Endpoint**: `POST /action_items/add-comment/{action_item_id}`

**Path Parameters**: `action_item_id` - Human-readable ID of the action item (e.g., "A-1", "A-2")

**Request Format**:
```json
{
  "tenant_id": 789,
  "added_by": 124,
  "added_by_name": "Mike Johnson",
  "comment": "Found the root cause. The issue was with the payment processing system. Working on a fix now."
}
```

**Response Format** (201 Created):

```json
{
  "status": true,
  "message": "Comment added successfully",
  "data": {
    "werdqqqqqq": "507f1f77bcf86cd799439015",
    "action_item_object_id": "507f1f77bcf86cd799439012",
    "action_item_id": "A-1",
    "action_type": "commented",
    "status_change": null,
    "comment": "Found the root cause. The issue was with the payment processing system. Working on a fix now.",
    "changed_by": 124,
    "changed_by_name": "Mike Johnson",
    "changed_by_email": null,
    "timestamp": "2024-01-17T14:20:00.000Z",
    "field_changes": null,
    "metadata": null,
    "tenant_id": 789
  }
}
```

---

### 9. Delete Action Item

**Endpoint**: `POST /action_items/delete`

**Request Format**:
```json
{
  "tenant_id": 789,
  "action_item_id": "507f1f77bcf86cd799439012",
  "deleted_by": 123,
  "deleted_by_name": "John Doe"
}
```

**Response Format** (200 OK):
```json
{
  "status": true,
  "message": "Action item deleted successfully",
  "data": null
}
```

---

## Error Handling Reference

### HTTP Status Codes

| Status Code | Meaning | When It Occurs |
|-------------|---------|----------------|
| 200 | OK | Successful GET/DELETE operation |
| 201 | Created | Successful POST operation (create/comment) |
| 400 | Bad Request | Invalid request data or validation error |
| 404 | Not Found | Action item not found |
| 500 | Internal Server Error | Database error or unexpected exception |

---

### Error Response Format

All error responses follow this standard format:

```json
{
  "status": false,
  "message": "Error description",
  "data": null
}
```

---

### Common Error Scenarios

#### 1. Invalid Request Data (400 Bad Request)

**Cause**: Missing required fields or invalid data types

**Example Request**:
```json
{
  "tenant_id": 789,
  "title": "Missing required fields"
}
```

**Error Response**:
```json
{
  "detail": [
    {
      "type": "missing",
      "loc": ["body", "created_by"],
      "msg": "Field required",
      "input": {...}
    },
    {
      "type": "missing",
      "loc": ["body", "created_by_name"],
      "msg": "Field required",
      "input": {...}
    }
  ]
}
```

---

#### 2. Action Item Not Found (404 Not Found)

**Cause**: Action item ID doesn't exist or belongs to different tenant

**Example Request**:
```json
{
  "tenant_id": 789,
  "action_item_id": "507f1f77bcf86cd799439999"
}
```

**Error Response**:
```json
{
  "status": false,
  "message": "Action item not found",
  "data": null
}
```

---

#### 3. Invalid Enum Value (400 Bad Request)

**Cause**: Invalid priority, status, or trigger source value

**Example Request**:
```json
{
  "tenant_id": 789,
  "updated_by": 123,
  "updated_by_name": "John Doe",
  "status": "InvalidStatus"
}
```

**Error Response**:
```json
{
  "detail": [
    {
      "type": "enum",
      "loc": ["body", "status"],
      "msg": "Input should be 'Open', 'In Progress', 'Completed' or 'Closed'",
      "input": "InvalidStatus",
      "ctx": {
        "expected": "'Open', 'In Progress', 'Completed' or 'Closed'"
      }
    }
  ]
}
```

---

#### 4. Invalid Action Item ID Format (400 Bad Request)

**Cause**: action_item_id is not in the correct format (should be "A-<number>")

**Example Request**:
```json
{
  "tenant_id": 789,
  "action_item_id": "invalid-format"
}
```

**Error Response**:
```json
{
  "detail": [
    {
      "type": "value_error",
      "loc": ["body", "action_item_id"],
      "msg": "Invalid action item ID format",
      "input": "invalid-format"
    }
  ]
}
```

---

#### 5. Database Error (500 Internal Server Error)

**Cause**: MongoDB connection issues or unexpected database errors

**Error Response**:
```json
{
  "status": false,
  "message": "Database connection error",
  "data": null
}
```

**Or**:
```json
{
  "detail": "Specific error message from the exception"
}
```

---

#### 6. Missing tenant_id (400 Bad Request)

**Cause**: tenant_id not provided in request body

**Example Request**:
```json
{
  "created_by": 123,
  "created_by_name": "John Doe",
  "title": "Test"
}
```

**Error Response**:
```json
{
  "detail": [
    {
      "type": "missing",
      "loc": ["body", "tenant_id"],
      "msg": "Field required",
      "input": {...}
    }
  ]
}
```

---

#### 7. Invalid Assignment Type (400 Bad Request)

**Cause**: assigned_to.type is not User, Role, or Department

**Example Request**:

```json
{
  "assigned_to": {
    "type": "Group",
    "werdqqqqqq": 123,
    "name": "Test"
  }
}
```

**Error Response**:
```json
{
  "detail": [
    {
      "type": "enum",
      "loc": ["body", "assigned_to", "type"],
      "msg": "Input should be 'User', 'Role' or 'Department'",
      "input": "Group",
      "ctx": {
        "expected": "'User', 'Role' or 'Department'"
      }
    }
  ]
}
```

---

#### 8. Invalid Date Format (400 Bad Request)

**Cause**: due_date is not in ISO 8601 datetime format

**Example Request**:
```json
{
  "due_date": "2024-02-15"
}
```

**Error Response**:
```json
{
  "detail": [
    {
      "type": "datetime_parsing",
      "loc": ["body", "due_date"],
      "msg": "Input should be a valid datetime",
      "input": "2024-02-15"
    }
  ]
}
```

---

### Error Handling Best Practices

#### Frontend Error Handling
```javascript
try {
  const response = await fetch('/action_items/create', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(data)
  });
  
  const result = await response.json();
  
  if (!response.ok) {
    // Handle HTTP errors (400, 404, 500)
    if (response.status === 400) {
      console.error('Validation error:', result.detail);
      // Show validation errors to user
    } else if (response.status === 404) {
      console.error('Not found:', result.message);
      // Show "not found" message
    } else if (response.status === 500) {
      console.error('Server error:', result.message);
      // Show generic error message
    }
    return null;
  }
  
  if (!result.status) {
    // Handle business logic errors
    console.error('Operation failed:', result.message);
    return null;
  }
  
  // Success
  return result.data;
  
} catch (error) {
  // Handle network errors
  console.error('Network error:', error);
  return null;
}
```

#### TypeScript Error Type
```typescript
interface APIError {
  detail?: Array<{
    type: string;
    loc: string[];
    msg: string;
    input: any;
  }>;
  status?: boolean;
  message?: string;
  data?: null;
}

interface APIResponse<T> {
  status: boolean;
  message: string;
  data: T | null;
}
```

---

### Field Validation Rules

| Field | Type | Required | Validation |
|-------|------|----------|------------|
| tenant_id | int | Yes | Must be > 0 |
| created_by | int | Yes (create) | Must be > 0 |
| created_by_name | string | Yes (create) | Non-empty string |
| updated_by | int | Yes (update) | Must be > 0 |
| updated_by_name | string | Yes (update) | Non-empty string |
| title | string | Yes | Non-empty string |
| description | string | Yes | Non-empty string |
| priority | enum | Yes | High, Medium, or Low |
| status | enum | Yes | Open, In Progress, Completed, or Closed |
| due_date | datetime | No | ISO 8601 format |
| trigger_source | enum | Yes | KPI, Agent, or Manual |
| trigger_source_id | ObjectId | No | Valid MongoDB ObjectId |
| assigned_to.type | enum | Yes | User, Role, or Department |
| assigned_to.id | int/string | Yes | Non-empty |
| assigned_to.name | string | Yes | Non-empty string |
| action_item_id | ObjectId | Yes (ops) | Valid MongoDB ObjectId |
| page | int | No | >= 1, default: 1 |
| page_size | int | No | 1-100, default: 10 |
| comment | string | Yes (comment) | Non-empty string |
| tags | array | No | Array of strings |
| due_date_filter | datetime | No | ISO 8601 format, filters by exact date |
| source_filter | array | No | Array of agent objects with agent_id and agent_name |

---

**Last Updated**: October 2025  
**Version**: 1.0.0

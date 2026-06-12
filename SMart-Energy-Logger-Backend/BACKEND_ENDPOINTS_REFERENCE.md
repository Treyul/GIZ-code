# Smart Energy Logger - Complete Backend API Endpoints Reference

**API Base URL:** `http://localhost:8000/api/` (development)  
**Documentation:** `http://localhost:8000/swagger/` (interactive)

---

## 📑 Table of Contents

1. [Authentication & Users](#1-authentication--users)
2. [Meters Management](#2-meters-management)
3. [Telemetry Data](#3-telemetry-data)
4. [Payments & Billing](#4-payments--billing)
5. [Tokens & Credits](#5-tokens--credits)
6. [Analytics & Statistics](#6-analytics--statistics)
7. [Admin Operations](#7-admin-operations)
8. [Global Endpoints](#8-global-endpoints)

---

## 1. Authentication & Users

### Register New User
```
POST /api/users/register/
Content-Type: application/json

{
  "email": "user@example.com",
  "password": "secure_password",
  "first_name": "John",
  "last_name": "Doe",
  "phone_number": "+254712345678"
}

Response: 201 Created
{
  "id": 1,
  "email": "user@example.com",
  "first_name": "John",
  "last_name": "Doe",
  "phone_number": "+254712345678",
  "status": "PENDING_VERIFICATION"
}
```

### Verify Email
```
POST /api/users/verify-email/
Content-Type: application/json

{
  "email": "user@example.com",
  "token": "verification_token_from_email"
}

Response: 200 OK
{
  "message": "Email verified successfully",
  "user_id": 1
}
```

### Login
```
POST /api/users/login/
Content-Type: application/json

{
  "email": "user@example.com",
  "password": "secure_password"
}

Response: 200 OK
{
  "access": "eyJ0eXAiOiJKV1QiLCJhbGc...",
  "refresh": "eyJ0eXAiOiJKV1QiLCJhbGc...",
  "user": {
    "id": 1,
    "email": "user@example.com",
    "first_name": "John",
    "role": "CUSTOMER"
  }
}
```

### Refresh Token
```
POST /api/users/token/refresh/
Content-Type: application/json

{
  "refresh": "refresh_token_from_login"
}

Response: 200 OK
{
  "access": "new_access_token"
}
```

### Logout
```
POST /api/users/logout/
Authorization: Bearer {access_token}
Content-Type: application/json

{
  "refresh": "refresh_token"
}

Response: 200 OK
{
  "message": "Successfully logged out"
}
```

### Get User Profile
```
GET /api/users/profile/
Authorization: Bearer {access_token}

Response: 200 OK
{
  "id": 1,
  "email": "user@example.com",
  "first_name": "John",
  "last_name": "Doe",
  "phone_number": "+254712345678",
  "role": "CUSTOMER",
  "created_at": "2026-05-26T10:00:00Z",
  "updated_at": "2026-05-26T10:00:00Z"
}
```

### Update User Profile
```
PUT /api/users/profile/update/
Authorization: Bearer {access_token}
Content-Type: application/json

{
  "first_name": "John",
  "last_name": "Doe",
  "phone_number": "+254712345678"
}

Response: 200 OK
{
  "id": 1,
  "email": "user@example.com",
  "first_name": "John",
  "last_name": "Doe",
  "phone_number": "+254712345678"
}
```

### Change Password
```
POST /api/users/password/change/
Authorization: Bearer {access_token}
Content-Type: application/json

{
  "old_password": "current_password",
  "new_password": "new_password"
}

Response: 200 OK
{
  "message": "Password changed successfully"
}
```

### Request Password Reset
```
POST /api/users/password/reset/
Content-Type: application/json

{
  "email": "user@example.com"
}

Response: 200 OK
{
  "message": "Password reset link sent to your email"
}
```

### Confirm Password Reset
```
POST /api/users/password/reset/confirm/
Content-Type: application/json

{
  "email": "user@example.com",
  "token": "reset_token_from_email",
  "new_password": "new_password"
}

Response: 200 OK
{
  "message": "Password reset successfully"
}
```

---

## 2. Meters Management

### List/Create Meters
```
GET /api/meters/
Authorization: Bearer {access_token}
Query Params: page=1, page_size=20

Response: 200 OK
{
  "count": 10,
  "next": "...",
  "previous": null,
  "results": [
    {
      "id": "7136c0b3-3341-46b8-b834-8408ccfc72e3",
      "serial_number": "MTR-DEFAULT-001",
      "user": "john@example.com",
      "status": "ACTIVE",
      "load_connected": true,
      "credit_balance": 500.00,
      "billing_mode": "POSTPAID",
      "last_seen": "2026-05-26T14:00:00Z"
    }
  ]
}
```

```
POST /api/meters/
Authorization: Bearer {access_token}
Content-Type: application/json

{
  "serial_number": "MTR-NEW-001",
  "user_id": 1,
  "billing_mode": "POSTPAID"
}

Response: 201 Created
{
  "id": "new-uuid",
  "serial_number": "MTR-NEW-001",
  "status": "ACTIVE"
}
```

### Search Meters
```
GET /api/meters/search/
Authorization: Bearer {access_token}
Query Params: q=MTR-DEFAULT

Response: 200 OK
[
  {
    "id": "7136c0b3-3341-46b8-b834-8408ccfc72e3",
    "serial_number": "MTR-DEFAULT-001",
    "user": "john@example.com"
  }
]
```

### Get Meter Details
```
GET /api/meters/{meter_id}/
Authorization: Bearer {access_token}

Response: 200 OK
{
  "id": "7136c0b3-3341-46b8-b834-8408ccfc72e3",
  "serial_number": "MTR-DEFAULT-001",
  "user": "john@example.com",
  "status": "ACTIVE",
  "load_connected": true,
  "credit_balance": 500.00,
  "billing_mode": "POSTPAID",
  "firmware_version": "1.2.3",
  "last_seen": "2026-05-26T14:00:00Z"
}
```

### Update Meter
```
PUT /api/meters/{meter_id}/
Authorization: Bearer {access_token}
Content-Type: application/json

{
  "billing_mode": "PREPAID"
}

Response: 200 OK
```

### Get Meter Stats
```
GET /api/meters/{meter_id}/stats/
Authorization: Bearer {access_token}

Response: 200 OK
{
  "total_energy_consumed": 450.50,
  "total_amount_paid": 15000.00,
  "total_tokens_used": 8,
  "current_balance": 500.00,
  "last_payment_date": "2026-05-20T10:00:00Z",
  "load_status": "CONNECTED"
}
```

### List Meter Events
```
GET /api/meters/{meter_id}/events/
Authorization: Bearer {access_token}
Query Params: page=1, page_size=20

Response: 200 OK
{
  "count": 50,
  "results": [
    {
      "id": "event-uuid",
      "event_type": "LOAD_DISCONNECTED",
      "description": "Load disconnected due to insufficient balance",
      "created_at": "2026-05-26T14:00:00Z"
    }
  ]
}
```

### Get Token Balance
```
GET /api/meters/{meter_id}/token-balance/
Authorization: Bearer {access_token}

Response: 200 OK
{
  "meter_id": "7136c0b3-3341-46b8-b834-8408ccfc72e3",
  "total_balance": 25000.00,
  "energy_balance": 5000.00,
  "time_balance": 20000.00,
  "last_updated": "2026-05-26T14:00:00Z"
}
```

---

## 3. Load Control (NEW)

### Switch Load ON
```
POST /api/meters/{meter_id}/load/on/
Authorization: Bearer {access_token}
Content-Type: application/json

{
  "reason": "User requested reconnection"  // optional
}

Response: 200 OK
{
  "id": "audit-log-uuid",
  "meter_id": "7136c0b3-3341-46b8-b834-8408ccfc72e3",
  "action": "ON",
  "status": "SUCCESS",
  "reason": "User requested reconnection",
  "initiated_by": "john@example.com",
  "initiated_at": "2026-05-26T15:09:00Z",
  "completed_at": "2026-05-26T15:09:05Z"
}
```

### Switch Load OFF
```
POST /api/meters/{meter_id}/load/off/
Authorization: Bearer {access_token}
Content-Type: application/json

{
  "reason": "Load disconnected due to insufficient balance"  // optional
}

Response: 200 OK
{
  "id": "audit-log-uuid",
  "meter_id": "7136c0b3-3341-46b8-b834-8408ccfc72e3",
  "action": "OFF",
  "status": "SUCCESS",
  "initiated_at": "2026-05-26T15:09:30Z",
  "completed_at": "2026-05-26T15:09:35Z"
}
```

### Get Load Switch History
```
GET /api/meters/{meter_id}/load-history/
Authorization: Bearer {access_token}
Query Params: page=1, page_size=20, start_date=2026-05-01, end_date=2026-05-31

Response: 200 OK
{
  "count": 42,
  "next": "...",
  "previous": null,
  "results": [
    {
      "id": "audit-log-uuid",
      "action": "OFF",
      "status": "SUCCESS",
      "reason": "Insufficient balance",
      "initiated_by": "john@example.com",
      "initiated_at": "2026-05-26T15:09:30Z",
      "completed_at": "2026-05-26T15:09:35Z",
      "duration_seconds": 5
    }
  ]
}
```

---

## 4. Alerts Management

### List Alerts
```
GET /api/meters/alerts/
Authorization: Bearer {access_token}
Query Params: status=ACTIVE, page=1, page_size=20

Response: 200 OK
{
  "count": 5,
  "results": [
    {
      "id": "alert-uuid",
      "alert_type": "LOW_BALANCE",
      "message": "Credit balance is low",
      "status": "ACTIVE",
      "created_at": "2026-05-26T10:00:00Z"
    }
  ]
}
```

### Get Alert Detail
```
GET /api/meters/alerts/{alert_id}/
Authorization: Bearer {access_token}

Response: 200 OK
{
  "id": "alert-uuid",
  "alert_type": "LOW_BALANCE",
  "message": "Credit balance is low",
  "severity": "WARNING",
  "status": "ACTIVE"
}
```

### Acknowledge Alert
```
POST /api/meters/alerts/{alert_id}/acknowledge/
Authorization: Bearer {access_token}

Response: 200 OK
{
  "message": "Alert acknowledged"
}
```

### Resolve Alert
```
POST /api/meters/alerts/{alert_id}/resolve/
Authorization: Bearer {access_token}

Response: 200 OK
{
  "message": "Alert resolved"
}
```

---

## 5. Telemetry Data

### List Telemetry (by Meter)
```
GET /api/telemetry/{meter_id}/
Authorization: Bearer {access_token}
Query Params: page=1, page_size=50

Response: 200 OK
{
  "count": 1000,
  "results": [
    {
      "id": "telemetry-uuid",
      "meter_id": "7136c0b3-3341-46b8-b834-8408ccfc72e3",
      "voltage": 230.50,
      "current": 5.25,
      "power": 1210.00,
      "energy": 145.32,
      "temperature": 28.50,
      "humidity": 65.00,
      "load_status": true,
      "device_timestamp": "2026-05-26T14:00:00Z",
      "server_timestamp": "2026-05-26T14:00:05Z"
    }
  ]
}
```

### List MQTT Telemetry
```
GET /api/telemetry/mqtt/
Authorization: Bearer {access_token}
Query Params: meter_id=7136c0b3-3341-46b8-b834-8408ccfc72e3, limit=50

Response: 200 OK
[
  {
    "id": "telemetry-uuid",
    "meter_id": "7136c0b3-3341-46b8-b834-8408ccfc72e3",
    "power": 1210.00,
    "energy": 145.32,
    "ingest_source": "MQTT"
  }
]
```

### Ingest Telemetry Data
```
POST /api/telemetry/ingest/
Content-Type: application/json

{
  "meter_id": "7136c0b3-3341-46b8-b834-8408ccfc72e3",
  "serial_number": "MTR-DEFAULT-001",
  "voltage": 230.50,
  "current": 5.25,
  "power": 1210.00,
  "energy": 145.32,
  "temperature": 28.50,
  "humidity": 65.00,
  "load_status": true,
  "device_timestamp": "2026-05-26T14:00:00Z"
}

Response: 201 Created
```

### Get Telemetry Stats
```
GET /api/telemetry/{meter_id}/stats/
Authorization: Bearer {access_token}
Query Params: period=daily  // daily, weekly, monthly, yearly

Response: 200 OK
{
  "meter_id": "7136c0b3-3341-46b8-b834-8408ccfc72e3",
  "period": "daily",
  "total_energy": 15.32,
  "avg_power": 1150.00,
  "peak_power": 2500.00,
  "min_power": 500.00
}
```

### Export Telemetry
```
GET /api/telemetry/{meter_id}/export/
Authorization: Bearer {access_token}
Query Params: format=csv, start_date=2026-05-01, end_date=2026-05-31

Response: File download (CSV, JSON, etc.)
```

### List Device Diagnostics
```
GET /api/telemetry/{meter_id}/diagnostics/
Authorization: Bearer {access_token}
Query Params: page=1, page_size=20

Response: 200 OK
{
  "count": 50,
  "results": [
    {
      "id": "diagnostic-uuid",
      "device_uptime": 864000,
      "firmware_version": "1.2.3",
      "signal_strength": -85,
      "battery_voltage": 12.5,
      "battery_percentage": 85.0
    }
  ]
}
```

### Ingest Diagnostics Data
```
POST /api/telemetry/diagnostics/ingest/
Content-Type: application/json

{
  "meter_id": "7136c0b3-3341-46b8-b834-8408ccfc72e3",
  "device_uptime": 864000,
  "firmware_version": "1.2.3",
  "signal_strength": -85
}

Response: 201 Created
```

---

## 6. Payments & Billing

### List Payments
```
GET /api/payments/
Authorization: Bearer {access_token}
Query Params: page=1, page_size=20, status=COMPLETED

Response: 200 OK
{
  "count": 50,
  "results": [
    {
      "id": "payment-uuid",
      "meter_id": "7136c0b3-3341-46b8-b834-8408ccfc72e3",
      "amount": 5000.00,
      "status": "COMPLETED",
      "payment_method": "MPESA",
      "purpose": "TOKEN",
      "created_at": "2026-05-26T10:00:00Z"
    }
  ]
}
```

### Get Payment Detail
```
GET /api/payments/{payment_id}/
Authorization: Bearer {access_token}

Response: 200 OK
{
  "id": "payment-uuid",
  "meter_id": "7136c0b3-3341-46b8-b834-8408ccfc72e3",
  "amount": 5000.00,
  "status": "COMPLETED",
  "phone_number": "+254712345678",
  "mpesa_transaction_id": "LKK123ABC...",
  "created_at": "2026-05-26T10:00:00Z",
  "completed_at": "2026-05-26T10:05:00Z"
}
```

### Initiate Payment
```
POST /api/payments/initiate/
Authorization: Bearer {access_token}
Content-Type: application/json

{
  "meter_id": "7136c0b3-3341-46b8-b834-8408ccfc72e3",
  "amount": 5000.00,
  "phone_number": "0712345678"
}

Response: 200 OK
{
  "payment_id": "payment-uuid",
  "merchant_request_id": "MRK123...",
  "checkout_request_id": "WEB123...",
  "message": "Payment initiated. Please enter M-Pesa PIN"
}
```

### Check Payment Status
```
GET /api/payments/check-status/
Authorization: Bearer {access_token}
Query Params: payment_id=payment-uuid

Response: 200 OK
{
  "payment_id": "payment-uuid",
  "status": "COMPLETED",
  "amount": 5000.00
}
```

### M-Pesa Callback
```
POST /api/payments/callback/
(Webhook endpoint - called by M-Pesa automatically)

Response: 200 OK
{
  "ResultCode": 0,
  "ResultDesc": "The service request has been processed successfully."
}
```

### Payment Stats
```
GET /api/payments/stats/
Authorization: Bearer {access_token}
Query Params: period=monthly

Response: 200 OK
{
  "total_payments": 50000.00,
  "payment_count": 10,
  "avg_payment": 5000.00,
  "pending_payments": 1
}
```

### List Credit Transactions
```
GET /api/payments/transactions/
Authorization: Bearer {access_token}
Query Params: page=1, page_size=20

Response: 200 OK
{
  "count": 100,
  "results": [
    {
      "id": "transaction-uuid",
      "meter_id": "7136c0b3-3341-46b8-b834-8408ccfc72e3",
      "transaction_type": "CREDIT_ADD",
      "amount": 5000.00,
      "balance_before": 500.00,
      "balance_after": 5500.00,
      "created_at": "2026-05-26T10:00:00Z"
    }
  ]
}
```

### List Installment Plans
```
GET /api/payments/installments/plans/
Authorization: Bearer {access_token}

Response: 200 OK
[
  {
    "id": "plan-uuid",
    "meter_id": "7136c0b3-3341-46b8-b834-8408ccfc72e3",
    "total_amount": 10000.00,
    "paid_amount": 5000.00,
    "remaining_amount": 5000.00,
    "installments": 4,
    "paid_installments": 2,
    "status": "ACTIVE"
  }
]
```

### Get Installment Plan Detail
```
GET /api/payments/installments/plans/{meter_id}/
Authorization: Bearer {access_token}

Response: 200 OK
{
  "id": "plan-uuid",
  "meter_id": "7136c0b3-3341-46b8-b834-8408ccfc72e3",
  "total_amount": 10000.00,
  "paid_amount": 5000.00,
  "installments": 4,
  "paid_installments": 2,
  "status": "ACTIVE"
}
```

### Create/Update Installment Plan
```
POST /api/payments/installments/plans/upsert/
Authorization: Bearer {access_token}
Content-Type: application/json

{
  "meter_id": "7136c0b3-3341-46b8-b834-8408ccfc72e3",
  "total_amount": 10000.00,
  "installments": 4
}

Response: 200 OK
{
  "id": "plan-uuid",
  "status": "ACTIVE"
}
```

### Initiate Installment Payment
```
POST /api/payments/installments/initiate/
Authorization: Bearer {access_token}
Content-Type: application/json

{
  "meter_id": "7136c0b3-3341-46b8-b834-8408ccfc72e3",
  "phone_number": "0712345678"
}

Response: 200 OK
{
  "payment_id": "payment-uuid",
  "message": "Installment payment initiated"
}
```

---

## 7. Tokens & Credits

### List Tokens
```
GET /api/tokens/
Authorization: Bearer {access_token}
Query Params: page=1, page_size=20, status=GENERATED

Response: 200 OK
{
  "count": 100,
  "results": [
    {
      "id": "token-uuid",
      "meter_id": "7136c0b3-3341-46b8-b834-8408ccfc72e3",
      "token_code": "123-456-789",
      "value": 5000.00,
      "token_type": "ENERGY",
      "status": "GENERATED",
      "generated_at": "2026-05-26T10:00:00Z",
      "expiry_date": "2026-06-26T10:00:00Z"
    }
  ]
}
```

### Generate Token
```
POST /api/tokens/generate/
Authorization: Bearer {access_token}
Content-Type: application/json

{
  "meter_id": "7136c0b3-3341-46b8-b834-8408ccfc72e3",
  "amount": 5000,
  "token_type": "ENERGY"  // or "TIME"
}

Response: 201 Created
{
  "id": "token-uuid",
  "token_code": "123-456-789",
  "encrypted_payload": "gAAAAABm7bY...encrypted",
  "amount": 5000.00,
  "token_type": "ENERGY",
  "status": "GENERATED",
  "generated_at": "2026-05-26T15:09:00Z",
  "expiry_date": "2026-06-26T15:09:00Z"
}
```

### Apply Token
```
POST /api/tokens/apply/
Authorization: Bearer {access_token}
Content-Type: application/json

{
  "meter_id": "7136c0b3-3341-46b8-b834-8408ccfc72e3",
  "token_code": "123-456-789"
}

Response: 200 OK
{
  "id": "token-uuid",
  "status": "APPLIED",
  "applied_at": "2026-05-26T15:10:00Z",
  "new_balance": 25000.00
}
```

### Verify Token
```
POST /api/tokens/verify/
Authorization: Bearer {access_token}
Content-Type: application/json

{
  "meter_id": "7136c0b3-3341-46b8-b834-8408ccfc72e3",
  "token_code": "123-456-789"
}

Response: 200 OK
{
  "is_valid": true,
  "token_code": "123-456-789",
  "value": 5000.00,
  "token_type": "ENERGY",
  "status": "VALID"
}
```

### Token History
```
GET /api/tokens/{meter_id}/history/
Authorization: Bearer {access_token}
Query Params: page=1, page_size=50

Response: 200 OK
[
  {
    "id": "token-uuid",
    "token_code": "123-456-789",
    "value": 5000.00,
    "status": "APPLIED",
    "generated_at": "2026-05-26T10:00:00Z",
    "applied_at": "2026-05-26T10:30:00Z"
  }
]
```

---

## 8. Analytics & Data Visualization

### Get Meter Analytics
```
GET /api/meters/{meter_id}/analytics/
Authorization: Bearer {access_token}
Query Params: period=monthly  // daily, weekly, monthly, yearly

Response: 200 OK
{
  "meter_id": "7136c0b3-3341-46b8-b834-8408ccfc72e3",
  "serial_number": "MTR-DEFAULT-001",
  "period": "monthly",
  "start_date": "2026-04-26T15:09:00Z",
  "end_date": "2026-05-26T15:09:00Z",
  "total_energy_consumed_kwh": 145.32,
  "avg_daily_consumption": 4.81,
  "peak_power_kw": 12.5,
  "total_tokens_generated": 5,
  "total_token_value": 25000.00,
  "applied_tokens": 4,
  "total_payments": 25000.00,
  "payment_count": 2,
  "current_balance": 500.00,
  "load_connected": true
}
```

### Get Chart Data
```
GET /api/meters/{meter_id}/chart-data/
Authorization: Bearer {access_token}
Query Params: 
  type=power_consumption  // power_consumption, cost, tokens, status
  period=monthly          // daily, weekly, monthly, yearly

Response: 200 OK
{
  "type": "power_consumption",
  "period": "monthly",
  "labels": [
    "2026-05-01T10:30:00Z",
    "2026-05-02T10:30:00Z"
  ],
  "datasets": [
    {
      "label": "Power (W)",
      "data": [1210.00, 1150.00],
      "borderColor": "#FF6384",
      "fill": false
    }
  ]
}
```

### Export Data
```
GET /api/meters/{meter_id}/export/
Authorization: Bearer {access_token}
Query Params:
  format=csv|xlsx|pdf|json  (default: csv)
  start_date=2026-01-01     (default: 90 days ago)
  end_date=2026-05-31       (default: today)
  data_type=all             (optional: power, payments, tokens, load_history)

Response: File download
Content-Type: text/csv or application/vnd.openxmlformats-officedocument.spreadsheetml.sheet or application/pdf
```

---

## 9. Admin Operations

### Admin User Management
```
GET /api/adminops/users/
GET /api/adminops/users/{id}/
POST /api/adminops/users/
PUT /api/adminops/users/{id}/
DELETE /api/adminops/users/{id}/

Authorization: Bearer {admin_token}
```

### Admin Meter Management
```
GET /api/adminops/meters/
GET /api/adminops/meters/{id}/
POST /api/adminops/meters/
PUT /api/adminops/meters/{id}/
DELETE /api/adminops/meters/{id}/

Authorization: Bearer {admin_token}
```

### Admin Payment Management
```
GET /api/adminops/payments/
GET /api/adminops/payments/{id}/
POST /api/adminops/payments/
PUT /api/adminops/payments/{id}/
DELETE /api/adminops/payments/{id}/

Authorization: Bearer {admin_token}
```

### Admin Token Management
```
GET /api/adminops/energy-tokens/
GET /api/adminops/energy-tokens/{id}/
POST /api/adminops/energy-tokens/
PUT /api/adminops/energy-tokens/{id}/
DELETE /api/adminops/energy-tokens/{id}/

Authorization: Bearer {admin_token}
```

### Admin Telemetry Management
```
GET /api/adminops/telemetry-datas/
GET /api/adminops/telemetry-datas/{id}/
POST /api/adminops/telemetry-datas/
PUT /api/adminops/telemetry-datas/{id}/
DELETE /api/adminops/telemetry-datas/{id}/

Authorization: Bearer {admin_token}
```

### Admin Alerts Management
```
GET /api/adminops/meter-alerts/
GET /api/adminops/meter-alerts/{id}/
POST /api/adminops/meter-alerts/
PUT /api/adminops/meter-alerts/{id}/
DELETE /api/adminops/meter-alerts/{id}/

Authorization: Bearer {admin_token}
```

### Admin Diagnostics Management
```
GET /api/adminops/device-diagnostics/
GET /api/adminops/device-diagnostics/{id}/
POST /api/adminops/device-diagnostics/
PUT /api/adminops/device-diagnostics/{id}/
DELETE /api/adminops/device-diagnostics/{id}/

Authorization: Bearer {admin_token}
```

---

## 10. Global Endpoints

### Comprehensive Statistics
```
GET /api/stats/comprehensive/
Authorization: Bearer {access_token}

Response: 200 OK
{
  "total_users": 1000,
  "total_meters": 2500,
  "total_energy_consumed": 50000.00,
  "total_revenue": 500000.00,
  "active_load_connections": 2400,
  "average_balance": 1250.00
}
```

### API Documentation
```
GET /swagger/        # Interactive Swagger UI
GET /redoc/          # ReDoc documentation
```

---

## Authentication & Status Codes

### Required Headers
```
Authorization: Bearer {access_token}
Content-Type: application/json
```

### Status Codes
| Code | Meaning |
|------|---------|
| 200 | Success |
| 201 | Created |
| 400 | Bad Request |
| 401 | Unauthorized |
| 403 | Forbidden |
| 404 | Not Found |
| 500 | Server Error |

### Error Response Format
```json
{
  "error": "Description of error"
}
```

---

## Quick Start Examples

### Login & Get Data
```bash
# 1. Login
TOKEN=$(curl -X POST http://localhost:8000/api/users/login/ \
  -H "Content-Type: application/json" \
  -d '{"email":"user@example.com","password":"password"}' \
  | jq -r '.access')

# 2. Get meters
curl -X GET http://localhost:8000/api/meters/ \
  -H "Authorization: Bearer $TOKEN"

# 3. Get meter analytics
curl -X GET "http://localhost:8000/api/meters/{meter_id}/analytics/?period=monthly" \
  -H "Authorization: Bearer $TOKEN"

# 4. Switch load ON
curl -X POST http://localhost:8000/api/meters/{meter_id}/load/on/ \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"reason":"User requested"}'

# 5. Export data
curl -X GET "http://localhost:8000/api/meters/{meter_id}/export/?format=csv" \
  -H "Authorization: Bearer $TOKEN" \
  -o meter_data.csv
```

---

**Last Updated:** 2026-05-26  
**API Version:** 1.0  
**Status:** Production Ready ✅

# 1) Botdan olingan kod bilan kirish
POST http://127.0.0.1:8000/api/v1/auth/telegram-otp/
Content-Type: application/json
{
    "code": "12345"
}

HTTP 200
[Captures]
access: jsonpath "$.access"

# 2) Olingan token bilan monitor yaratish
POST http://127.0.0.1:8000/api/v1/monitors/
Authorization: Bearer {{access}}
Content-Type: application/json
{
    "name": "Google",
    "url": "https://www.google.com",
    "schedule": "*/5 * * * *"
}

HTTP 201

# 3) Monitorlar ro'yxati
GET http://127.0.0.1:8000/api/v1/monitors/
Authorization: Bearer {{access}}

HTTP 200

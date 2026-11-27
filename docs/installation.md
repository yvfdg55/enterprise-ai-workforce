# Installation

## المتطلبات

- Docker وDocker Compose.
- مفاتيح الخدمات المطلوبة محليًا فقط.
- نسخة من `.env.example` باسم `.env`.

## التشغيل

```bash
cp .env.example .env
docker compose up -d
```

راجع ملفات `config/` قبل ربط أي نظام إنتاجي، ولا تضع الأسرار داخل Git.

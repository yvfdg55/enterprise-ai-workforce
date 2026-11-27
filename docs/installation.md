# Installation

## المتطلبات

- Docker وDocker Compose.
- مفاتيح الخدمات المطلوبة محليًا فقط.
- نسخة من `.env.example` باسم `.env`.

## إعداد البيئة

أنشئ ملف البيئة المحلي واضبط صلاحياته قبل إضافة كلمات المرور ومفاتيح API. لا تضع القيم الحقيقية في `.env.example` ولا ترفع ملف `.env` إلى Git.

```bash
cp .env.example .env
chmod 600 .env
```

عدّل كلمات المرور ومفاتيح API أولًا، ثم تحقق من ملف Compose وشغّل الخدمات:

```bash
docker compose config
docker compose up -d
docker compose ps
```

## تحميل نموذج الذكاء المحلي

بعد التأكد من أن حاوية Ollama تعمل، حمّل النموذج المحلي المعتمد:

```bash
docker exec -it eaw-ollama ollama pull qwen3:8b
```

يمكن التحقق من النماذج المحملة بالأمر التالي:

```bash
docker exec -it eaw-ollama ollama list
```

لتشغيل النموذج تفاعليًا واختباره من داخل حاوية Ollama:

```bash
docker exec -it eaw-ollama \
  ollama run qwen3:8b
```

راجع ملفات `config/` قبل ربط أي نظام إنتاجي، ولا تضع الأسرار داخل Git. قبل الإنتاج، استبدل كلمات المرور التجريبية وثبّت إصدارات صور الخدمات بعد اختبارها.

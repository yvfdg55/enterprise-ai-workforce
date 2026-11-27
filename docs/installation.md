# Installation

## المتطلبات

- Docker وDocker Compose.
- Git.
- مفاتيح الخدمات المطلوبة محليًا فقط.
- نسخة من `.env.example` باسم `.env`.

## الإعداد الآلي الموصى به

لتنفيذ خطوات التثبيت والتشغيل دفعة واحدة، استخدم السكربت القابل لإعادة التشغيل. يفحص Git وDocker وDocker Compose، ويثبت ما ينقص على Ubuntu/Debian، وينشئ `.env` بصلاحيات `600`، ويستنسخ Paperclip، ويتحقق من Compose، ويشغل الخدمات، ثم يحمّل نموذج `qwen3:8b`:

```bash
chmod +x scripts/bootstrap.sh
./scripts/bootstrap.sh
```

يمكن إعادة تشغيل السكربت بأمان. إذا كانت الأدوات مثبتة فلن يعيد تثبيتها، وإذا كان `.env` موجودًا فلن يستبدله. يتم توليد كلمة مرور قاعدة بيانات عشوائية فقط عندما تكون القيمة ما زالت `CHANGE_TO_LONG_RANDOM_SECRET`.

للتشغيل دون بعض الخطوات الاختيارية:

```bash
SKIP_PAPERCLIP=1 ./scripts/bootstrap.sh
SKIP_MODEL_PULL=1 ./scripts/bootstrap.sh
SKIP_DOCKER_INSTALL=1 ./scripts/bootstrap.sh
```

يدعم التثبيت التلقائي للحزم نظام Ubuntu/Debian. في الأنظمة الأخرى، ثبّت Git وDocker وDocker Compose يدويًا ثم استخدم `SKIP_DOCKER_INSTALL=1`.

## إعداد منصة Paperclip يدويًا

استنسخ مستودع Paperclip في بيئة العمل المحلية ثم ادخل إلى مجلده:

```bash
git clone https://github.com/paperclipai/paperclip.git
cd paperclip
```

راجع إعدادات المنصة قبل ربطها بمستودع Enterprise AI Workforce.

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

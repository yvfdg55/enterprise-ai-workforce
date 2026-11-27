# Installation

## المتطلبات

- Docker وDocker Compose.
- Git.
- مفاتيح الخدمات المطلوبة محليًا فقط.
- نسخة من `.env.example` باسم `.env`.

## الإعداد الآلي الموصى به

لتنفيذ خطوات التثبيت والتشغيل دفعة واحدة، استخدم السكربت المناسب لنظام التشغيل. يفحص Git وDocker وDocker Compose، ويثبت ما ينقص، وينشئ `.env`، ويستنسخ Paperclip، ويتحقق من Compose، ويشغل الخدمات، ثم يحمّل نموذج `qwen3:8b`.

### Linux وmacOS

```bash
chmod +x scripts/bootstrap.sh
./scripts/bootstrap.sh
```

يدعم سكربت Bash توزيعات Linux الشائعة عبر مدير الحزم المتاح (`apt`, `dnf`, `yum`, `pacman`, أو `apk`) ويدعم macOS عبر Homebrew وDocker Desktop. يمكن إعادة تشغيله بأمان؛ فإذا كانت الأدوات مثبتة فلن يعيد تثبيتها، وإذا كان `.env` موجودًا فلن يستبدله. يتم توليد كلمة مرور قاعدة بيانات عشوائية فقط عندما تكون القيمة ما زالت `CHANGE_TO_LONG_RANDOM_SECRET`.

### Windows PowerShell

شغّل PowerShell من مجلد المستودع:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
.\scripts\bootstrap.ps1
```

يستخدم السكربت WinGet لتثبيت Git وDocker Desktop عند الحاجة، ثم يبدأ Docker Desktop وينفذ بقية الخطوات. يتطلب Windows 10/11 توفر WinGet، ويمكن تثبيت Docker Desktop يدويًا إذا لم يكن WinGet متاحًا.

للتشغيل دون بعض الخطوات الاختيارية:

```bash
SKIP_PAPERCLIP=1 ./scripts/bootstrap.sh
SKIP_MODEL_PULL=1 ./scripts/bootstrap.sh
SKIP_DOCKER_INSTALL=1 ./scripts/bootstrap.sh
```

وفي Windows:

```powershell
.\scripts\bootstrap.ps1 -SkipPaperclip
.\scripts\bootstrap.ps1 -SkipModelPull
.\scripts\bootstrap.ps1 -SkipDockerInstall
```

إذا كان النظام لا يطابق هذه المنصات، ثبّت Git وDocker وDocker Compose يدويًا ثم نفذ خطوات الإعداد الموجودة أدناه.

## إعداد منصة Paperclip يدويًا

استنسخ مستودع Paperclip في بيئة العمل المحلية ثم ادخل إلى مجلده:

```bash
git clone https://github.com/paperclipai/paperclip.git
cd paperclip
pnpm install
pnpm dev
```

وبديلًا عن التشغيل المحلي عبر `pnpm dev`، يمكن تشغيل Paperclip باستخدام Docker Compose من داخل مجلد Paperclip:

```bash
docker compose -f docker/docker-compose.yml up --build
```

استخدم طريقة تشغيل واحدة فقط في كل مرة؛ لا تشغّل `pnpm dev` وCompose معًا إذا كانا يستخدمان المنافذ نفسها.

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

## تشغيل بيئة النشر

توجد ملفات النشر المعزولة داخل `deployment/`. شغّلها من مجلد `deployment` حتى تُستخدم ملفات Caddy وتهيئة النشر الصحيحة:

```bash
cd deployment
cp .env.example .env
chmod 600 .env
# عدّل PAPERCLIP_IMAGE وQDRANT_IMAGE وOLLAMA_IMAGE وCADDY_IMAGE والأسرار أولًا
docker compose config
docker compose --profile local-ai up -d --build
./scripts/healthcheck.sh
```

يستخدم النشر Paperclip بوضع مصادق عليه، ويعرض Caddy على النطاق الموجود في `DOMAIN` والمنفذين `80` و`443`. يوجّه Caddy الطلبات العامة إلى Paperclip فقط، بينما تبقى LangGraph داخل شبكة `backend` ولا تُعرّض مباشرة للإنترنت. ملف Ollama يستخدم profile باسم `local-ai`؛ احذف `--profile local-ai` إذا كان النشر يعتمد على مزودي النماذج السحابيين فقط.

لإنشاء نسخة احتياطية مضغوطة من قاعدة البيانات:

```bash
./scripts/backup.sh
```

تُحفظ النسخ في `deployment/backups/`، وهذا المسار مستثنى من Git.

يتضمن Compose خدمة LangGraph المستقلة باسم `eaw-langgraph`، وتُبنى تلقائيًا من `runtime/langgraph/`. لاختبار نقطة الصحة محليًا:

```bash
curl http://127.0.0.1:18000/health
```

لتنفيذ سير عمل مالي تجريبي:

```bash
curl -X POST http://127.0.0.1:18000/workflows/financial-review \
  -H 'Content-Type: application/json' \
  -d '{"company_id":"company-a","input":{}}'
```

يرسل Paperclip المهام إلى LangGraph، بينما تبقى النتائج استشارية وتتطلب موافقة بشرية وفق `config/approval-policy.yaml`.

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

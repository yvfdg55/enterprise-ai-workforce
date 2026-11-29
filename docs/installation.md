# Installation

## المتطلبات

- Docker وDocker Compose.
- Git.
- مفاتيح الخدمات المطلوبة محليًا فقط.
- نسخة من `.env.example` باسم `.env`.

## تشغيل محلي سريع للتجربة فقط

السكربتات التالية مخصصة لبيئة تطوير محلية. قد تثبت Docker على الجهاز وتشغّل Compose الموجود في جذر المستودع. لا تستخدمها كنشر إنتاجي؛ فهي لا تضبط النطاق أو صور الخدمات ببصمات ثابتة ولا تنشئ شركات أو وكلاء Paperclip داخل المنصة.

### Linux وmacOS

```bash
chmod +x scripts/bootstrap.sh
./scripts/bootstrap.sh
```

يدعم سكربت Bash مديري الحزم الشائعين في Linux وHomebrew على macOS. قد يستخدم Linux برنامج التثبيت الرسمي لـDocker عند غيابه. إذا كان `.env` موجودًا فلن يستبدله، لكن قد تُحمّل الخدمة نموذج Ollama محليًا بعد التشغيل.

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

## إعداد البيئة المحلية

هذا القسم خاص بـCompose المحلي في جذر المستودع، وليس بإعداد `deployment/`. لا تضع القيم الحقيقية في `.env.example` ولا ترفع ملف `.env` إلى Git.

```bash
cp .env.example .env
chmod 600 .env
```

بعد إضافة كلمة مرور محلية قوية، تحقق من Compose وشغّل خدمات التطوير:

```bash
docker compose config
docker compose up -d
docker compose ps
```

تعرض واجهة EAW Console محليًا على `http://127.0.0.1:18080`، ويمرر خادم الواجهة `/api/*` إلى بوابة EAW على الشبكة الداخلية. افتراضيًا `EAW_DEMO_MODE=false` وتكون بيانات الأعمال مغلقة. لعرض بيانات اصطناعية فقط، اضبط `EAW_DEMO_MODE=true` في `.env` قبل التشغيل؛ القرارات في هذا الوضع محاكاة داخل الذاكرة ولا تنفذ أي إجراء. لا تستخدم وضع Demo مع بيانات حقيقية.

## تشغيل بيئة النشر

توجد ملفات النشر المعزولة داخل `deployment/`. شغّلها من مجلد `deployment` حتى تُستخدم ملفات Caddy وتهيئة النشر الصحيحة:

```bash
cd deployment
./scripts/prepare-env.sh
# اضبط DOMAIN وPAPERCLIP_DOMAIN وPAPERCLIP_PUBLIC_URL وصور التشغيل والبناء على قيم حقيقية ومثبتة
./scripts/preflight.sh
docker compose config
docker compose --profile local-ai up -d --build
./scripts/healthcheck.sh
```

يقدم Caddy واجهة EAW Console على `https://DOMAIN`، ويمرر `/api/*` إلى API Gateway، ويقدم واجهة Paperclip على المضيف المنفصل `https://PAPERCLIP_DOMAIN`. يتطلب ذلك اسمي DNS خاصين يشيران إلى المضيف نفسه. يبقى Paperclip بوضع مصادق عليه وLangGraph داخليًا على شبكة `backend`. هذه الشبكة وحدها لا تجعل نقطة Caddy خاصة؛ قيّد المنفذين بجدار ناري أو VPN وقائمة سماح قبل ربط نطاق عام. ملف Ollama يستخدم profile باسم `local-ai`؛ احذف `--profile local-ai` إذا كان النشر يعتمد على مزودي النماذج السحابيين فقط. يجب توفير بصمات SHA-256 مختبرة لكل صور التشغيل والبناء.

`EAW_DEMO_MODE=false` هو الإعداد الافتراضي؛ في هذه الحالة يظل API الخاص ببيانات الأعمال مغلقًا (503) إلى حين تنفيذ وربط هوية موثوقة وموائم Paperclip واختبارهما. يمكن تشغيل وضع العرض الاصطناعي فقط بضبط `EAW_DEMO_MODE=true` في البيئة، وعندها تظهر بيانات توضيحية موسومة ومحاكاة موافقة داخل الذاكرة. لا تستخدم Demo مع بيانات أو حسابات حقيقية، ولا تعتبر تشغيل الواجهة دليلًا على اتصال التكاملات.

لاختبار صحة Paperclip وEAW Console والبوابة عبر النطاقين المُعدّين:

```bash
./scripts/healthcheck.sh
```

لإنشاء نسخة متناسقة، يوقف السكربت الخدمات التي تكتب بيانات مؤقتًا، ثم يحفظ قاعدة البيانات وبيانات Paperclip وفهرس المعرفة وRedis. يعيد تشغيل الخدمات التي كانت تعمل قبل النسخ. تُحفظ النسخ في `deployment/backups/` بصلاحيات مقيدة، وهذا المسار مستثنى من Git.

```bash
./scripts/backup.sh
```

استعادة النسخة تستبدل قاعدة البيانات والبيانات الدائمة الحالية، لذلك تتطلب مسار النسخة وخيار تأكيد صريح:

```bash
./scripts/restore.sh ./backups/<timestamp> --confirm
./scripts/healthcheck.sh
```

احتفظ بنسخة آمنة من `deployment/.env` منفصلة عن Git؛ فهي تحتوي مفاتيح التوقيع وكلمات المرور اللازمة لاستعادة الخدمة، ولا ترفعها إلى المستودع.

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

ملف `config/approval-policy.yaml` يصف السياسة المطلوبة فقط؛ لا يُفعّل الموافقات داخل Paperclip تلقائيًا، ولم يُختبر تكامل LangGraph مع API الخاص بـPaperclip بعد.

## إنشاء وكلاء Paperclip بعد تهيئة المنصة

تحدد قوالب `agents/company-a.yaml` النموذج `openai/gpt-5.2-codex` كقيمة إعداد فقط؛ لا يضيف ذلك مفتاح API أو اتصالًا بمزود. يتطلب `--apply` عنوان Paperclip ورمز Board API صالحًا ومعرّف شركة موجودًا. أما المعاينة دون `--apply` فلا تتصل بـPaperclip ولا تحتاج بيانات دخوله.

```bash
export PAPERCLIP_BASE_URL="https://<your-private-hostname>"
export PAPERCLIP_COMPANY_ID="<existing-company-id>"
export PAPERCLIP_TOKEN="<board-api-token>"
# معاينة فقط — لا تنشئ وكلاء ولا تتصل بـPaperclip
python3 ../bootstrap/create_agents.py --config ../agents/company-a.yaml
# التطبيق بعد مراجعة المعاينة والتأكد من الهدف
python3 ../bootstrap/create_agents.py --config ../agents/company-a.yaml --apply
```

يعطّل Bootstrap نبضات الوكلاء (`heartbeat.enabled=false`) ويطلب إيقاف كل وكيل فور إنشائه؛ ويتحقق من رد Paperclip بأن حالته `paused`. عند إعادة التشغيل، تمنع `metadata.templateId` التكرار، وتُوقف القوالب المطابقة غير المتوقفة لاستكمال تطبيق سابق انقطع. الوكلاء الموجودون بلا علامة القالب — مثل وكيل عام قائم — لا يُعدّلون.

لا يربط اختيار النموذج مزودًا ولا يثبت أن التنفيذ يعمل. يجب إعداد OpenCode/Runner وبيانات اتصال المزود واختبارها منفصلًا قبل استئناف أي وكيل؛ هذه المتطلبات غير مثبتة في بيئة التطوير الحالية.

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

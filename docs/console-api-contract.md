# عقد EAW Console API

تستخدم الواجهة طلبات same-origin إلى بوابة FastAPI الموجودة في `runtime/api/`. لا توجد بيانات Demo مخزنة في الواجهة ولا انتقال تلقائي إلى بيانات تجريبية عند انقطاع API. تعرض الواجهة حالة عدم الاتصال بدل اختلاق بيانات.

## غلاف الاستجابة

تستخدم الاستجابات الناجحة الغلاف التالي:

```json
{
  "mode": "demo",
  "source": { "name": "synthetic_demo_fixtures", "id": "optional", "checkedAt": "ISO-8601 timestamp" },
  "integrations": {
    "paperclip": { "status": "not_configured", "reason": "..." }
  },
  "data": {}
}
```

`mode` إما `demo` أو `live`. حالة التكامل من `ready` أو `degraded` أو `unavailable` أو `not_configured`. لا تعد الواجهة أي وظيفة جاهزة في Live ما لم ترجع API الحالة `ready` صراحة. الاستجابة الصحية تتضمن `data.status` بقيمة `ok` أو `degraded`.

## نقاط القراءة

- `GET /api/v1/health` — حالة البوابة والتكاملات دون كشف قيم إعداد أو أسرار.
- `GET /api/v1/dashboard` — `data.metrics` وموجز النشاط والتنبيهات التي أعادها الخادم فقط.
- `GET /api/v1/companies`, `/api/v1/agents`, `/api/v1/tasks`, `/api/v1/approvals`, `/api/v1/audit` — عناصر القراءة داخل `data.items`.

تُطلب النقاط السبع بصورة مستقلة؛ فشل نقطة واحدة يظهر كحالة غير متاحة. إذا فشل فحص الصحة، لا تستخدم الواجهة بيانات محلية بديلة.

## وضع Demo

فعّل `EAW_DEMO_MODE=true` صراحةً لعرض بيانات اصطناعية فقط. يعرض Gateway نطاقًا ثابتًا لشركة `company-a` ولا يسمح لطلب العميل بتوسيعه إلى شركة أخرى. الشركات المخططة والوكلاء القوالب تحمل حالات `planned` و`template` و`not_deployed`، ولا تمثل سجلات Paperclip حقيقية.

يمكن إرسال قرار محاكاة فقط إلى:

`POST /api/v1/approvals/{id}/decision`

```json
{ "decision": "approve", "simulation": true }
```

أو استخدم `decision: "reject"`. التغيير داخل الذاكرة فقط، وموسوم `simulation_only`; لا يستدعي Paperclip أو Runner ولا ينفذ أي إجراء أعمال.

## وضع Live

`EAW_DEMO_MODE=false` هو الافتراضي. لا يتوفر حاليًا مصدر هوية موثوق أو موائم Paperclip متحقق منه؛ لذلك ترجع مسارات الأعمال `503` بدل قبول هوية أو نطاق شركة يرسله العميل. نقاط الإنشاء وتعديل الشركات والوكلاء والمهام والمزودين، وإدارة المستخدمين والأسرار، غير منفذة في هذه النسخة.

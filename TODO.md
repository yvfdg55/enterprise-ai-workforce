# TODO — EAW Control Center

- [x] إضافة API Hub بكتالوج نقاط القراءة، النطاق، فحص GET، معاينة الاستجابة، ونسخ curl.
- [x] الحفاظ على وسم Demo/Live والحواجز التي تمنع العمليات الوهمية.
- [x] دعم RTL/LTR والوضعين الداكن والفاتح داخل API Hub.
- [ ] إضافة backend contracts لإدارة الشركات والوكلاء والمهام مع OIDC وtenant authorization. (الوكلاء منفذون؛ الشركات والمهام تنتظر عقود upstream موثوقة.)
- [x] إضافة عقود إنشاء وإيقاف الوكلاء مع OIDC وtenant authorization وIdempotency وAudit وconfirmation إلزامي.
- [x] ربط Console بعمليات إنشاء وإيقاف الوكلاء الحية مع تأكيد صريح ووسم المصدر المباشر.
- [x] إضافة دخول Console عبر OIDC Authorization Code + PKCE/S256، وإرسال access token إلى API على نفس النطاق فقط، ومنع عرض Live عند غياب إعداد OIDC.
- [x] إعداد Keycloak realm وCompose Staging بقاعدة منفصلة، audience ومطالبات `roles`/`company_ids`، وTLS عبر Caddy مع حصر `/admin` بعنوان موثوق.
- [ ] تشغيل Keycloak على مضيف Staging فعلي، وإنشاء مستخدم اختبار، والتحقق من redirect/login/logout ورفض غير المصادق (401) وخارج نطاق الشركة (403) وقراءة النطاق المصرح فقط.
- [ ] إضافة Workflow Studio لتشغيل workflows المسموح بها مع approval gates.
- [ ] إضافة Knowledge Explorer لعمليات ingestion وsearch وtenant filter.
- [ ] إضافة Security Center للصلاحيات والجلسات وJWKS وحالة rate limit.
- [ ] تنفيذ اختبارات تكامل وواجهة وصلاحيات على Staging حقيقي قبل تفعيل live controls.

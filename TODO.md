# TODO — EAW Control Center

- [x] إضافة API Hub بكتالوج نقاط القراءة، النطاق، فحص GET، معاينة الاستجابة، ونسخ curl.
- [x] الحفاظ على وسم Demo/Live والحواجز التي تمنع العمليات الوهمية.
- [x] دعم RTL/LTR والوضعين الداكن والفاتح داخل API Hub.
- [ ] إضافة backend contracts لإدارة الشركات والوكلاء والمهام مع OIDC وtenant authorization. (الوكلاء منفذون؛ الشركات والمهام تنتظر عقود upstream موثوقة.)
- [x] إضافة عقود إنشاء وإيقاف الوكلاء مع OIDC وtenant authorization وIdempotency وAudit وconfirmation إلزامي.
- [x] ربط Console بعمليات إنشاء وإيقاف الوكلاء الحية مع تأكيد صريح ووسم المصدر المباشر.
- [ ] إضافة Workflow Studio لتشغيل workflows المسموح بها مع approval gates.
- [ ] إضافة Knowledge Explorer لعمليات ingestion وsearch وtenant filter.
- [ ] إضافة Security Center للصلاحيات والجلسات وJWKS وحالة rate limit.
- [ ] تنفيذ اختبارات تكامل وواجهة وصلاحيات على Staging حقيقي قبل تفعيل live controls.

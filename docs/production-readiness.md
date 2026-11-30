# Production Readiness Blueprint

هذا المستودع لا يصبح إنتاجيًا بمجرد تشغيل Docker Compose. الإصدار الإنتاجي يجب أن يمر عبر بيئات `dev -> staging -> production`، وأن تبقى بيانات الشركات الحقيقية مغلقة حتى اجتياز بوابات الجاهزية.

## المرجع المعتمد

- **Identity:** مُعدّ Keycloak لبيئة Compose Staging عبر [`deployment/keycloak/README.md`](../deployment/keycloak/README.md)، مع Console Authorization Code + PKCE ومطالبات `sub` و`roles` و`company_ids`. لم يُشغّل إعداد Staging على مضيف حقيقي ولم تُختبر جلسة دخول فعلية بعد؛ لا تعتبر إعداد المستودع تفعيلًا للهوية.
- **Runtime:** Kubernetes مُدار في الإنتاج، مع Docker Compose للاستضافة المحلية وStaging الصغيرة.
- **Data:** PostgreSQL مُدار مع TLS ونسخ PITR، Redis مُدار، وQdrant مُدار أو عنقود خاص.
- **Secrets:** مدير أسرار/KMS؛ لا تُمرر أسرار الإنتاج من ملفات `.env`.
- **Observability:** OpenTelemetry إلى منصة مركزية، مع مقاييس وlogs منظمة وتنبيهات.
- **Network:** نطاق Console خاص، وPaperclip خاص، وLangGraph غير منشور للعامة، مع NetworkPolicy وWAF/VPN.

## بوابات لا بد من اجتيازها

1. مصادقة OIDC والتحقق من `iss`, `aud`, `exp`, `sub` وتوقيع JWT.
2. تفويض tenant من claims موثوقة؛ يمنع قبول `company_id` كبديل عن هوية المستخدم.
3. LangGraph داخلي فقط، ولا يقبل استدعاءً مباشرًا من الإنترنت.
4. ربط Paperclip بعقد API مثبت الإصدار واختبارات contract.
5. تخزين دائم للتدقيق والموافقات مع `actor`, `tenant`, `correlation_id`, `decision`, ووقت UTC.
6. Rate limits، حدود حجم الطلب، مهلات، idempotency، وإعادة محاولة محدودة.
7. فحص صور Docker والاعتماديات وSBOM وتوقيع artifacts.
8. نسخ احتياطي مشفر، اختبار استعادة دوري، وقياس RPO/RTO.
9. اختبار staging ببيانات اصطناعية واختبار اختراق قبل فتح أي بيانات حقيقية.
10. إطلاق تدريجي: وكيل استشاري واحد، شركة واحدة، ثم توسيع النطاق بعد مراقبة النتائج.

## متغيرات الهوية القياسية

```text
EAW_OIDC_ISSUER_URL=https://issuer.example.com/realms/eaw
EAW_OIDC_AUDIENCE=eaw-api
EAW_OIDC_JWKS_URL=https://issuer.example.com/realms/eaw/protocol/openid-connect/certs
EAW_OIDC_COMPANY_CLAIM=company_ids
EAW_OIDC_ROLES_CLAIM=roles
EAW_REQUIRE_AUTH=true
```

لا تكفي هذه المتغيرات وحدها؛ يجب ربطها بمكتبة تحقق JWT وبمصدر claims موثوق واختبارها في Staging. إعداد Keycloak في Compose يحدد JWKS على العنوان الداخلي `http://keycloak:8080/realms/eaw/protocol/openid-connect/certs`، بينما يبقى `iss` عامًا خلف TLS.

## قرار النشر

يُمنع اعتبار `EAW_DEMO_MODE=true` وضع إنتاج. وضع Demo للعرض فقط، ولا يجوز ربطه ببيانات حقيقية. يحتوي المستودع الآن على تحقق OIDC وواجهة دخول وإعداد Keycloak لـStaging، لكن ذلك لم يُختبر على مضيف Staging حقيقي. كما أن معظم مسارات بيانات الأعمال ما زالت مغلقة عمدًا (`503`) حتى اكتمال موائم Paperclip والتدقيق الدائم واختبارات التكامل؛ لا تفتح بيانات حقيقية بناءً على نجاح بناء الواجهة أو ملف Compose.

## ترتيب التنفيذ

1. الهوية والتفويض والعزل.
2. قاعدة البيانات والتدقيق الدائم.
3. موائم Paperclip/Runner وسير الموافقات.
4. البحث المعرفي مع تطبيق tenant filter قبل الاسترجاع.
5. observability وrate limiting وواجهات readiness.
6. CI/CD وسلسلة الإمداد والنسخ والاستعادة.
7. Staging ثم Pilot محدود ثم Production.

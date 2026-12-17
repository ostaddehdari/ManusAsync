# بازبینی پروپوزال و پوشش نسخه نامزد
این ماتریس «توسعه و آزمون آفلاین» است، نه پذیرش واقعی محصول. وضعیت رسمی از state.json و لاگ‌ها در deployment-center گرفته می‌شود. ۱۶ تسک done تاریخی و ۴ تسک blocked تا تکمیل معیار واقعی؛ هیچ درصد آمادگی production از این تعداد استنتاج نمی‌شود.

| تسک | بررسی قابلیت و شاهد | وضعیت/محدودیت |
|---|---|---|
| S01-W01-T01 | قرارداد typed Async، MockProvider و fixture مصنوعی؛ unit tests | توسعه پاس |
| S01-W02-T01 | آداپتور رسمی v2، گیت opt-in، بررسی پاسخ نامعتبر و عدم بازپخش HAR | BLOCKED: حساب/entitlement و متن واقعی |
| S02-W01-T01 | Django/React/CI، health و readiness | توسعه پاس |
| S02-W02-T01 | migrations 0001–0004، محدودیت‌های رابطه‌ای، PostgreSQL و restore ایزوله | توسعه پاس؛ restore مقصد باقی |
| S03-W01-T01 | session، CSRF، rate limit، تعلیق و عضویت؛ reset token یک‌بارمصرف | توسعه پاس؛ SMTP واقعی و دعوت ایمیلی مستقل باقی |
| S03-W02-T01 | رابط فارسی RTL، auth موبایل و keyboard regression | توسعه پاس؛ WCAG 2.2 AA مستقل تأیید نشده |
| S04-W01-T01 | حساب، revoke، رمزنگاری credential، capability و زمان check؛ اصلاح race اتصال mock | توسعه پاس؛ اتصال و credit واقعی نامعلوم |
| S04-W02-T01 | digest، چند کلید مستقل، scope/expiry و لغو؛ بازبینی مجوز قبل dispatch | توسعه پاس |
| S05-W01-T01 | claim اتمیک، lease، cursor، idempotency و جلوگیری از retry مبهم؛ کنترل مجوز صف | توسعه پاس؛ needs_input فعال/upstream reconciliation نیاز قرارداد واقعی |
| S05-W02-T01 | quota concurrent و mock execution؛ مدل نامعتبر رد می‌شود | توسعه پاس با استثنای گیت واقعی؛ اعتبار upstream نامعلوم |
| S06-W01-T01 | متن فارسی مصنوعی، follow-up، پروژه و جستجوی عنوان، صفحه‌بندی و بازیابی خروجی | توسعه پاس؛ زمینه واقعی، streaming upstream و مدل‌های واقعی هنوز unsupported |
| S06-W02-T01 | فایل خصوصی، پیش‌نمایش passive صوت/تصویر با کنترل مالکیت، scoped attachment، اسکن ClamAV واقعی CI، بایگانی غیرمخرب و export صفحه | BLOCKED: امضاهای عملیاتی، retention تصویب‌شده/زمان‌بندی واقعی، رسانه واقعی |
| S07-W01-T01 | OpenAPI 3.0.3، پوشش مسیرهای نسخه‌دار و bodyها، key scope/idempotency | توسعه پاس؛ مثال‌های Swagger در HTTPS مقصد باقی |
| S07-W02-T01 | opt-in webhook با امضا، bounded retry و SSRF rejection | توسعه پاس؛ مقصد webhook واقعی disabled |
| S08-W01-T01 | dashboard، account/project/chat/settings، responsive | توسعه پاس؛ UX مستقل و پوشش همه edge caseها باقی |
| S08-W02-T01 | admin، user suspend/quota/audit و کلیدهای masked، لغو و CSV metadata | توسعه پاس؛ chart/time-series و فیلتر گسترده جزئیات فاز تکمیلی |
| S09-W01-T01 | تست منفی امنیت، dependency audits، lint/build؛ عدم dispatch پس از revoke | توسعه پاس؛ تست نفوذ مستقل باقی؛ پوشش خطی Backend بدون migrations حدود ۸۸٪ و کتابخانه provider حدود ۹۱٪ با فیک/آفلاین؛ پوشش شاخه‌ها و عملیات واقعی جداگانه |
| S09-W02-T01 | benchmark تاریخی 20 نفر، p95 حدود 317ms محلی؛ manus_status aggregate | توسعه پاس؛ SLO ماهانه، alert و ظرفیت واقعی هنوز اندازه‌گیری نشده |
| S10-W01-T01 | Docker/DB/Worker/Web healthy، backup و restore مصنوعی، راهنمای preflight/TLS | BLOCKED: انتساب میزبان، inventory، مسیر 404 و HTTPS مقصد |
| S10-W02-T01 | چرخهٔ واقعی Docker rollback/forward در Runner با دادهٔ مصنوعی؛ اسکریپت مشروط و runbook | BLOCKED: release/rollback مقصد، live gate و non-disruption |

## پوشش الزام‌ها و خارج از ادعای تکمیل
- FR-001/002/008/009/011/012/014/018: هسته auth، RBAC، key، API، admin، داشبورد، quota و audit پیاده و آزمون منفی موجود؛ ارتقا/نقش‌های سفارشی، tenant penetration مستقل و export سراسری داده هنوز scope توسعه تکمیلی.
- FR-003/004/007/017: واقعیت اتصال، مدل و media در حساب مجاز باید تست و در صورت عرضه رسمی تکمیل شود. Mock نتیجهٔ ساختگی برای تست است، نه خروجی واقعی.
- FR-005/006/015: تاریخچه و async job، SSE snapshot/cursor و بازیابی pre-dispatch وجود دارد؛ full live follow-up/cancel/needs_input/stream/reconciliation و circuit breaker upstream مستقل تأیید/تکمیل نشده‌اند. UNKNOWN خودکار دوباره ارسال نمی‌شود.
- FR-010: پوشش مسیرها/ساختار OpenAPI آزمون می‌شود؛ contract کامل response هر endpoint و عملیات live staging مستقل باقی است.
- FR-013/019: MIME/size، quarantine و scoped files، حذف منطقی و dry-run/purgeِ فایل حذف‌شده، archive و export صفحات وجود دارد؛ auto-retention همه نوع داده، سیاست و export کامل یکپارچه باقی‌اند.
- FR-016/020: وبهوک opt-in و تنظیم quota/status پایه؛ برند/زبان نسخه‌دار، فیلتر و تنظیمات گسترده پیشنهادی جزو تکمیل UI بعدی، نه پذیرش قطعی MVP.
- NFR-001/002/003/004، SEC-001..003، DATA-001، OPS-001/002: تست محلی بار، TLS محلی تاریخی، کنترل auth/secret و PostgreSQL، restore و rollback CI موجود؛ SLO/RPO/RTO واقعی، backup رمزنگاری و offsite، مانیتور، WCAG و review مستقل نیاز محیط/زمان/تصمیم دارند. هیچ ادعای گواهینامه امنیت یا production readiness نیست.

## تصمیم‌های بازبینی
حساب زنده خاموش، پیش‌نمایش فقط رسانه passive خروجی و حذف منطقی صریح، scanner fail-closed، archive غیرمخرب، خروجی JSON صفحه‌ای و CSV متادیتا محدود، عملیات status فقط aggregate؛ لغو قبل dispatch بررسی می‌شود، لغو اجرای از قبل ارسال‌شده به upstream تضمین نمی‌شود. قفل‌ها و تغییرات بدون migration جدید هستند. سیاست حفظ داده یا نصب server را خودکار فرض نمی‌کنیم.

## بازبینی تکمیلی چهار پذیرش
- FR-019: طرح bounded purge با hash batch و دو گیت policy/restore، نگهداری فایل‌های متعلق به task unresolved، و گزارش شمارش همه کلاس‌های retention. ZIP داده مالک نشست‌محور و محدود با manifest و بایت‌های فعالِ بررسی‌شده؛ حذف‌شده‌ها و اسرار خارج از بسته. سیاست فعال‌سازی، retention سایر کلاس‌ها و export فراتر از سقف‌ها هنوز باز هستند.
- FR-005: جستجوی substring در عنوان و متن پیام با scope مالک و نتیجه بدون تکرار؛ موتور full-text ایندکس‌شده و رتبه‌بندی هنوز وجود ندارد.
- FR-013: پروفایل اختیاری برای UNIX socket محلی clamd، probe مصنوعی و آزمون CLI واقعی. دو تلاش daemon در Hosted CI با Permission denied شکست خوردند؛ تست اختیاری جداگانه و گیت امضاهای عملیاتی باز.
- OPS-001/002: probe مسیر و deep-link/asset/anonymous denial/CSRF و restore فایل در volume جدا مقابل checksum DB. چرخه Docker ایزوله پاس؛ سایت هدف در بازبینی تازه 404 nginx. هیچ استقرار واقعی انجام نشده است.

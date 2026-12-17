# پروپوزال مهندسی ManusAsync
**نسخه:** 1.0 — پیش از اجرا | **تاریخ:** 2026-12-17 | **Slug:** manusasync
**مخزن:** ostaddehdari/ManusAsync | **هدف استقرار:** مسیر /ManusAsync/ روی میزبان تعیین‌شده در محیط خصوصی
**وضعیت:** طرح قابل اجرا؛ پیاده‌سازی و استقرار هنوز انجام نشده است.

## ۱. دفترچه شواهد
### قطعی
- React و Django و PostgreSQL و Swagger الزامات صریح‌اند.
- پنل مدیر و کاربر، جدول حساب‌های متصل، چند کلید API محلی برای هر حساب، گفتگوی مشابه از نظر کارکرد و اجرای async بدون Chrome در مسیر اجرای وظایف.
- تحلیل قبلی HAR: 655 درخواست شبکه، 261 درخواست به API، 626 frame در دو ارتباط WebSocket؛ الگوی JSON/Connect RPC و Socket.IO و رویدادهای متن/صوت مشاهده شد. این صرفاً مشاهده آزمایشی است، نه قرارداد رسمی یا تأیید دسترسی مستقل.
- ورود گوگل در مرورگر تأیید شد؛ ورود مستقل و روش‌های ایمیل/password/OTP هنوز آزمایش نشده‌اند.
- مخزن مقصد public، خالی و مجوز push برقرار است؛ هیچ credential یا فایل HAR خام در آن قرار نمی‌گیرد.
- هدف مسیر وب /ManusAsync/؛ اطلاعات میزبان/SSH در محیط خصوصی مدیریت می‌شود.
### منابع
- گفتگوی حاضر و گزارش تحلیل HAR در همین گفتگو؛ هیچ مقدار حساس منتقل نشده
- metadata مخزن و پاسخ empty repository، دسترسی push تایید شد
هیچ فایل HAR خام، credential، شناسه حساب، prompt شخصی، URL امضاشده یا دسترسی SSH در مخزن عمومی ذخیره نمی‌شود. گزارش قبلی از الگوهای پروتکل استفاده کرده است؛ فقدان آزمایش کلاینت مستقل یک محدودیت عمده است.
### فرضیات قابل اصلاح
- MVP برای استفاده مجاز سازمان کوچک، 20 کاربر همزمان در تست اولیه؛ اعداد هدف پیشنهادی‌اند.
- فارسی RTL پیش‌فرض و ساختار i18n؛ انگلیسی در فاز بعدی.
- هر کاربر workspace شخصی یا عضویت در workspace مجاز دارد؛ مدیرکل می‌تواند وضعیت را ببیند نه اسرار/محتوای خصوصی بدون مجوز جدا.
- کلیدهای API صادرشده متعلق به پلتفرم ManusAsync هستند، نه کلیدهای رسمی Manus؛ مصرف در چارچوب entitlement و شرایط ارائه‌دهنده.
- اجرای task بدون مرورگر؛ احراز هویت اولیه ممکن است تعامل کاربر در مسیر مجاز OAuth داشته باشد.
- هدف معماری ماژولار مونولیت؛ worker جدا با صف PostgreSQL و SSE داخلی؛ Redis فقط با شواهد بار.
### مسائل باز
- آیا استفاده از API رسمی Manus و entitlement حساب فعال است؟ اگر کاربر اصرار بر مسیر خصوصی دارد، مجوز/شرایط ارائه‌دهنده و قرارداد پایدار لازم است.
- آیا API رسمی قابلیت‌های مدل، صوت، تصویر و فایل مورد نیاز را در حساب آزمایشی عرضه می‌کند؟
- سقف مصرف، اندازه فایل، سیاست retention، SLO واقعی و ظرفیت سرور باید تصویب شوند.
- مالکیت حساب‌ها فردی است یا سازمان با اشتراک مجاز؟
- وضعیت واقعی TLS، reverse proxy، پورت‌های موجود، فضای دیسک و backup میزبان هنوز بررسی نشده.

## ۲. خلاصه مدیریتی و KPI
ManusAsync درگاه چندکاربره برای حساب‌های مجاز Manus است: مدیریت اتصال، گفتگو، تولید متن و فایل در حد قابلیت عرضه‌شده، کلیدهای API مستقل، سهمیه، Swagger و پنل عملیاتی. کاربر از مرورگر برای مشاهده پنل استفاده می‌کند ولی موتور اجرای کار به Chrome/Playwright وابسته نیست. هدف حذف مرورگر از **موتور وظایف** است؛ OAuth اولیه ممکن است نیازمند تعامل کاربر در جریان مجاز باشد.
| هدف | شرح | معیار |
| --- | --- | --- |
| OBJ-001 | اتصال مجاز و اجرای ناهمگام | یک حساب آزمایشی مجاز و یک task واقعی بدون Chrome |
| OBJ-002 | خروجی چندرسانه‌ای | متن فارسی، صوت، تصویر و فایل در تست‌های قابلیت مجاز |
| OBJ-003 | مدیریت چندکاربره و چند کلیدی | آزمون جداسازی دو tenant و لغو مستقل دو کلید |

مقیاس اولیه فرض است و پس از سنجش میزبان اصلاح می‌شود. زمان پردازش ارائه‌دهنده و زمان پاسخ پلتفرم جدا سنجیده خواهند شد.

## ۳. نقش‌ها، جریان کار و محدوده
| نقش | مجوز |
| --- | --- |
| مدیرکل | مدیریت کاربران و سهمیه؛ متادیتای وضعیت و audit؛ لغو کلید؛ نه مشاهده credential |
| کاربر | مدیریت حساب و کلیدهای خودش؛ گفتگو و دانلود خروجی خودش |
| مصرف‌کننده API | فقط حساب و scopes اختصاص داده‌شده |
| سرویس worker | اجرای مجاز task، ثبت event و artifact با دسترسی محدود |

**مسیر کاربر:** دعوت/ورود → داشبورد → افزودن حساب مجاز → Check capability → ساخت گفتگو → ارسال prompt و انتخاب خروجی/مدل → مشاهده stream و وضعیت → دانلود artifact → پیام بعدی.
**مسیر توسعه‌دهنده:** انتخاب حساب → ساخت کلید با scope و quota → مشاهده یک‌باره کلید → استفاده از Swagger → ایجاد task → polling/SSE → download → لغو/چرخش مستقل کلید.
**مسیر مدیر:** مشاهده وضعیت کاربران و حساب‌ها، محدودیت‌ها، خطاها و audit → تعلیق کاربر/لغو کلید → بررسی وضعیت worker و backup. محتوای خصوصی و secret پیش‌فرض قابل مشاهده نیست.
**MVP:** همه Mustها؛ Shouldها فاز تکمیلی. 
**خارج از محدوده:** کپی بصری عین Manus؛ دورزدن ورود/ضدبات/سهمیه؛ بازپخش توکن یا cookie HAR؛ اشتراک حساب خارج مجوز؛ استقرار production پیش از پذیرش. صورتحساب عمومی و فروش دسترسی، اشتراک حساب بین طرف‌های غیرمجاز، اجرای خودکار اقدام مالی و ساخت اپ موبایل native در MVP نیست.

## ۴. الزامات عملکردی قابل آزمون
| ID | قابلیت | اولویت | رفتار / ورودی و خروجی | معیار پذیرش |
| --- | --- | --- | --- | --- |
| FR-001 | مدیریت هویت سامانه | Must | ثبت/دعوت، ورود، خروج، بازیابی رمز و تعلیق کاربران؛ session امن با CSRF | کاربر فعال وارد شود؛ حساب تعلیق‌شده و نشست لغوشده 401/403 بگیرند. |
| FR-002 | نقش‌ها و جداسازی کاربران | Must | مدیرکل، کاربر، مصرف‌کننده API؛ داده‌ها با workspace و مالک محدود شوند. | کاربر A با شناسه متعلق به B حتی در API و دانلود پاسخ 404/403 بگیرد. |
| FR-003 | حساب‌های متصل | Must | جدول حساب‌ها شامل برچسب، ارائه‌دهنده، مالک، وضعیت، آخرین بررسی، اعتبار در صورت عرضه رسمی و عملیات اتصال/قطع/آزمون. | یک حساب از مسیر مجاز متصل شود؛ اعتبارنامه هرگز به UI بازنگردد؛ قطع اتصال دسترسی را متوقف کند. |
| FR-004 | اتصال به Manus | Must | Provider adapter ناهمگام با مسیر احراز هویت مجاز و مستند؛ Google/email تنها اگر ارائه‌دهنده مجوز و قرارداد مناسب بدهد. API رسمی مسیر پایه؛ آزمایش پروتکل مشاهده‌شده فقط در محیط مجاز. | با حساب آزمایشی مجاز یک درخواست موفق end-to-end؛ ورود مستقل از مرورگر برای اجرای کارها؛ در نبود مجوز، وضعیت unsupported نه دورزدن. |
| FR-005 | گفتگو و پروژه | Must | ساخت پروژه/گفتگو، عنوان، تاریخچه، جستجو، پیام بعدی، انتخاب حساب و مدل قابل عرضه. | دو پیام در یک گفتگو زمینه مشترک داشته باشند؛ تاریخچه بعد از refresh همان باشد. |
| FR-006 | اجرای ناهمگام و رویدادها | Must | Job مستقل، صف محدود، event log افزایشی، SSE داخلی، وضعیت queued/running/succeeded/failed/cancelled/needs_input/unknown، reconnect. | قطع اتصال UI موجب اجرای دوباره نشود؛ اتصال مجدد فقط رویدادهای بعد از cursor را بگیرد. |
| FR-007 | خروجی متن و فایل | Must | متن تدریجی در صورت پشتیبانی provider، فایل صوتی، تصویر و سند؛ نمایش MIME، حجم، پیش‌نمایش و دانلود کنترل‌شده. | تست مجاز متن فارسی، صوت WAV/MP3، تصویر PNG/JPEG و یک فایل متنی/سند؛ خطای قابلیت ناموجود صریح باشد. |
| FR-008 | چند API Key برای یک حساب | Must | هر حساب چند کلید مجزای داخلی با scope، انقضا، محدودیت، نام و وضعیت؛ کلید فقط هنگام ایجاد نمایش داده شود. | دو کلید برای یک حساب صادر شوند؛ لغو یکی دیگری را از کار نیندازد؛ hash کلید ذخیره شود. |
| FR-009 | API مصرف‌کننده | Must | API ورژن‌دار ایجاد task، بررسی status، پیام بعدی، SSE و دریافت artifact؛ کلید به یک حساب مجاز محدود باشد. | کلید با scope مناسب task بسازد و خروجی بگیرد؛ scope نامناسب 403؛ درخواست تکراری یک job ایجاد کند. |
| FR-010 | Swagger / OpenAPI | Must | مستندات OpenAPI 3، Swagger UI، نمونه‌ها، error envelope، security schemes و relative base path. | schema در CI معتبر؛ نمونه درخواست مجاز در Swagger staging موفق باشد. |
| FR-011 | داشبورد مدیرکل | Must | کاربران، حساب‌ها، jobها، وضعیت سلامت، محدودیت مصرف، لغو کلیدها و audit؛ بدون امکان خواندن secrets. | مدیر کاربر را تعلیق کند؛ audit ثبت شود؛ هیچ secret خام در رابط دیده نشود. |
| FR-012 | داشبورد کاربر | Must | نمای کلی حساب‌ها، مصرف، کارهای اخیر، گفتگوها، کلیدها و تنظیمات؛ RTL و responsive. | مالک در موبایل و دسکتاپ حساب و کلید خود را مدیریت کند و داده کاربر دیگر نبیند. |
| FR-013 | فایل ورودی | Should | پیوست مجاز با محدودیت اندازه/MIME، اسکن و قرنطینه؛ ذخیره خصوصی. | فایل نامعتبر رد شود، فایل معتبر به job مجاز پیوند بخورد. |
| FR-014 | سهمیه و کنترل هزینه | Must | سقف روزانه/ماهانه درخواست، همزمانی و اندازه خروجی برای کاربر/حساب/کلید؛ مصرف مشاهده‌شده جدا از تخمین. | در بار همزمان سقف اتمیک رعایت شود؛ مقدار واقعی عرضه‌نشده به‌صورت نامعلوم نشان داده شود. |
| FR-015 | مدیریت خطا و بازیابی | Must | timeout، retry محدود برای خطای گذرا، backoff، circuit breaker؛ ارسال دوباره فقط با idempotency قابل اثبات. | خطای 429/503 با backoff و سقف مدیریت شود؛ job مشکوک به اجرای قبلی خودکار دوباره ارسال نشود. |
| FR-016 | وبهوک خروجی | Should | وبهوک opt-in امضاشده با delivery log و retry محدود؛ جلوگیری از SSRF. | وبهوک staging امضا را اعتبارسنجی کند؛ مقصد خصوصی/loopback رد شود. |
| FR-017 | مدیریت مدل‌ها و قابلیت‌ها | Must | فهرست قابلیت واقعی هر provider/account، مدل‌های مجاز، تفکیک chat/audio/image/file. | مدل یا خروجی غیرمجاز قبل از ایجاد هزینه با پیام واضح رد شود. |
| FR-018 | گزارش و audit | Must | ردگیری عملیات مهم بدون prompt/secret پیش‌فرض؛ export گزارش متادیتا با نقش مجاز. | ایجاد/لغو key و تغییر نقش audit شود؛ گزارش فاقد اسرار باشد. |
| FR-019 | حذف و نگهداری داده | Must | سیاست حذف گفتگو/artifact و لغو credential؛ purge زمان‌بندی‌شده و امکان خروجی داده مالک. | درخواست حذف فایل طبق retention اجرا و دسترسی آن فوراً قطع شود. |
| FR-020 | پنل تنظیمات و سلامت | Should | تنظیمات محدودیت، برند، زبان، وضعیت provider و نگهداری؛ تغییرات نسخه‌دار. | تنظیمات نامعتبر ذخیره نشود؛ سلامت provider با زمان آخرین بررسی مشخص باشد. |

در صورت خطا، همه عملیات تغییر وضعیت با error envelope و correlation ID پاسخ می‌گیرند؛ 401/403 برای احراز و مجوز، 409 برای تعارض/idempotency، 422 برای اعتبارسنجی، 429 quota، 502/503 مشکل ارائه‌دهنده. وابستگی FR-005 تا FR-009 به FR-004 و FR-002؛ FR-011/012 به هویت، FR-014 به ledger و FR-010 به API قرارداد است. مراحل و وابستگی‌ها در بخش ۱۳.

## ۵. الزامات غیرفنی، امنیتی، داده و عملیات
| ID | عنوان | اولویت | معیار پذیرش پیشنهادی |
| --- | --- | --- | --- |
| NFR-001 | کارایی | Must | p95 API داخلی غیر-provider ≤ 500ms با بار آزمایشی 20 کاربر همزمان؛ زمان provider جدا گزارش شود. |
| NFR-002 | پایداری | Must | هدف اولیه SLO 99.5% ماهانه برای پنل/API پس از سنجش؛ توقف provider جدا اندازه‌گیری شود. |
| NFR-003 | دسترسی و زبان | Must | RTL فارسی، واکنشگرا 360px تا دسکتاپ، keyboard navigation، هدف WCAG 2.2 AA. |
| NFR-004 | کیفیت | Must | تست مسیرهای حیاتی، پوشش 80% منطق دامنه به‌عنوان هدف اولیه؛ lint/typecheck/build بدون خطا. |
| SEC-001 | امنیت کلید و credential | Must | hash کلید داخلی؛ secret provider رمزنگاری‌شده با کلید خارج DB؛ هیچ مقدار خام در Git/Log/HAR fixture. |
| SEC-002 | جداسازی و API | Must | RBAC و object-level auth در تمام queryها؛ CORS محدود، CSRF، rate limit، XSS/SSRF protection؛ آزمون منفی tenant. |
| SEC-003 | ارتباط مجاز | Must | عدم دورزدن CAPTCHA، ضدبات، سهمیه و کنترل دسترسی؛ عدم انتقال یا استخراج session مرورگر؛ استفاده صرفاً در چارچوب مجوز ارائه‌دهنده و مالک. |
| DATA-001 | سلامت داده | Must | PostgreSQL با FK، unique/check، تراکنش، UTC، migration و آزمون همزمانی. |
| OPS-001 | پشتیبان و بازیابی | Must | هدف پیشنهادی RPO 24h/RTO 4h، backup رمزنگاری‌شده خارج سرور و restore آزمایشی. |
| OPS-002 | استقرار | Must | زیرمسیر /ManusAsync/، health checks، TLS، سرویس non-root، staging، rollback و regression سایر سایت‌ها. |

اهداف عددی SLA قطعی نیستند؛ بعد از load test و بررسی ظرفیت میزبان تصویب شوند.

## ۶. معماری و ADR
```mermaid
flowchart TD
    UI[React RTL] --> GW[Django DRF API]
    EXT[API consumers] --> GW
    GW --> AUTH[Identity and scoped keys]
    GW --> DB[(PostgreSQL)]
    GW --> SSE[Event stream]
    DB --> W[Async worker]
    W --> P[Authorized provider adapter]
    P --> MANUS[Manus permitted API]
    W --> DB
    W --> FS[Private artifacts]
    GW --> FS
    SSE --> UI
```
| ADR | تصمیم پیشنهادی | دلیل و جایگزین |
| --- | --- | --- |
| ADR-01 | Django modular monolith + DRF | کاهش پیچیدگی و transaction یکپارچه؛ میکروسرویس فعلاً هزینه اضافی. |
| ADR-02 | React + TypeScript strict + Vite | پنل SPA RTL و type safety؛ UI از نظر بصری مستقل، نه کپی Manus. |
| ADR-03 | PostgreSQL + worker مستقل | صف با claim اتمیک SKIP LOCKED، lease و retry؛ Redis/Celery در صورت شواهد رشد، نه الزام MVP. |
| ADR-04 | Provider adapter async + HTTPX + SSE داخلی | اجرای مجاز API رسمی اولویت؛ Socket.IO آزمایشی فقط با قرارداد مجاز؛ fallback با polling؛ کلاینت UI مستقل از upstream. |
| ADR-05 | کلید API opaque scoped | API Key محلی چندتایی/حساب، hash/HMAC، rotation و revoke؛ JWT برای service keys لازم نیست. |
| ADR-06 | Private artifact store | فایل‌ها خارج webroot با کنترل مالکیت و download stream؛ Object Storage در صورت نیاز. |
| ADR-07 | reverse proxy زیرمسیر | base path ثابت؛ Nginx یا reverse proxy موجود؛ عدم تغییر سایت‌های دیگر؛ TLS و SSE بدون buffering. |

### ماژول‌ها و مسئولیت‌ها
- identity/workspaces: ورود، عضویت، نقش‌ها، سیاست دسترسی.
- accounts: مالکیت، اتصال مجاز، status/capability؛ CredentialRef فقط سمت سرور.
- keys: تولید random secret قوی، digest، scopes، expiration، revoke/rotation.
- provider: interface async شامل check, capabilities, submit, poll/subscribe, followup, cancel (اختیاری)، fetch artifact. پاسخ upstream به نوع دامنه normalize شود. API رسمی مسیر مبنا و تغییرات خصوصی صرفاً تحقیق مجاز و contract-tested؛ هیچ auth bypass یا replay داده حساس.
- conversations/tasks/events: تاریخچه، job state machine، idempotency، event sequence و task lifecycle.
- artifacts: فایل خصوصی، metadata، checksum، preview محدود و download مجاز.
- quota/audit: سهمیه اتمیک در تراکنش، مشاهده مصرف، ثبت actor/correlation.
- API/dashboard: DRF + OpenAPI 3 (drf-spectacular پیشنهاد)، React component design.
- worker: claim با lease، heartbeat، محدودیت parallelism، async HTTP؛ failure handling، reconnect با cursor. رویدادهای upstream به progress/delta/artifact/status تبدیل؛ عدم پشتیبانی streaming => polling با UI صریح.
- عملیات: health، metrics، backup، config و secret manager.
### عملیات job
queued → running → succeeded/failed/needs_input/unknown؛ cancel_requested → cancelled فقط اگر upstream تأیید کند. پس از timeout مبهم، reconciliation به جای retry کور. قفل/lease از dispatch همزمان جلوگیری می‌کند. تحویل event حداقل یک بار و dedup بر اساس event_ref/seq. سقف مصرف قبل از dispatch رزرو و بعد از اتمام reconcile شود.
### ساختار مخزن
```text
backend/
  config/  apps/{identity,workspaces,accounts,keys,provider,conversations,tasks,artifacts,quota,audit}/
  tests/{unit,integration,contract,security}/
frontend/
  src/{app,features,components,lib,styles,locales}/  tests/
docs/  .github/workflows/  .env.example  README.md
proposal.md  proposal.json
```
فایل‌های deployment و rollback/test ops در مرکز کنترل فقط هنگامی که دسترسی، خصوصی بودن اطلاعات و سیاست انتشار بررسی شده باشد؛ source/tests در مخزن پروژه.

## ۷. طراحی داده PostgreSQL
```mermaid
erDiagram
 USER ||--o{ MEMBERSHIP : joins
 WORKSPACE ||--o{ MEMBERSHIP : has
 WORKSPACE ||--o{ PROVIDER_ACCOUNT : owns
 PROVIDER_ACCOUNT ||--o{ CREDENTIAL_REF : secures
 PROVIDER_ACCOUNT ||--o{ API_KEY : grants
 WORKSPACE ||--o{ PROJECT : owns
 WORKSPACE ||--o{ CONVERSATION : owns
 PROJECT o|--o{ CONVERSATION : groups
 CONVERSATION ||--o{ MESSAGE : contains
 CONVERSATION ||--o{ TASK : runs
 PROVIDER_ACCOUNT ||--o{ TASK : executes
 API_KEY o|--o{ TASK : invokes
 TASK ||--o{ TASK_EVENT : emits
 TASK ||--o{ ARTIFACT : creates
 TASK ||--o{ USAGE_EVENT : measures
 WORKSPACE ||--o{ AUDIT_LOG : records
 WORKSPACE ||--o{ QUOTA_POLICY : governs
 WORKSPACE ||--o{ WEBHOOK_SUBSCRIPTION : configures
 WEBHOOK_SUBSCRIPTION ||--o{ WEBHOOK_DELIVERY : attempts
```
### دیکشنری داده
| Entity | ستون‌ها و نوع | قید و index | مالکیت/حریم خصوصی |
| --- | --- | --- | --- |
| Workspace | id UUID PK؛ name varchar(120)؛ owner_id FK User؛ status enum default active؛ created_at timestamptz | owner+name unique؛ status index | مرز tenant؛ حذف کنترل‌شده |
| User | id UUID PK؛ email citext unique؛ password_hash Django؛ active bool default true؛ created_at/last_login UTC؛ display_name nullable | email unique؛ active index | PII؛ رمز فقط hash |
| Membership | id UUID PK؛ workspace_id FK؛ user_id FK؛ role enum؛ status enum | unique(workspace_id,user_id)؛ index(user_id,status) | حذف عضویت نه حذف حساب |
| ProviderAccount | id UUID PK؛ workspace_id FK؛ created_by FK؛ label varchar(100)؛ provider enum؛ external_ref nullable؛ state enum؛ capability jsonb default {}; last_checked_at nullable؛ revoked_at nullable | unique(workspace_id,label)؛ index(workspace_id,state) | شناسه خارجی حساس؛ نمایش masked |
| CredentialRef | id UUID PK؛ account_id FK؛ encrypted_secret bytea؛ key_version int؛ status enum؛ expires_at nullable؛ rotated_at nullable | unique(account,version)؛ یک credential فعال به ازای حساب/نوع | محرمانه؛ کلید رمز خارج DB؛ حذف پس از لغو |
| ApiKey | id UUID PK؛ account_id FK؛ created_by FK؛ prefix varchar(16) unique؛ digest bytea unique؛ name varchar(100)؛ scopes jsonb؛ status enum؛ expires_at/last_used_at nullable | index(account_id,status)؛ check expiry؛ no plain key | پیشوند غیرمحرمانه؛ digest؛ audit |
| QuotaPolicy | id UUID PK؛ workspace/account/key FK nullable با target دقیق؛ daily_limit int؛ monthly_limit int؛ concurrency int؛ max_bytes bigint | check همه limits>=0؛ exactly one target؛ unique target | مدیریت اتمیک quota |
| Project | id UUID PK؛ workspace_id FK؛ owner_id FK؛ title varchar(200)؛ created_at؛ archived_at nullable | index(workspace_id,created_at) | مالک و tenant |
| Conversation | id UUID PK؛ project_id FK nullable؛ workspace_id FK؛ account_id FK؛ owner_id FK؛ provider_ref nullable؛ title؛ state؛ updated_at | index(workspace_id,updated_at)؛ unique(account,provider_ref) در صورت وجود | reference محرمانه |
| Message | id UUID PK؛ conversation_id FK؛ role enum؛ content text؛ ordinal bigint؛ created_at | unique(conversation_id,ordinal)؛ index conversation,ordinal | محتوای کاربر؛ retention configurable |
| Task | id UUID PK؛ conversation_id FK؛ account_id FK؛ key_id FK nullable؛ requester_id FK nullable؛ state enum؛ idempotency_key varchar(100) nullable؛ provider_ref nullable؛ error_code nullable؛ attempts int؛ created_at/started_at/finished_at nullable | unique(account,key,idempotency) با actor scope و constraint مناسب null؛ index(state,created_at)؛ locking | متادیتا؛ حذف طبق سیاست |
| TaskEvent | id UUID PK؛ task_id FK؛ seq bigint؛ kind enum؛ payload jsonb validated؛ received_at UTC؛ upstream_event_ref nullable | unique(task,seq)؛ unique(task,upstream_event_ref) اگر مقدار دارد | payload فقط whitelist؛ retention |
| Artifact | id UUID PK؛ task_id FK؛ filename varchar(255)؛ mime varchar(100)؛ bytes bigint؛ sha256 char(64)؛ storage_key text؛ status؛ created_at؛ deleted_at nullable | check bytes>=0؛ unique storage_key؛ index(task_id,status) | private storage؛ no signed URL persisted |
| UsageEvent | id UUID PK؛ workspace/account/key/task FK؛ metric enum؛ amount numeric؛ occurred_at؛ source enum observed/estimated | check amount>=0؛ unique(task,metric,source) برای ثبت نهایی؛ index(account,occurred_at) | متادیتا مالی/مصرف محدود |
| AuditLog | id UUID PK؛ workspace_id FK nullable؛ actor_id FK nullable؛ action enum؛ target_type/id؛ result؛ correlation_id؛ created_at | index(workspace_id,created_at)؛ append-only | بدون secret/prompt؛ retention |
| WebhookSubscription | id UUID PK؛ workspace_id FK؛ target_url text؛ secret_ref؛ events jsonb؛ enabled bool؛ created_at | index(workspace_id,enabled)؛ validated public HTTPS | اختیاری بعد MVP؛ URL محرمانه |
| WebhookDelivery | id UUID PK؛ subscription_id FK؛ event_id FK؛ attempt int؛ state؛ next_at؛ response_code nullable | unique(subscription,event,attempt)؛ index(state,next_at) | متادیتا بدون response body |

قاعده مشترک: ستون‌های بدون nullable صریح NOT NULL، UUID تولید در برنامه، timestamp UTC با default now برای created_at؛ status با default مناسب lifecycle؛ FK با PROTECT برای audit/usage و cascade فقط برای داده وابسته پس از بررسی retention. jsonb صرفاً schema منعطف برای capability/scopes/event و validation در backend؛ موجودیت‌های مالکیت و ledger رابطه‌ای. 
تمام queryها با workspace scope و حساب متعلق به workspace؛ برای FK مرکب یا validation تراکنشی جلوگیری از انتساب cross-tenant. migrations نسخه‌دار، expand/contract برای تغییر مخرب، index concurrent پس از ارزیابی. تراکنش submit شامل Task/Usage reservation/Outbox-like event؛ worker claim با SELECT FOR UPDATE SKIP LOCKED؛ idempotency fingerprint از request canonical و actor/account. key revoke و quota checks race-safe؛ سخت‌افزار و DB واقعی در Git ممنوع.
نگهداری پیشنهادی: prompt/artifact 90 روز قابل تنظیم، event خام normalized 30 روز، audit 180 روز، usage 365 روز، credentials تا revoke/expiry و purge امن؛ این اعداد نیازمند تایید. حذف منطقی فوری برای مسدود کردن دسترسی، purge دوره‌ای و retention backup جدا. backup رمزنگاری‌شده روزانه با restore staging؛ RPO/RTO پیشنهادی.

## ۸. قرارداد API داخلی
Base: /ManusAsync/api/v1/ (تمام مسیرهای زیر نسبی). مستندات OpenAPI 3.0/3.1 مطابق ابزار، Swagger UI در /ManusAsync/api/docs/ به‌صورت محدود، schema در /ManusAsync/api/schema/. session HttpOnly/Secure/SameSite و CSRF برای UI، API key فقط در Authorization: Bearer <platform-key> برای client، scope و مالکیت در backend؛ کلید محلی هرگز credential ارائه‌دهنده نیست.
| Endpoint | Auth | Request | Response/error |
| --- | --- | --- | --- |
| POST /auth/login/ | session+CSRF | email/password سامانه (نه Manus) | 200 user؛ 401/429 |
| POST /auth/logout/ | session+CSRF | - | 204؛ 401 |
| GET /me/ | session | - | 200 profile/permissions |
| GET/POST /admin/users/؛ PATCH /admin/users/{id}/ | admin | filter/cursor یا email,role,state | 200/201؛ 403/409 |
| GET/POST /accounts/ | session | filter/cursor یا label,provider | 200/201؛ 400/403 |
| POST /accounts/{id}/connect/ | owner | method مجاز، بدون credential در log؛ secure flow | 202 pending؛ 409/422 unsupported |
| POST /accounts/{id}/check/؛ POST /accounts/{id}/disconnect/ | owner/admin محدود | - | 202/204؛ 403 |
| GET/POST /accounts/{id}/keys/ | owner | name, scopes, expiry, quota | 200 masked list /201 key فقط یک بار |
| POST /keys/{id}/revoke/ | owner/admin محدود | - | 204؛ 404 |
| GET/POST /projects/؛ GET/POST /conversations/ | session | cursor/label/account_id | 200/201؛ 400/404 |
| POST /tasks/ | session یا API key(tasks:write) | account_id, conversation_id?, prompt, model?, output_types[]؛ Idempotency-Key | 202 task_id/status؛ 409/422/429 |
| POST /tasks/{id}/messages/ | tasks:write | prompt, attachments?؛ Idempotency-Key | 202 child task؛ 409/422 |
| GET /tasks/{id}/؛ GET /tasks/ | tasks:read | cursor, status | 200 metadata/result؛ 404 |
| GET /tasks/{id}/events/ | tasks:read | Last-Event-ID یا cursor | 200 text/event-stream؛ heartbeat/seq؛ 404 |
| POST /tasks/{id}/cancel/ | tasks:write | - | 202 cancel requested؛ 409 unsupported |
| GET /tasks/{id}/artifacts/؛ GET /artifacts/{id}/download/ | artifacts:read | - | 200 list/stream؛ 404/410 |
| POST /uploads/ | session یا files:write | multipart file | 201 artifact_ref؛ 413/415/422 |
| GET /usage/؛ GET /admin/audit/ | owner/admin | cursor,period | 200 totals؛ 403 |
| GET /schema/؛ GET /docs/ | session یا staging policy | - | OpenAPI/Swagger |
| GET /health/live/؛ GET /health/ready/ | network restricted | - | 200/503؛ no secrets |

**نمونه قرارداد (داده مصنوعی):**
```json
{"account_id":"uuid","prompt":"یک متن فارسی کوتاه بنویس","output_types":["text"],"model":null,"conversation_id":null}
```
```json
{"task_id":"uuid","status":"queued","conversation_id":"uuid"}
```
```json
{"error":{"code":"QUOTA_EXCEEDED","message":"سقف مصرف تکمیل شده است","correlation_id":"uuid","details":{}}}
```
SSE: event: delta/status/artifact/done/error و id افزایشی؛ payload JSON schema شده. متن partial و final مجزا؛ stream فقط پس از authorization. Pagination cursor opaque، پیش‌فرض 25 و حداکثر 100، next_cursor؛ API version افزایشی، تغییر ناسازگار v2. Idempotency-Key برای ایجاد task/followup؛ درخواست تکراری با همان fingerprint نتیجه قبلی، payload متفاوت 409. Retry-After روی 429؛ همه مسیرهای object بدون دسترسی 404/403 مطابق policy ثابت.

## ۹. امنیت و حریم خصوصی
مرز اعتماد: مرورگر/مصرف‌کننده بیرونی → API داخلی → worker محدود → provider مجاز؛ DB و storage خصوصی. تهدیدها: IDOR، credential theft، XSS از متن/markdown، CSRF، SSRF از URL فایل و webhook، path traversal، replay کلید، duplicate billing، malicious upload، supply chain.
کنترل: RBAC+object auth، validate/escape output و sanitize Markdown، CSP و TLS، CORS allowlist، CSRF، Django ORM parameterized، HTTPS مقصد allowlist و DNS/IP guard و redirect policy، فایل محدود و اسکن، عدم اجرای فایل دانلودی، checksum، per-key/user/account rate/concurrency. 
کلید داخلی high entropy و نمایش یک‌باره، digest/HMAC با pepper خارج DB، prefix غیرمحرمانه، rotate/revoke، انتساب scopes؛ secret ارائه‌دهنده فقط اگر مجاز است در vault/AEAD encrypted و با version. هیچ password/OTP/cookie/token ضبط‌شده استخراج یا بازپخش نمی‌شود، log/debug/sentry scrub. حساب آزمایشی مجاز، data minimization و حذف secrets پیش از fixture. پس از افشای HAR قبلی، ابطال نشست/credential مربوطه توصیه می‌شود.
OWASP ASVS/Top10 به‌عنوان checklist نه ادعای certification؛ وابستگی pin/scan؛ DB role محدود، non-root service؛ backup encrypted. Audit append-only و access محدود، PII و فایل خصوصی با retention. هیچ تغییر در کنترل‌های امنیتی provider یا دور زدن مصرف/ضدبات مجاز نیست.

## ۱۰. UX/UI
**هویت بصری مستقل:** فضای محصولی روشن و مینیمال با sidebar جمع‌شونده، زمینه خاکستری گرم، accent فیروزه‌ای/نیلی، کارت‌های ساده، تایپوگرافی فارسی (Vazirmatn پیشنهاد)، چیدمان اختصاصی. از Manus الگوی کارکرد گفتگو و فایل الهام گرفته می‌شود؛ کپی دقیق رابط/نشان/آیکن اختصاصی/دارایی برند انجام نمی‌شود.
**داشبورد کاربر:** نمای حساب‌های فعال، quota، jobهای اخیر، گفتگوها و فایل‌ها؛ sidebar: خانه، حساب‌ها، گفتگوها، پروژه‌ها، فایل‌ها، API keys، مستندات و تنظیمات. 
**جدول حساب‌ها:** label، provider، login method مجاز، masked identifier، status، capability badges (text/audio/image/file)، last check، quota/credit اگر عرضه رسمی، کلیدها count، action edit/check/connect/disconnect. empty/error/loading/pending/expired state؛ filter/search/pagination؛ موبایل card layout.
**Workspace گفتگو:** نوار سمت راست RTL برای پروژه و تاریخچه؛ main chat با composer، account/model dropdown، attachment، send/stop، event progress، کارت خروجی audio player/image preview/download؛ شیت جزئیات قابل بستن؛ وضعیت واضح و گزینه retry صرفاً امن.
**کلیدها:** جدول prefix، نام، scope، usage، expiry، revoke؛ modal ساخت کلید و copy یک‌باره؛ هشدار امنیتی و نام قابل تغییر. 
**مدیرکل:** KPI واقعی تعداد کاربران، account health، task state، latency/error، مصرف؛ نمودار bar/time series با فیلتر بازه، جدول کاربران و audit، جزئیات محدود، search، pagination و CSV متادیتای پاک.
**دسترسی:** contrast، focus visible، aria labels، keyboard، reduced motion، responsive، خطاهای نزدیک فرم و localization. آماده برای i18n انگلیسی بدون الزام ترجمه کامل MVP.

## ۱۱. مهندسی و آزمون
Python typing + Ruff/mypy/pytest، Django+DRF و ASGI؛ React TypeScript strict + ESLint/Prettier + Vitest؛ runtime validation مرز API، lockfiles، نسخه فریم‌ورک پس از بررسی سازگاری. composition، interfaces، DI و separation؛ no dead code؛ structured logs. dev/staging/prod جدا و env.example بدون مقدار واقعی. 
Git main محافظت‌شده پس از bootstrap، feature branch و PR review، semantic commits، migration review. CI: format→lint→typecheck→unit→integration PostgreSQL→contract mock→frontend build→secret/dependency/SAST scan→release approval. تست UI از Playwright فقط در آزمایش UI نه runtime service.
| آزمون | معیار |
| --- | --- |
| T01 | اثبات مجوز/اتصال provider و capability؛ حساب تازه با API مجاز؛ عدم دسترسی بدون مجوز |
| T02 | migrate clean DB، backup/restore و constraints |
| T03 | login/logout/revoke/tenant isolation و CSRF/IDOR |
| T04 | ساخت دو کلید، scope/expiry، revoke مستقل و hash |
| T05 | idempotency concurrent، queue lease، timeout/reconcile و quota |
| T06 | متن فارسی، follow-up، streaming/polling، صوت/تصویر/فایل و دانلود cross-tenant |
| T07 | OpenAPI validation، request/response error، SSE resume و key auth |
| T08 | E2E dashboard، mobile RTL، accessibility و audit |
| T09 | load test 20 concurrent، p95، SSRF/XSS/secret scans و failure injection |
| T10 | staging smoke، backup restore، rollback، مسیر پایه و عدم اختلال virtual hosts |


## ۱۲. استقرار
هدف زیرمسیر /ManusAsync/ روی دامنه‌ای که به‌طور خصوصی تعیین شده است. اطلاعات SSH/IP در مخزن عمومی قرار نمی‌گیرد. وضعیت میزبان هنوز تأیید نشده.
- پیش‌بررسی read-only: distro، CPU/RAM/disk، وب‌سرور موجود، TLS، پورت، PostgreSQL موجود، process manager، backup و مسیرهای موجود. میزبان مشترک فرض؛ هیچ سرویس دیگری متوقف نشود.
- سرویس non-root اختصاصی، venv و Node build در CI، proxy existing Nginx/Apache با location دقیق /ManusAsync/؛ backend ASGI پشت loopback، worker جدا و graceful shutdown، static assets با Vite base و React Router basename؛ تنظیم Django FORCE_SCRIPT_NAME یا proxy rewrite سازگار (فقط یکی پس از تست)، STATIC_URL/MEDIA policy، cookies path و CSRF trusted origins.
- Database اختصاصی PostgreSQL با role کم‌اختیار؛ secrets در فایل env محدود یا vault (نه repo). TLS، upload/timeout limits، SSE no buffering و heartbeat، health/live/readiness، logrotate و disk alerts.
- deploy به staging با fixture مصنوعی؛ مهاجرت با backup و کنترل نسخه؛ acceptance T10 و تایید تغییر production؛ atomic release/symlink یا روش موجود، rollback نسخه قبلی با بررسی schema، بدون downgrade مخرب. تست TLS/SPA deep-link، API docs، SSE، download و سایت‌های قبلی. گزارش وضعیت و commit SHA واقعی در انتشار.
- محیط control repo عمومی فرض نشده که برای metadata محرمانه مجاز باشد؛ اسکریپت‌های عمومی فقط پس از بررسی، config/credential/IP private خارج Git.
هیچ دستور روی میزبان اجرا نشده؛ لاگین SSH و دسترسی عملی هنوز ثابت نشده است.

## ۱۳. استیج‌ها و ردگیری
| Stage | عنوان | Requirements | Tests | Deliverable |
| --- | --- | --- | --- | --- |
| S01 | کشف و توافق اتصال | FR-004,SEC-003 | T01 | ADR مجوز، تست قرارداد مجاز، تصمیم go/no-go |
| S02 | زیرساخت و PostgreSQL | DATA-001,OPS-001 | T02 | Django skeleton، migration، محیط توسعه |
| S03 | هویت و نقش‌ها | FR-001,FR-002,SEC-002 | T03 | پنل auth، policy و تست جداسازی |
| S04 | مدیریت حساب و کلید | FR-003,FR-008,SEC-001 | T04 | حساب‌های متصل و key lifecycle |
| S05 | موتور async و وظیفه | FR-004,FR-006,FR-014,FR-015,FR-017 | T05 | provider adapter، worker، event log |
| S06 | چت، فایل و خروجی | FR-005,FR-007,FR-013,FR-019 | T06 | گفتگو، نمایش و دانلود خصوصی |
| S07 | API و Swagger | FR-009,FR-010,FR-016 | T07 | OpenAPI و contract tests |
| S08 | داشبوردها | FR-011,FR-012,FR-018,FR-020,NFR-003 | T08 | React/RTL، مدیر و کاربر |
| S09 | سخت‌سازی و CI | NFR-001,NFR-002,NFR-004,SEC-001,SEC-002 | T09 | load/security/CI و شواهد |
| S10 | استقرار و پذیرش | OPS-001,OPS-002 | T10 | staging، backup، rollback، پذیرش production |

وابستگی: S01 گیت اتصال؛ S02→S03→S04→S05→S06→S07؛ S08 پس از S03 با APIهای تثبیت‌شده؛ S09 بعد از پیاده‌سازی و S10 پس از پذیرش. اگر S01 اتصال مجاز را تأیید نکند، حالت mock و MVP مدیریتی باقی می‌ماند و قابلیت واقعی برچسب unsupported دارد؛ release واقعی ممنوع تا رفع مانع.
### Risk register
| ID | ریسک | اثر | کاهش |
| --- | --- | --- | --- |
| R01 | تغییر/عدم مجوز پروتکل خصوصی | زیاد | گیت مجوز و API رسمی، adapter، تست قرارداد؛ توقف مسیر غیرمجاز |
| R02 | افشای HAR/credential | زیاد | لغو نشست ضبط‌شده، حذف fixture خام، secret scanning، redaction |
| R03 | مصرف ناخواسته اعتبار یا اجرای دوباره | زیاد | quota اتمیک، idempotency، وضعیت unknown، بدون fallback حساب دیگر |
| R04 | نشت داده tenant | زیاد | فیلتر workspace، object authorization و آزمون منفی |
| R05 | عدم پشتیبانی خروجی چندرسانه‌ای | متوسط | capability negotiation و تست واقعی، خطای صریح |
| R06 | اختلال سایت‌های موجود در میزبان | زیاد | preflight read-only، backup config، staging، review و rollback |
| R07 | پر شدن دیسک | متوسط | سقف، retention، alert و backup بیرونی |

### Definition of Done
- تمام Mustها تست پذیرش و شواهد دارند
- هیچ secret خام در مخازن و لاگ‌ها نیست
- Swagger و schema validated
- پذیرش provider و قابلیت‌ها در حساب مجاز
- پشتیبان و rollback آزمایش شده
- تایید استقرار و smoke test بدون اختلال سایت‌های دیگر
**تحویل به StagePlanner:** proposal.json همراه همین سند؛ IDهای پایدار. زمان/هزینه پس از شکستن استیج‌ها و تعیین ظرفیت/اتصال مجاز برآورد شود. 

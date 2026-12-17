# ManusAsync — راهنمای تحویل و پذیرش نهایی
نسخهٔ نامزد توسعه، نه محصول مستقر یا تأییدشده. مخاطب: هادی و مسئول سرور تست.

## ۱. نقطهٔ شروع و شرط توقف
- مخزن سورس: ostaddehdari/ManusAsync؛ نسخهٔ اجرا را از SHA نامزد ثبت‌شده در دفتر پروژه انتخاب کنید، نه main متغیر.
- مسیر مقصد: https://srun.ir/ManusAsync/؛ پاسخ ۴۰۴ قبلی فقط از بیرون دیده شده است. ابتدا مالک مسیر، میزبان مجاز و Runner محدود همان پروژه را در محیط خصوصی تأیید کنید.
- حالت Compose موجود فقط staging آفلاین است؛ `MANUS_OFFLINE_STAGING=1`، `MANUS_LIVE_ENABLED=0` و وبهوک خاموش. هیچ خرید یا ارسال خودکار واقعی انجام نمی‌شود.
- نسخهٔ قبلی واقعی نصب‌شده در سرور، image digest، تاریخ backup و فهرست سایت‌های همسایه را قبل از تغییر ثبت کنید. از رمزها، IP خصوصی، HAR خام، prompt، کلید یا دادهٔ کاربران در گزارش عمومی استفاده نکنید.
- اگر میزبان، مسیر، پورت، mount، هویت پروژه، تعداد job فعال، backup یا سازگاری schema روشن نیست: توقف همان گام، نه پاک‌سازی یا تغییر سایت دیگر.

## ۲. آماده‌سازی محلی در محیط ایزوله
۱. Git checkout دقیق SHA و بررسی clean tracked tree؛ فایل env واقعی بیرون Git و با مجوز 0600. از .env.example فقط نام متغیرها را بگیرید.
۲. محیط Python وابستگی‌های backend/requirements.txt و بستهٔ محلی را نصب کند. برای آزمون مستقل provider: `PYTHONPATH=src python -m unittest discover -s tests -v`.
۳. در PostgreSQL موقت و جدا (نه پایگاه موجود) و با MANUS_TESTING=1: در backend، `python manage.py check`، `python manage.py makemigrations --check --dry-run`، `python manage.py migrate --noinput` و `python manage.py test tests`. برای concurrency SQLite کافی نیست.
۴. در frontend: `npm ci` سپس `npm run lint` و `npm run build`. مرورگر فقط برای آزمون UI لازم است؛ موتور task از مرورگر استفاده نمی‌کند.
۵. CI شامل unit/provider، PostgreSQL، frontend، ممیزی وابستگی، ClamAV واقعی با امضای بی‌خطر سفارشی و چرخهٔ Docker قدیم/جدید روی دادهٔ مصنوعی است. موفقیت CI به معنی پذیرش مقصد نیست.

## ۳. ثبت سرور و استقرار staging (گیت شماره ۲)
۱. هادی اتصال از قبل مجاز را به همین پروژه و مسیر اختصاص دهد؛ نیازی به ارسال رمز در چت نیست. آدرس خصوصی و شناسه اتصال در رجیستری خصوصی. بدون این انتساب، هیچ فرمانی روی میزبان دیگر اجرا نشود.
۲. بررسی فقط‌خواندنی: ظرفیت CPU/RAM/disk و inode، نسخه Docker و Compose، فضای داده و backup، پورت loopback، نام پروژه و مالکیت volumeها، پیکربندی reverse proxy و TLS، routeهای جاری و سایت‌های همسایه. خروجی حساس را در کانال خصوصی نگه دارید. `docker system df` فقط بررسی؛ هیچ prune/delete خودکار.
۳. دایرکتوری اختصاصی checkout، backup محافظت‌شده و env مستقل ایجاد کنید. تنظیمات ضروری: DJANGO_SECRET_KEY، POSTGRES_PASSWORD، DJANGO_ALLOWED_HOSTS، DJANGO_CSRF_TRUSTED_ORIGINS، MANUS_PUBLIC_BASE_URL و MANUS_STAGING_PORT؛ encryption key و SMTP فقط طبق نیاز، از مسیر امن اپراتور، بدون چاپ یا ثبت در Git. نمونه origin: `https://srun.ir`؛ base: `https://srun.ir/ManusAsync/`؛ port پیش‌فرض 18080 فقط اگر آزاد است.
۴. اسکریپت مرکزی S10-W01-T01/install.sh در deployment-center را پس از بررسی، با PROJECT_DIR، MANUS_ENV_FILE، MANUS_BACKUP_DIR و MANUS_STAGING_APPROVED=1 در runner اختصاصی اجرا کنید. برای اولین نصب است؛ برای ارتقا روی دادهٔ واقعی، ابتدا مراحل حفاظت زیر را رعایت کنید. نسخه و SHA را ثبت کنید.
۵. پیش از ارتقا: مسیر همین اپلیکیشن را از پذیرش درخواست جدید خارج کنید؛ `python manage.py manus_status` را در backend اجرا کنید، queued/running/needs_input/cancel_requested باید تعیین تکلیف شوند. worker را متوقف کنید. تصویرهای backend/worker/web فعلی را با docker inspect به‌صورت ID کامل sha256 ثبت کنید؛ آن‌ها را پاک نکنید. pg_dump -Fc پایگاه اختصاصی و tar volume فایل خصوصی را با umask 077 در مسیر حفاظت‌شده تهیه و SHA256 ثبت کنید. restore را در DB/volume جدا (نه مقصد فعلی) و با حداقل یک فایل بررسی کنید. نسخه جدید را ابتدا در محیط جدا آزمون کنید. فقط پس از آمادگی، migration و cutover مستقیم همین پروژه را انجام دهید.
۶. پس از اجرای Compose: test.sh مرکزی، سپس `docker compose ... ps` و readiness. backend و worker و web و db باید healthy باشند. ورود اولیه مدیر با `python manage.py createsuperuser` از ترمینال امن و بدون چاپ رمز.
۷. reverse proxy موجود را فقط برای location دقیق /ManusAsync/ تنظیم کنید. backend داخل شبکه Compose و gateway روی 127.0.0.1 bind شده است؛ درخواست را با همان زیرمسیر به gateway بفرستید، Host و proto را از متغیرهای معتبر proxy بازسازی کنید (به forwarding header ورودی اعتماد نکنید)، buffering برای SSE خاموش، اندازه و timeout مطابق محدودیت پروژه. تغییر نمونه با توجه به config واقعی نیاز به بررسی دارد؛ قبل و بعد Nginx/Apache config test و بررسی سایت‌های دیگر. هیچ TLS bypass یا تغییر کلی DNS/firewall.
۸. گیت HTTPS: `curl --fail --show-error --max-time 15 https://srun.ir/ManusAsync/api/ready/` باید 200 ready بدهد؛ مسیر اصلی و assets و Swagger با session مجاز، login/CSRF، HTML/mobile/desktop و download تست شود. از -k استفاده نکنید. 404 یعنی بررسی match location و upstream route، نه حدس درباره فایل‌های سرور. وضعیت سایر سایت‌ها قبل/بعد ثبت شود.

## ۴. پذیرش آفلاین staging
با دو کاربر آزمایشی و دو کلید مستقل: ایجاد mock account، اتصال، گفتگو، prompt فارسی، متن و فایل/تصویر/صوت مصنوعی، دانلود کنترل‌شده؛ مرورگر 360 و 1280، بازیابی تاریخچه، پروژه و جستجو. یک کلید را لغو کنید، کلید دوم سالم بماند و job لغوشده هنوز ارسال نشده باشد. tenant دیگر نباید فایل/گفتگو/وظیفه را ببیند. پس از قطع اتصال UI رویدادها از cursor بازیابی شوند و job جدید ایجاد نشود. Swagger را از /ManusAsync/api/docs/ پس از login باز کنید؛ نمونه امن mock از /api/v1/tasks/ با Idempotency-Key و scope مجاز. هیچ کلید واقعی داخل اسکرین‌شات یا خروجی نگه ندارید.

## ۵. ClamAV عملیاتی (گیت شماره ۳)
اپراتور بستهٔ مجاز ClamAV و پایگاه امضاهای معتبر و تازه را **در محیطی که همان volume خصوصی در دسترس است** نصب کند. image فعلی clamscan/clamd را بسته‌بندی نکرده؛ host socket یا executable را با mount/pin و مجوز UID سرویس به شکل محدود ارائه دهید، نه Docker socket یا root. یکی از MANUS_CLAMD_SOCKET یا MANUS_CLAMSCAN_PATH (مسیر مطلق) و در صورت نیاز MANUS_CLAMSCAN_DATABASE؛ هرگز هر دو. env و mount در محلی خصوصی و فقط برای maintenance service اضافه شود. با فایل سالم و امضای آزمون بی‌خطر، clean/rejected/unavailable را بررسی کنید؛ حتی با خرابی scanner فایل نباید آزاد شود. `python manage.py runartifactmaintenance --once --limit 20 --days 90` فقط اسکن و گزارش؛ هیچ حذف فیزیکی. پس از تأیید signature update و permissionها، process نظارتی یا زمان‌بند اختصاصی تنظیم و log پاک‌شده را ثبت کنید. آزمون CI با امضای سفارشی، پوشش امنیتی تولید را ثابت نمی‌کند.

## ۶. Retention (گیت شماره ۴)
سیاست پیشنهادی پروپوزال: prompt/artifact 90 روز، event 30، audit 180، usage 365؛ هنوز سیاست عملیاتی تصویب نشده. تنظیم روزها و مسئول تصمیم، نگهداری backup و استثناهای قانونی باید ثبت شود.
- بایگانی گفتگو غیرمخرب است؛ دسترسی عادی قطع می‌شود، رکورد و فایل حفظ می‌شود. فایل را جداگانه با delete منطقی از دسترس خارج کنید. خروجی هر صفحه تاریخچه JSON از endpoint export و file download جدا؛ export کامل تمام داده‌ها/backup کاربر هنوز بسته یکپارچه ندارد.
- `python manage.py purge_artifacts --days 90` dry-run است، شمارش eligible را بررسی کنید. فقط پس از تصویب صریح سیاست، backup/restore و بررسی محدوده، اپراتور مجاز اجرای `--apply` را برای **فایل‌های از قبل منطقی حذف‌شده** برنامه‌ریزی کند. در این نوبت هیچ purge واقعی یا زمان‌بندی حذف فعال نمی‌شود.
- مانیتور free disk و backlog با `manus_status`؛ خارجی‌سازی alert و SLA واقعی در مقصد. retention خودکار prompt/event/audit/usage و hard delete گفتگو جزء سیاست تکمیلی است؛ نباید صرفاً با روشن کردن purge_artifacts کامل اعلام شود.

## ۷. حساب مجاز واقعی Manus (گیت شماره ۱)
۱. هادی entitlement و اجازه استفاده API رسمی را در محیط امن خودش تأیید کند؛ روش‌های ورود Google/password/OTP و مسیرهای غیررسمی ادعا یا بازپخش HAR نمی‌شوند. API key موجود/تازه فقط از credential store یا hidden terminal، نه چت.
۲. پس از مجوز جداگانه برای تست احتمالا مصرف‌کننده اعتبار (فعلاً ممنوع)، ابتدا اتصال read-only و قابلیت‌ها را بررسی کند. طبق docs/S01-W02-T01.md یک smoke خصوصی opt-in با nonce، بدون Chrome runtime، فقط متن و مصرف کنترل‌شده. در خطای timeout/429/unknown همان task را بررسی کنید؛ دوباره ایجاد نکنید. قابلیت مدل/رسانه باید از API رسمی اثبات شود، نه حدس.
۳. فایل، صوت، تصویر و follow-up واقعی فعلاً unsupported و مسیر اجرا برای attachment واقعی رد می‌شود. اگر API رسمی آن‌ها را در حساب عرضه کرد، قرارداد مجاز را مستند، adapter را تکمیل و تست کنید. تست مصنوعی جایگزین پذیرش زنده نیست. هیچ تغییر به production قبل از تکمیل گیت‌ها.
۴. فقط نتیجهٔ redacted شامل تاریخ، وضعیت، نوع قابلیت و nonce verdict ذخیره شود؛ نه credentials یا prompt واقعی/شناسه خصوصی.

## ۸. Rollback و تحویل
در Runner گیت‌هاب گذار candidate → prior → candidate با تصاویر متفاوت، migration 0004، backup/restore و حفظ فایل آزمایشی موفق شده؛ این پذیرش سرور مقصد نیست. برای rollback مقصد فقط از script مرکزی S10-W02-T01/rollback.sh، تصویرهای از قبل تأییدشده و کامل، پس از quiesce/backup/restore و سازگاری schema استفاده کنید. نسخه قدیمی attachment/draft جدید را نمی‌فهمد؛ drain لازم است. migration را برنگردانید و volume را حذف نکنید. اگر بازگشت شکست خورد، route را باز نکنید، backup‌ها را نگه دارید، چرخه نصب را تکرار نکنید و بررسی کنید. test.sh مرکزی فقط smoke سرویس و TLS مسیر تعیین‌شده است؛ non-disruption سایت‌های دیگر نیاز به مقایسه اپراتور دارد.

## ۹. ثبت شواهد و تعریف Done
برای هر گیت: SHA و image IDs (غیرمحرمانه)، زمان UTC، محیط، نتیجه، log پاک‌شده و معیار اجرا نشده را در state/reports/logs پروژه ثبت کنید. هر ۴ گیت ممکن است هم‌پوشان با ۴ تسک blocked باشند؛ تغییر status تنها با شواهد کامل انجام شود. قبل از ارائه به کاربر نهایی بررسی مستقل امنیت/UX، ظرفیت، SMTP واقعی، monitor/alert، سیاست retention و عدم اختلال را تکمیل کنید. موارد غیرقابل پذیرش را صریحاً not_executed ثبت کنید. هیچ خرید انجام ندهید.

# S01-W01-T01 — قرارداد و نمونه آفلاین

این نسخه **mock** است، نه اتصال زنده. هیچ Chrome یا شبکه یا credential لازم نیست. یافته‌های پیشین HAR نشان‌دهنده event-based chat هستند؛ هیچ request/response خام یا مقدار احراز هویت به این مخزن منتقل نشده. اجرای رسمی/مجاز باید در S01-W02-T01 با روش عرضه‌شده توسط ارائه‌دهنده و حساب آزمایشی تأیید شود.

قرارداد Provider: check، capabilities، submit، get_task، events(after cursor)، artifacts، download. TaskRequest ورودی typed با کنترل خروجی، conversation و idempotency. MockProvider تنها fixture مصنوعی تولید می‌کند: پاسخ ثابت فارسی، WAV سکوت کوتاه، PNG تک پیکسل، TXT. این‌ها تولید هوش مصنوعی نیستند. دریافت رویداد به صورت async، replay و جداسازی instance؛ ذخیره حافظه موقت و نه محیط تولید.

## تست
از ریشه:
```sh
PYTHONPATH=src python3 -m unittest discover -s tests -v
```
## گیت مرحله بعد
روش رسمی/مجاز، اعتبارنامه امن در محیط محلی کاربر، محدودیت مصرف تأییدشده، تست زنده opt-in و شواهد پاکسازی‌شده. بدون آن مرحله ۱ کامل نیست. هیچ بازپخش cookie/token، ورود غیرمجاز یا عبور از کنترل امنیتی انجام نمی‌شود.

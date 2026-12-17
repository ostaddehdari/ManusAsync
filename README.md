# ManusAsync

درگاه چندکاربرهٔ مدیریت حساب‌های مجاز Manus و کلیدهای API داخلی؛ Django، PostgreSQL، React RTL و worker ناهمگام بدون مرورگر در مسیر اجرای task. رابط بصری مستقل است.

**وضعیت:** نامزد توسعه و staging مصنوعی. اتصال واقعی Manus، مسیر سرور مقصد، امضاهای عملیاتی آنتی‌ویروس و سیاست retention واقعی هنوز پذیرش نشده‌اند؛ هیچ خروجی Mock تولید واقعی AI نیست.

## شروع
در محیط مجزا و بدون credential واقعی:
- Python: نصب `backend/requirements.txt` و `pip install -e .`؛ `PYTHONPATH=src python -m unittest discover -s tests -v`.
- Django در `backend/`: `MANUS_TESTING=1 python manage.py test tests` (برای تست concurrency، PostgreSQL موقت جدا تنظیم شود).
- React در `frontend/`: `npm ci && npm run lint && npm run build`. مسیر پایه /ManusAsync/.
- Worker مستقل: `python manage.py runworker`.
- وضعیت جمعی فقط‌خواندنی: `python manage.py manus_status`.
- Docker Compose موجود صرفاً staging آفلاین است. هرگز DEBUG/TESTING یا mock را به عنوان خروجی واقعی یا production عمومی عرضه نکنید.

## راهنما و وضعیت
- [پروپوزال](proposal.md) و [قرارداد ساختاریافته](proposal.json)
- [بازبینی هر ۲۰ تسک و پوشش الزامات](docs/proposal-review-fa.md)
- [راهنمای قدم‌به‌قدم تحویل، استقرار و ۴ گیت پذیرش](docs/final-acceptance-fa.md)
- [اتصال رسمی و محدودیت زنده](docs/S01-W02-T01.md)
- [استقرار](docs/deployment.md)، [بازگشت نسخه](docs/release.md)، [فایل و امنیت](docs/artifact-scanning.md)، [عملیات](docs/operations.md)
- [دفتر وضعیت پروژه](https://github.com/ostaddehdari/deployment-center/tree/main/projects/manusasync)

هیچ HAR خام، credential، prompt خصوصی یا داده واقعی کاربر در Git قرار ندهید.

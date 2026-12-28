"""Non-destructive production configuration check (no external credentials printed)."""
import os
import re
from pathlib import Path
from sqlalchemy import inspect,select,func
from . import mailer,gateway,cashfree
from .phone import web_config
def report(app):
    from .api import Base,Account,AdminMFA,Record,SiteSetting
    from PIL import features
    checks={}
    checks["image_avif_decoder"]=features.check("avif")
    checks["image_webp_decoder"]=features.check("webp")
    checks["production_environment"]=os.getenv("APP_ENV")=="production" and os.getenv("COOKIE_SECURE")=="1" and len(os.getenv("APP_SECRET",""))>=32 and os.getenv("APP_ORIGIN","").startswith("https://")
    checks["mysql_connection"]=app.state.engine.dialect.name=="mysql"
    checks["schema"]=set(Base.metadata.tables).issubset(set(inspect(app.state.engine).get_table_names()))
    checks["firebase_config"]=bool(web_config() and os.getenv("GOOGLE_APPLICATION_CREDENTIALS") and Path(os.getenv("GOOGLE_APPLICATION_CREDENTIALS")).is_file())
    checks["smtp_config"]=mailer.enabled()
    if checks["schema"]:
        with app.state.factory() as db:
            admin_count=db.scalar(select(func.count()).select_from(Account).where(Account.role=="admin"))
            enrolled=db.scalar(select(func.count()).select_from(AdminMFA))
            checks["admin_mfa"]=bool(admin_count and enrolled==admin_count)
            checks["published_destinations"]=bool(db.scalar(select(func.count()).select_from(Record).where(Record.kind=="destinations",Record.published.is_not(None))))
            row=db.get(SiteSetting,"site");d=row.value if row else {}
            checks["operator_identity"]=all(d.get(k) for k in ("operator_name","operator_address","contact_email"))
    checks["platform_payment_config"]=bool(gateway.credentials("platform"))
    checks["local_sponsorship_cashfree_config"]=False
    if checks["schema"]:
        with app.state.factory() as db:
            checks["local_sponsorship_cashfree_config"]=bool(cashfree.credentials(db=db))
    checks["adsense_site_approval_attested"]=os.getenv("ADSENSE_SITE_APPROVED")=="1"
    checks["adsense_configuration"]=bool(re.fullmatch(r"pub-\d{16}",os.getenv("ADSENSE_PUBLISHER","")) and os.getenv("ADSENSE_CMP_READY")=="1")
    for k,v in checks.items(): print(k+": "+("configured" if v else "not configured / pending"))
    print("Configuration only. Actual Firebase SMS, email delivery, Cashfree sponsorship and existing Razorpay booking/payment/refund, HTTPS, AdSense approval and Search Console verification need live tests.")
    return checks

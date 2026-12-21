"""Server-side email delivery. No SMTP secrets returned by public endpoints."""
import os
import smtplib
import ssl
from email.message import EmailMessage

def enabled():
    return bool(os.getenv("SMTP_HOST") and os.getenv("SMTP_FROM") and os.getenv("APP_ORIGIN","").startswith("https://"))

def send_link(to, kind, token, origin):
    if not enabled(): return False
    action = "verify-email" if kind=="verify" else "reset-password"
    url = origin+"/live/#"+action+"/"+token
    msg=EmailMessage()
    msg["From"]=os.environ["SMTP_FROM"];msg["To"]=to
    msg["Subject"]="MPGhoomo — "+("Verify your email" if kind=="verify" else "Reset your password")
    msg.set_content("Open this one-time link to "+("verify your email" if kind=="verify" else "reset your password")+
                    ". It expires in 30 minutes.\n\n"+url+"\n\nIf you did not request this, ignore this email.")
    try:
        port=int(os.getenv("SMTP_PORT","587"))
        context=ssl.create_default_context()
        mode=os.getenv("SMTP_TLS","starttls")
        if mode not in {"ssl","starttls"}: return False
        factory=smtplib.SMTP_SSL if mode=="ssl" else smtplib.SMTP
        args={"context":context} if mode=="ssl" else {}
        with factory(os.environ["SMTP_HOST"],port,timeout=8,**args) as smtp:
            if mode=="starttls": smtp.starttls(context=context)
            if os.getenv("SMTP_USER"): smtp.login(os.environ["SMTP_USER"],os.environ["SMTP_PASSWORD"])
            smtp.send_message(msg)
        return True
    except (OSError,ValueError,KeyError,smtplib.SMTPException): return False

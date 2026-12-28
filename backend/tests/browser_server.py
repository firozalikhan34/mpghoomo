"""Test-only production UI fixture. Never run this against real data."""
import os
import secrets
from pathlib import Path
from fastapi.staticfiles import StaticFiles
from sqlalchemy.engine import make_url
from backend.api import app,Base,Account,Record,PH,uid,now
import uvicorn
if os.getenv("APP_ENV")=="production" or not (make_url(str(app.state.engine.url)).database or "").endswith("browser_test.db"):
    raise RuntimeError("Use the isolated browser test database")
os.environ["BUSINESS_PHONE_OTP_REQUIRED"]="0"  # Test-only signup policy for the isolated fixture.
from backend import onboarding
onboarding.due=lambda db,r:False  # Existing business profile browser regression fixture; fee gate covered by API tests.
root=Path(os.environ["BROWSER_WEB_ROOT"])
if not (root/"index.html").exists(): raise RuntimeError("Stage the web release first")
Base.metadata.create_all(app.state.engine)
with app.state.factory() as db:
    db.add(Account(id=uid(),email="admin@example.test",password=PH.hash("Browser-test-password-123"),name="Browser admin",role="admin",invite_code=secrets.token_hex(12),referred_by=None,created=now()))
    d={"title":"Test heritage village","hindi":"परीक्षण गाँव","district":"Indore","category":"Heritage","latitude":22.3,"longitude":75.7,"description":"Published browser fixture","featured":True,"hidden":False,"source":"https://example.org/"}
    db.add(Record(id="browser-place",kind="destinations",owner_id=None,status="approved",version=4,draft=d,published=d,published_media_id=None,published_destination_id=None,updated=now(),review_note=""))
    a={"title":"Test attraction","destinationId":"browser-place","category":"Heritage","description":"Published attraction","source":"https://example.org/"}
    db.add(Record(id="browser-attraction",kind="attractions",owner_id=None,status="approved",version=4,draft=a,published=a,published_media_id=None,published_destination_id="browser-place",updated=now(),review_note=""))
    # Synthetic story fixtures exercise the compact rail without adding public production content.
    for i in range(1,7):
        r={"title":f"Test creator story {i}","creator":"Test creator","destinationId":"browser-place","category":"Vlog","source":f"https://www.youtube.com/watch?v=testReel{i:03d}"}
        db.add(Record(id=f"browser-reel-{i}",kind="reels",owner_id=None,status="approved",version=4,draft=r,published=r,published_media_id=None,published_destination_id="browser-place",updated=now(),review_note=""))
    db.commit()
app.mount("/",StaticFiles(directory=str(root),html=True),name="test-web")
uvicorn.run(app,host="127.0.0.1",port=8765,log_level="warning")

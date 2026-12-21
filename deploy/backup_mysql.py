#!/usr/bin/env python3
"""Run with protected backend.env loaded. Creates a mode-0600 compressed MySQL backup."""
import gzip
import os
import subprocess
import tempfile
from datetime import datetime,timezone
from pathlib import Path
from sqlalchemy.engine import make_url
def quoted(v): return '"'+str(v or "").replace("\\","\\\\").replace('"','\\"').replace("\n","\\n").replace("\r","\\r")+'"'
def main():
    os.umask(0o077)
    url=make_url(os.environ["DATABASE_URL"])
    if url.drivername!="mysql+pymysql" or not url.database: raise SystemExit("MySQL database required")
    root=Path(os.environ.get("MPGHOOMO_BACKUP_DIR","/var/backups/mpghoomo"));root.mkdir(mode=0o700,parents=True,exist_ok=True)
    final=root/("mpghoomo-"+datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")+".sql.gz")
    with tempfile.NamedTemporaryFile(mode="w",prefix="mpghoomo-mysql-",delete=True) as cfg:
        cfg.write("[client]\nuser="+quoted(url.username)+"\npassword="+quoted(url.password)+"\nhost="+quoted(url.host or "127.0.0.1")+"\nport="+str(url.port or 3306)+"\n");cfg.flush()
        partial=final.with_suffix(".partial")
        try:
            with gzip.open(partial,"wb") as output:
                proc=subprocess.Popen(["mysqldump","--defaults-extra-file="+cfg.name,"--single-transaction","--quick","--no-tablespaces","--set-gtid-purged=OFF","--hex-blob","--databases",url.database],stdout=subprocess.PIPE)
                while True:
                    data=proc.stdout.read(1024*1024)
                    if not data: break
                    output.write(data)
                if proc.wait()!=0: raise RuntimeError("mysqldump failed")
            with gzip.open(partial,"rb") as check:
                while check.read(1024*1024): pass
            os.replace(partial,final);print(final)
        finally:
            if partial.exists():partial.unlink()
if __name__=="__main__":main()

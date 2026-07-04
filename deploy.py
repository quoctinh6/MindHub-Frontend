# -*- coding: utf-8 -*-
"""
MindHub Frontend deployer (FTP).

Chỉ cần điền FTP_* vào file .env (cùng thư mục) rồi chạy:
    py deploy.py            # npm run build + upload dist/ lên web
    py deploy.py --no-build # bỏ qua build, chỉ upload dist/ có sẵn

.env cần:
    FTP_HOST=62.171.157.22
    FTP_USER=xam
    FTP_PASS=xxxxxxxx
    FTP_ROOT=default        # thư mục gốc web trên host (SPA docroot)
    # FTP_PORT=21           # tuỳ chọn
"""
import os
import sys
import io
import re
import ftplib
import subprocess

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

HERE = os.path.dirname(os.path.abspath(__file__))
DIST = os.path.join(HERE, "dist")


def load_env():
    """Đọc FTP_* từ .env (ưu tiên) rồi .env.deploy."""
    cfg = {}
    for fname in (".env", ".env.deploy"):
        path = os.path.join(HERE, fname)
        if not os.path.exists(path):
            continue
        for line in open(path, encoding="utf-8"):
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            cfg.setdefault(k.strip(), v.strip().strip('"').strip("'"))
    missing = [k for k in ("FTP_HOST", "FTP_USER", "FTP_PASS") if not cfg.get(k)]
    if missing:
        sys.exit(f"[!] Thiếu {', '.join(missing)} trong .env (cạnh file deploy.py).")
    return cfg


def connect(cfg):
    ftp = ftplib.FTP()
    ftp.connect(cfg["FTP_HOST"], int(cfg.get("FTP_PORT", 21)), timeout=30)
    ftp.login(cfg["FTP_USER"], cfg["FTP_PASS"])
    ftp.set_pasv(True)
    print(f"[+] FTP connected: {cfg['FTP_USER']}@{cfg['FTP_HOST']}")
    return ftp


def ensure_cwd(ftp, root):
    try:
        ftp.cwd("/")
    except Exception:
        pass
    for part in [p for p in root.replace("\\", "/").split("/") if p]:
        try:
            ftp.cwd(part)
        except ftplib.error_perm:
            ftp.mkd(part)
            ftp.cwd(part)


def build():
    print("[*] npm run build ...")
    if subprocess.run("npm run build", shell=True, cwd=HERE).returncode != 0:
        sys.exit("[!] Build thất bại.")
    if not os.path.isdir(DIST):
        sys.exit("[!] Không thấy dist/ sau khi build.")


def deploy(cfg):
    if not os.path.isdir(DIST):
        sys.exit("[!] Chưa có dist/. Chạy 'npm run build' hoặc bỏ --no-build.")
    ftp = connect(cfg)
    ensure_cwd(ftp, cfg.get("FTP_ROOT", "").strip("/"))
    base = ftp.pwd().rstrip("/")
    print(f"[+] Deploy vào: {base or '/'}")

    assets = f"{base}/assets"
    try:
        ftp.mkd(assets)
    except Exception:
        pass
    # Xoá asset băm cũ (Vite) tránh tích rác
    old = []
    try:
        ftp.retrlines(f"LIST {assets}", old.append)
    except Exception:
        pass
    for line in old:
        p = line.split(maxsplit=8)
        if len(p) >= 9 and line[0] != "d":
            try:
                ftp.delete(f"{assets}/{p[8]}")
            except Exception:
                pass

    def put(local, remote):
        with open(local, "rb") as f:
            ftp.storbinary(f"STOR {remote}", f)
        print(f"    -> {remote}")

    for fn in os.listdir(os.path.join(DIST, "assets")):
        put(os.path.join(DIST, "assets", fn), f"{assets}/{fn}")
    for fn in os.listdir(DIST):
        lp = os.path.join(DIST, fn)
        if os.path.isfile(lp):
            put(lp, f"{base}/{fn}")

    # Verify index.html trỏ đúng asset đang có
    v = io.BytesIO()
    ftp.retrbinary(f"RETR {base}/index.html", v.write)
    refs = re.findall(r"assets/[A-Za-z0-9._-]+", v.getvalue().decode("utf-8", "replace"))
    lst, have = [], []
    ftp.retrlines(f"LIST {assets}", lst.append)
    for line in lst:
        p = line.split(maxsplit=8)
        if len(p) >= 9 and line[0] != "d":
            have.append(p[8])
    ftp.quit()
    ok = all(any(r.endswith(a) for a in have) for r in refs)
    print(f"[+] Xong. index.html refs={refs} | asset đủ: {ok}")
    if not ok:
        sys.exit("[!] Cảnh báo: index.html trỏ asset không tồn tại trên server.")


if __name__ == "__main__":
    cfg = load_env()
    if "--no-build" not in sys.argv:
        build()
    deploy(cfg)
    print("[OK] Frontend da len web. Ctrl+F5 de xem ban moi.")

"""Authenticated encrypted snapshot archives; not live SQLite encryption."""
import getpass
import hashlib
import os
import secrets
from pathlib import Path

MAGIC=b"CAMPUSVAULT1"
LIMIT=64*1024*1024

def derive(password,salt):
    if len(password)<12:
        raise ValueError("Use a passphrase of at least 12 characters")
    return hashlib.scrypt(password.encode("utf-8"),salt=salt,n=2**15,r=8,p=1,dklen=32,maxmem=128*1024*1024)

def seal_bytes(data,password):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    if len(data)>LIMIT or not data.startswith(b"SQLite format 3\x00"):
        raise ValueError("Expected a SQLite snapshot up to 64 MiB")
    salt=secrets.token_bytes(16); nonce=secrets.token_bytes(12)
    header=MAGIC+salt+nonce
    return header+AESGCM(derive(password,salt)).encrypt(nonce,data,header)

def unseal_bytes(blob,password):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    if not blob.startswith(MAGIC) or not len(MAGIC)+44<=len(blob)<=LIMIT+len(MAGIC)+44:
        raise ValueError("Invalid vault format")
    n=len(MAGIC); salt=blob[n:n+16];nonce=blob[n+16:n+28];header=blob[:n+28]
    data=AESGCM(derive(password,salt)).decrypt(nonce,blob[n+28:],header)
    if not data.startswith(b"SQLite format 3\x00"):
        raise ValueError("Archive is not a SQLite snapshot")
    return data

def save_new(path,data):
    path=Path(path)
    # Exclusive creation: never overwrite a previous backup.
    fd=os.open(path,os.O_WRONLY|os.O_CREAT|os.O_EXCL,0o600)
    try:
        with os.fdopen(fd,"wb") as out:
            out.write(data);out.flush();os.fsync(out.fileno())
    except BaseException:
        path.unlink(missing_ok=True);raise
    return path

def interactive_vault(seal,unseal,data_dir):
    source=Path(seal or unseal).resolve()
    if not source.is_file() or source.stat().st_size>LIMIT+128:
        raise SystemExit("Choose an existing snapshot or archive within the 64 MiB limit")
    if source==Path(data_dir,"campus-demo.sqlite3").resolve():
        raise SystemExit("Use a saved snapshot, not the live database.")
    password=getpass.getpass("Vault passphrase (12+ characters): ")
    try:
        if seal:
            if password!=getpass.getpass("Confirm passphrase: "): raise ValueError("Passphrases differ")
            out=save_new(source.with_suffix(".campusvault"),seal_bytes(source.read_bytes(),password))
        else:
            directory=Path(data_dir,"backups");directory.mkdir(exist_ok=True)
            out=save_new(directory/f"campus-unsealed-{secrets.token_hex(6)}.sqlite3",unseal_bytes(source.read_bytes(),password))
        print("Saved:",out)
        print("Original file retained. Decrypted snapshots and live database are plaintext.")
    except ImportError:
        raise SystemExit("Vault cryptography dependency unavailable on this platform; use desktop edition.")
    except Exception as exc:
        from cryptography.exceptions import InvalidTag
        if isinstance(exc,InvalidTag):
            message="Wrong passphrase or archive authentication failed. No output was written."
        elif isinstance(exc,FileExistsError):
            message="Destination already exists. Original files retained; choose another snapshot or archive."
        elif isinstance(exc,ValueError):
            message=str(exc)
        elif isinstance(exc,OSError):
            message="File access failed. Check storage and permissions."
        else:
            message="Vault operation failed. No overwrite performed."
        raise SystemExit(message) from exc

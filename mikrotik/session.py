"""
session.py — Session Manager
Simpan & load kredensial terakhir agar tidak perlu input ulang.
Disimpan di file .mt_session.json di folder mikrotik/.
"""

import json
import os
import datetime
from typing import Optional, Dict

SESSION_FILE = os.path.join(os.path.dirname(__file__), ".mt_session.json")


class SessionManager:

    @staticmethod
    def save(host: str, user: str, password: str):
        """Simpan sesi ke file JSON."""
        try:
            data = {
                "host":     host,
                "user":     user,
                "pass":     password,
                "saved_at": datetime.datetime.now().isoformat(),
            }
            with open(SESSION_FILE, "w") as f:
                json.dump(data, f, indent=2)
        except Exception:
            pass  # Tidak fatal

    @staticmethod
    def load() -> Optional[Dict]:
        """Load sesi dari file JSON. Return None jika tidak ada."""
        try:
            if os.path.exists(SESSION_FILE):
                with open(SESSION_FILE) as f:
                    return json.load(f)
        except Exception:
            pass
        return None

    @staticmethod
    def clear():
        """Hapus sesi tersimpan."""
        try:
            if os.path.exists(SESSION_FILE):
                os.remove(SESSION_FILE)
        except Exception:
            pass

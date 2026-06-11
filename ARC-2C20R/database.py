import sqlite3
import threading
from typing import Optional, Dict, Any, List
from datetime import datetime, timedelta

class Database:
    _instance = None
    _lock = threading.Lock()
    
    def __new__(cls, db_path="database.db"):
        with cls._lock:
            if cls._instance is None:
                cls._instance = super().__new__(cls)
                cls._instance._init_db(db_path)
            return cls._instance
    
    def _init_db(self, db_path):
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._create_tables()
        self._seed_settings()
    
    def _create_tables(self):
        c = self.conn.cursor()
        c.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                user_id INTEGER PRIMARY KEY,
                username TEXT,
                first_name TEXT,
                language TEXT DEFAULT 'ru',
                tariff TEXT DEFAULT 'free',
                premium_until TEXT,
                checks_today INTEGER DEFAULT 0,
                last_check_date TEXT,
                search_mode TEXT DEFAULT 'default',
                balance REAL DEFAULT 0.0,
                referrer_id INTEGER,
                referrals_count INTEGER DEFAULT 0,
                registered_at TEXT DEFAULT (datetime('now')),
                is_blocked INTEGER DEFAULT 0
            );
            
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT
            );
            
            CREATE TABLE IF NOT EXISTS sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                filename TEXT UNIQUE,
                phone TEXT,
                is_active INTEGER DEFAULT 1,
                last_used TEXT,
                error_count INTEGER DEFAULT 0
            );
            
            CREATE TABLE IF NOT EXISTS payments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                amount REAL,
                tariff TEXT,
                method TEXT,
                status TEXT DEFAULT 'pending',
                created_at TEXT DEFAULT (datetime('now'))
            );
            
            CREATE TABLE IF NOT EXISTS search_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                username TEXT,
                mode TEXT,
                found INTEGER DEFAULT 0,
                created_at TEXT DEFAULT (datetime('now'))
            );
            
            CREATE TABLE IF NOT EXISTS referrals (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                referrer_id INTEGER,
                referred_id INTEGER,
                reward_days INTEGER DEFAULT 0,
                created_at TEXT DEFAULT (datetime('now'))
            );
        """)
        self.conn.commit()
    
    def _seed_settings(self):
        defaults = {
            'support_username': 'kostyasafe',
            'bot_active': '1',
        }
        c = self.conn.cursor()
        for k, v in defaults.items():
            c.execute("INSERT OR IGNORE INTO settings (key, value) VALUES (?, ?)", (k, v))
        self.conn.commit()
    
    def get_setting(self, key: str) -> str:
        c = self.conn.cursor()
        c.execute("SELECT value FROM settings WHERE key=?", (key,))
        row = c.fetchone()
        return row['value'] if row else None
    
    def set_setting(self, key: str, value: str):
        c = self.conn.cursor()
        c.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, value))
        self.conn.commit()
    
    def get_user(self, user_id: int) -> Optional[Dict]:
        c = self.conn.cursor()
        c.execute("SELECT * FROM users WHERE user_id=?", (user_id,))
        row = c.fetchone()
        return dict(row) if row else None
    
    def add_user(self, user_id: int, username: str = "", first_name: str = "", language: str = "ru", referrer_id: int = None):
        c = self.conn.cursor()
        c.execute("""
            INSERT OR IGNORE INTO users (user_id, username, first_name, language, referrer_id) 
            VALUES (?, ?, ?, ?, ?)
        """, (user_id, username, first_name, language, referrer_id))
        
        # Увеличиваем счетчик рефералов у реферера
        if referrer_id:
            c.execute("UPDATE users SET referrals_count = referrals_count + 1 WHERE user_id = ?", (referrer_id,))
            c.execute("INSERT INTO referrals (referrer_id, referred_id) VALUES (?, ?)", (referrer_id, user_id))
        
        self.conn.commit()
    
    def update_user(self, user_id: int, **kwargs):
        fields = ', '.join(f"{k}=?" for k in kwargs)
        values = list(kwargs.values()) + [user_id]
        c = self.conn.cursor()
        c.execute(f"UPDATE users SET {fields} WHERE user_id=?", values)
        self.conn.commit()
    
    def is_premium(self, user_id: int) -> bool:
        user = self.get_user(user_id)
        if not user or user.get('tariff') == 'free':
            return False
        
        premium_until = user.get('premium_until')
        if not premium_until:
            return False
        
        try:
            until = datetime.fromisoformat(premium_until)
            return datetime.now() < until
        except:
            return False
    
    def get_checks_limit(self, user_id: int) -> int:
        from config import FREE_CHECKS_PER_DAY, TARIFFS
        
        user = self.get_user(user_id)
        if not user:
            return 0
        
        if self.is_premium(user_id):
            tariff = user.get('tariff', 'free')
            if tariff in TARIFFS:
                limit = TARIFFS[tariff]['checks_per_day']
                return limit if limit != -1 else 999999  # безлимит
        
        return FREE_CHECKS_PER_DAY
    
    def can_check(self, user_id: int) -> bool:
        user = self.get_user(user_id)
        if not user or user.get('is_blocked'):
            return False
        
        limit = self.get_checks_limit(user_id)
        if limit >= 999999:  # безлимит
            return True
        
        today = datetime.now().strftime('%Y-%m-%d')
        if user.get('last_check_date') != today:
            self.update_user(user_id, checks_today=0, last_check_date=today)
            return True
        
        return user.get('checks_today', 0) < limit
    
    def use_check(self, user_id: int) -> bool:
        if not self.can_check(user_id):
            return False
        
        user = self.get_user(user_id)
        today = datetime.now().strftime('%Y-%m-%d')
        
        if user.get('last_check_date') != today:
            self.update_user(user_id, checks_today=1, last_check_date=today)
        else:
            self.update_user(user_id, checks_today=user.get('checks_today', 0) + 1)
        
        return True
    
    def add_premium_days(self, user_id: int, days: int):
        user = self.get_user(user_id)
        if not user:
            return
        
        current_until = user.get('premium_until')
        if current_until:
            try:
                until = datetime.fromisoformat(current_until)
                if until > datetime.now():
                    new_until = until + timedelta(days=days)
                else:
                    new_until = datetime.now() + timedelta(days=days)
            except:
                new_until = datetime.now() + timedelta(days=days)
        else:
            new_until = datetime.now() + timedelta(days=days)
        
        self.update_user(user_id, premium_until=new_until.isoformat())
    
    def activate_premium(self, user_id: int, tariff: str, duration_days: int):
        until = datetime.now() + timedelta(days=duration_days)
        self.update_user(user_id, tariff=tariff, premium_until=until.isoformat())
    
    def add_search_history(self, user_id: int, username: str, mode: str, found: bool):
        c = self.conn.cursor()
        c.execute("""
            INSERT INTO search_history (user_id, username, mode, found) 
            VALUES (?, ?, ?, ?)
        """, (user_id, username, mode, 1 if found else 0))
        self.conn.commit()
    
    def get_search_stats(self, user_id: int) -> Dict:
        c = self.conn.cursor()
        total = c.execute("SELECT COUNT(*) FROM search_history WHERE user_id=?", (user_id,)).fetchone()[0]
        found = c.execute("SELECT COUNT(*) FROM search_history WHERE user_id=? AND found=1", (user_id,)).fetchone()[0]
        return {'total': total, 'found': found}
    
    def get_all_users(self) -> List[Dict]:
        c = self.conn.cursor()
        c.execute("SELECT * FROM users")
        return [dict(r) for r in c.fetchall()]
    
    def get_stats(self) -> Dict:
        c = self.conn.cursor()
        total = c.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        today_new = c.execute("SELECT COUNT(*) FROM users WHERE date(registered_at)=date('now')").fetchone()[0]
        premium_count = c.execute("SELECT COUNT(*) FROM users WHERE tariff != 'free' AND premium_until > datetime('now')").fetchone()[0]
        total_income = c.execute("SELECT COALESCE(SUM(amount),0) FROM payments WHERE status='completed'").fetchone()[0]
        
        return {
            'total': total,
            'today_new': today_new,
            'premium_count': premium_count,
            'total_income': total_income
        }
    
    def add_session(self, filename: str, phone: str):
        c = self.conn.cursor()
        c.execute("INSERT OR IGNORE INTO sessions (filename, phone) VALUES (?, ?)", (filename, phone))
        self.conn.commit()
    
    def get_active_sessions(self) -> List[Dict]:
        c = self.conn.cursor()
        c.execute("SELECT * FROM sessions WHERE is_active=1")
        return [dict(r) for r in c.fetchall()]
    
    def add_payment(self, user_id: int, amount: float, tariff: str, method: str, status: str = 'pending'):
        c = self.conn.cursor()
        c.execute("""
            INSERT INTO payments (user_id, amount, tariff, method, status) 
            VALUES (?, ?, ?, ?, ?)
        """, (user_id, amount, tariff, method, status))
        self.conn.commit()
        return c.lastrowid
    
    def update_payment_status(self, payment_id: int, status: str):
        c = self.conn.cursor()
        c.execute("UPDATE payments SET status=? WHERE id=?", (status, payment_id))
        self.conn.commit()
    
    def get_referral_stats(self, user_id: int) -> Dict:
        c = self.conn.cursor()
        user = self.get_user(user_id)
        referrals = user.get('referrals_count', 0) if user else 0
        
        total_rewards = c.execute("""
            SELECT COALESCE(SUM(reward_days), 0) FROM referrals WHERE referrer_id=?
        """, (user_id,)).fetchone()[0]
        
        return {
            'referrals': referrals,
            'total_reward_days': total_rewards
        }

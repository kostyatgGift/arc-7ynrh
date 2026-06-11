import asyncio
import aiohttp
import re
import random
import string
from typing import Dict, Optional, List

# Telegram клиент
try:
    from telethon import TelegramClient, functions
    TELEGRAM_AVAILABLE = True
except ImportError:
    TELEGRAM_AVAILABLE = False

from database import Database
from config import SESSION_FILES_DIR, API_ID, API_HASH, OPENROUTER_API_KEY, OPENROUTER_MODEL

class UsernameChecker:
    def __init__(self):
        self.db = Database()
        self.session_pool = []
        if API_ID and API_HASH:
            self._load_sessions()
    
    def _load_sessions(self):
        if not TELEGRAM_AVAILABLE or not API_ID or not API_HASH:
            return
        sessions = self.db.get_active_sessions()
        for s in sessions:
            try:
                path = SESSION_FILES_DIR + s['filename']
                client = TelegramClient(path, API_ID, API_HASH)
                self.session_pool.append(client)
            except:
                pass
    
    async def check_telegram(self, username: str) -> Dict:
        """Проверка юзернейма в Telegram через сессии и Fragment"""
        result = {'platform': 'telegram', 'status': 'unknown', 'details': '', 'available': False}
        
        # Параллельно проверяем Fragment
        fragment_result = await self._check_fragment(username)
        
        # Проверка через Telegram сессии
        tg_free = None
        for client in self.session_pool:
            try:
                await client.connect()
                if not await client.is_user_authorized():
                    continue
                req = await client(functions.account.CheckUsernameRequest(username=username))
                tg_free = req
                await client.disconnect()
                break
            except Exception as e:
                continue
        
        # Анализ результатов
        if tg_free is True:
            result['status'] = 'free'
            result['available'] = True
            result['details'] = 'Свободен в Telegram'
            if fragment_result and 'price' in fragment_result:
                result['details'] += f' | На Fragment: {fragment_result["price"]} TON'
        elif tg_free is False:
            result['status'] = 'taken'
            result['available'] = False
            result['details'] = 'Занят в Telegram'
        else:
            # Fallback на Fragment
            if fragment_result:
                if fragment_result.get('available'):
                    result['status'] = 'free'
                    result['available'] = True
                    result['details'] = 'Свободен (по данным Fragment)'
                else:
                    result['status'] = 'taken'
                    result['available'] = False
                    result['details'] = 'Занят в Telegram'
            else:
                result['status'] = 'unknown'
                result['available'] = False
                result['details'] = 'Не удалось проверить'
        
        return result
    
    async def _check_fragment(self, username: str) -> Optional[Dict]:
        """Проверка через Fragment"""
        try:
            timeout = aiohttp.ClientTimeout(total=15)
            async with aiohttp.ClientSession(timeout=timeout) as session:
                url = f"https://fragment.com/username/{username}"
                headers = {
                    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36',
                    'Accept': 'text/html,application/json,*/*'
                }
                async with session.get(url, headers=headers) as resp:
                    if resp.status == 200:
                        text = await resp.text()
                        if 'tg-action_button-buy' in text or 'is-available' in text:
                            price_match = re.search(r'(\d+[.,]?\d*)\s*TON', text)
                            price = price_match.group(1) if price_match else '?'
                            return {'available': True, 'price': price}
                        elif 'is-unavailable' in text or 'tg-action_button-connect' in text:
                            return {'available': False, 'price': None}
                        else:
                            return {'available': True, 'price': None}
                    return None
        except:
            return None
    
    async def generate_usernames_random(self, length: int = 6, count: int = 10) -> List[str]:
        """Генерация случайных юзернеймов (дефолт режим)"""
        chars = string.ascii_lowercase + string.digits
        results = []
        
        for _ in range(count * 3):
            name = ''.join(random.choice(chars) for _ in range(length))
            
            # Проверка на валидность
            if name not in results and not name.isdigit() and name[0].isalpha():
                results.append(name)
            
            if len(results) >= count:
                break
        
        return results[:count]
    
    async def generate_usernames_ai(self, count: int = 5) -> List[str]:
        """Генерация красивых юзернеймов через OpenRouter AI"""
        if not OPENROUTER_API_KEY:
            return await self.generate_usernames_random(5, count)
        
        try:
            timeout = aiohttp.ClientTimeout(total=30)
            async with aiohttp.ClientSession(timeout=timeout) as session:
                url = "https://openrouter.ai/api/v1/chat/completions"
                headers = {
                    "Authorization": f"Bearer {OPENROUTER_API_KEY}",
                    "Content-Type": "application/json"
                }
                
                prompt = f"""Generate {count} PREMIUM elite Telegram usernames - the most stylish and rare in the world.
Requirements:
- Exactly 5 letters
- ONLY lowercase English letters (a-z) - NO NUMBERS, NO DIGITS AT ALL
- Must start with a letter
- Should be SUPER cool, memorable and exclusive (like: vexor, zylux, nexus, vortx, qrystal, zynth, luxor, exion, vynix)
- Premium patterns: double letters, x/z/q letters, symmetrical, aesthetic combinations
- No numbers, no underscores, no digits
- Each should be unique, elite and stylish

Return ONLY the usernames, one per line, nothing else."""
                
                payload = {
                    "model": OPENROUTER_MODEL,
                    "messages": [
                        {"role": "user", "content": prompt}
                    ],
                    "temperature": 0.9,
                    "max_tokens": 100
                }
                
                async with session.post(url, headers=headers, json=payload) as resp:
                    if resp.status == 200:
                        data = await resp.json()
                        content = data['choices'][0]['message']['content']
                        
                        # Парсим юзернеймы из ответа
                        usernames = []
                        for line in content.strip().split('\n'):
                            line = line.strip().lower()
                            # Убираем всякие префиксы типа "1.", "-", "*"
                            line = re.sub(r'^[\d\.\-\*\s]+', '', line)
                            # Берём только буквы
                            line = re.sub(r'[^a-z]', '', line)
                            
                            if len(line) == 5 and line.isalpha():
                                usernames.append(line)
                        
                        if len(usernames) >= count:
                            return usernames[:count]
        except Exception as e:
            print(f"AI generation error: {e}")
        
        # Fallback на случайную генерацию
        return await self.generate_usernames_random(5, count)
    
    async def search_available(self, mode: str = "default", count: int = 1) -> List[Dict]:
        """Поиск доступных юзернеймов"""
        results = []
        
        # Генерируем кандидатов
        if mode == "beautiful":
            candidates = await self.generate_usernames_ai(count * 20)  # генерируем с запасом
        else:
            candidates = await self.generate_usernames_random(6, count * 30)
        
        # Проверяем кандидатов
        checked = 0
        for username in candidates:
            if len(results) >= count:
                break
            
            checked += 1
            result = await self.check_telegram(username)
            
            if result['available']:
                results.append({
                    'username': username,
                    'status': result['status'],
                    'details': result['details'],
                    'checked': checked
                })
            
            # Небольшая задержка чтобы не спамить
            await asyncio.sleep(0.1)
        
        return results

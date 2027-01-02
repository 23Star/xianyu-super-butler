"""Per-user conversation preferences and bounded public-avatar lookup."""
import asyncio
import time
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from utils.xianyu_seller_api import XianyuSellerAPI, parse_user_profile


class PreferenceUpdate(BaseModel):
    pinned: bool | None = None
    hidden: bool | None = None


def create_chat_preferences_router(get_current_user, db_manager):
    router = APIRouter(prefix='/chat/preferences')
    avatar_gate = asyncio.Semaphore(1)
    last_lookup = [0.0]

    def check_account(account_id, user):
        if account_id not in db_manager.get_all_cookies(user['user_id']):
            raise HTTPException(404, '账号不存在')

    def init_tables():
        with db_manager.lock:
            db_manager.conn.execute('''CREATE TABLE IF NOT EXISTS chat_conversation_preferences (
                owner_id INTEGER NOT NULL, account_id TEXT NOT NULL, cid TEXT NOT NULL,
                pinned INTEGER NOT NULL DEFAULT 0, hidden INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY(owner_id, account_id, cid))''')
            db_manager.conn.execute('''CREATE TABLE IF NOT EXISTS chat_avatar_cache (
                owner_id INTEGER NOT NULL, account_id TEXT NOT NULL, buyer_id TEXT NOT NULL,
                url TEXT NOT NULL DEFAULT '', checked_at REAL NOT NULL,
                PRIMARY KEY(owner_id, account_id, buyer_id))''')
            db_manager.conn.commit()

    @router.get('/{account_id}')
    def list_preferences(account_id: str, user=Depends(get_current_user)):
        check_account(account_id, user)
        init_tables()
        with db_manager.lock:
            rows = db_manager.conn.execute(
                'SELECT cid,pinned,hidden FROM chat_conversation_preferences WHERE owner_id=? AND account_id=?',
                (user['user_id'], account_id)).fetchall()
        return {'preferences': {cid: {'pinned': bool(pin), 'hidden': bool(hide)} for cid, pin, hide in rows}}

    @router.put('/{account_id}/{cid}')
    def update_preference(account_id: str, cid: str, change: PreferenceUpdate, user=Depends(get_current_user)):
        check_account(account_id, user)
        if not cid or len(cid) > 256:
            raise HTTPException(400, '无效会话')
        init_tables()
        with db_manager.lock:
            db_manager.conn.execute('INSERT OR IGNORE INTO chat_conversation_preferences(owner_id,account_id,cid) VALUES(?,?,?)',
                (user['user_id'], account_id, cid))
            if change.pinned is not None:
                db_manager.conn.execute('UPDATE chat_conversation_preferences SET pinned=? WHERE owner_id=? AND account_id=? AND cid=?',
                    (int(change.pinned), user['user_id'], account_id, cid))
            if change.hidden is not None:
                db_manager.conn.execute('UPDATE chat_conversation_preferences SET hidden=? WHERE owner_id=? AND account_id=? AND cid=?',
                    (int(change.hidden), user['user_id'], account_id, cid))
            db_manager.conn.commit()
        return {'success': True}

    @router.get('/{account_id}/avatar/{buyer_id}')
    async def buyer_avatar(account_id: str, buyer_id: str, user=Depends(get_current_user)):
        check_account(account_id, user)
        if not buyer_id.isdigit() or len(buyer_id) > 32:
            raise HTTPException(400, '无效买家 ID')
        init_tables()
        key = (user['user_id'], account_id, buyer_id)
        with db_manager.lock:
            row = db_manager.conn.execute('SELECT url,checked_at FROM chat_avatar_cache WHERE owner_id=? AND account_id=? AND buyer_id=?', key).fetchone()
        if row and time.time() - row[1] < (86400 * (7 if row[0] else 1)):
            return {'url': row[0]}
        async with avatar_gate:
            wait = max(0, 2 - (time.monotonic() - last_lookup[0]))
            if wait:
                await asyncio.sleep(wait)
            last_lookup[0] = time.monotonic()
            details = db_manager.get_cookie_details(account_id) or {}
            cookie = details.get('value') or ''
            if not cookie:
                return {'url': ''}
            api = XianyuSellerAPI(account_id, cookie)
            try:
                profile = parse_user_profile(await api.get_user_profile(buyer_id))
                url = profile.get('avatar_url') or ''
                if not url.startswith('https://'):
                    url = ''
            except Exception:
                url = ''
            finally:
                await api.close()
            with db_manager.lock:
                db_manager.conn.execute('INSERT OR REPLACE INTO chat_avatar_cache VALUES(?,?,?,?,?)', (*key, url, time.time()))
                db_manager.conn.commit()
            return {'url': url}

    return router

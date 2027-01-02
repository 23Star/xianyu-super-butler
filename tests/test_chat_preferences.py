"""Conversation preferences and avatar lookup stay scoped to the owner account."""
import sqlite3
import threading
import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.routers.chat_preferences import create_chat_preferences_router


class FakeDB:
    def __init__(self):
        self.conn = sqlite3.connect(':memory:', check_same_thread=False)
        self.lock = threading.RLock()

    def get_all_cookies(self, owner_id):
        return {'seller': 'cookie'} if owner_id == 1 else {}

    def get_cookie_details(self, account_id):
        return {'value': 'cookie'}


class FakeAPI:
    calls = 0

    def __init__(self, account_id, cookie):
        self.assert_account = account_id

    async def get_user_profile(self, buyer_id):
        FakeAPI.calls += 1
        return {'module': {'base': {'avatar': {'avatar': 'http://example.com/avatar.jpg'}}}}

    async def close(self):
        pass


class ChatPreferencesTests(unittest.TestCase):
    def setUp(self):
        self.db = FakeDB()
        app = FastAPI()
        app.include_router(create_chat_preferences_router(lambda: {'user_id': 1}, self.db))
        self.client = TestClient(app)
        FakeAPI.calls = 0

    def tearDown(self):
        self.client.close()
        self.db.conn.close()

    def test_pin_and_hide_can_be_restored_independently(self):
        path = '/chat/preferences/seller/cid-1'
        self.assertEqual(self.client.put(path, json={'pinned': True, 'hidden': True}).status_code, 200)
        self.assertEqual(self.client.put(path, json={'hidden': False}).status_code, 200)
        self.assertEqual(self.client.get('/chat/preferences/seller').json()['preferences']['cid-1'],
                         {'pinned': True, 'hidden': False})
        self.assertEqual(self.client.get('/chat/preferences/other').status_code, 404)

    def test_avatar_lookup_is_cached_and_validated(self):
        with patch('app.routers.chat_preferences.XianyuSellerAPI', FakeAPI):
            path = '/chat/preferences/seller/avatar/123'
            self.assertEqual(self.client.get(path).json()['url'], 'https://example.com/avatar.jpg')
            self.assertEqual(self.client.get(path).json()['url'], 'https://example.com/avatar.jpg')
        self.assertEqual(FakeAPI.calls, 1)
        self.assertEqual(self.client.get('/chat/preferences/seller/avatar/invalid').status_code, 400)
        self.assertEqual(self.client.get('/chat/preferences/other/avatar/123').status_code, 404)


if __name__ == '__main__':
    unittest.main()

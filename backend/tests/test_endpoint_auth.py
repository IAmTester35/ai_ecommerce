import asyncio
import logging
import unittest
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from core import dependencies
from main import app
from models.contract import ContractPreviewRequest
from routers import contracts, notifications
from tests.fakes import FakeSupabase

ORDER = "order-of-alice"
ORPHAN_ORDER = "order-without-user"
SIGN_BODY = {"order_id": ORDER, "buyer_name": "Alice", "signature_text": "Alice"}


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


class EndpointAuthTestCase(unittest.TestCase):
    def setUp(self):
        logging.disable(logging.CRITICAL)
        self.addCleanup(logging.disable, logging.NOTSET)

        self.db = FakeSupabase(
            tokens={"alice": "u-alice", "bob": "u-bob", "manager": "u-manager", "owner": "u-owner"},
            tables={
                "profiles": [
                    {"id": "u-alice", "role": "user"},
                    {"id": "u-bob", "role": "user"},
                    {"id": "u-manager", "role": "manager"},
                    {"id": "u-owner", "role": "owner"},
                ],
                "orders": [
                    {"id": ORDER, "user_id": "u-alice"},
                    {"id": ORPHAN_ORDER, "user_id": None},
                ],
                "reviews": [{"id": "r1", "comment": None, "is_approved": False}],
            },
        )
        self.start_patch(patch.object(dependencies, "supabase", self.db))
        app.dependency_overrides[dependencies.get_supabase] = lambda: self.db
        self.addCleanup(app.dependency_overrides.clear)
        self.client = TestClient(app)

    def start_patch(self, patcher):
        mock = patcher.start()
        self.addCleanup(patcher.stop)
        return mock


class AdminOnlyEndpointsTest(EndpointAuthTestCase):
    ENDPOINTS = [
        ("/api/notifications/send", {"title": "t", "body": "b"}),
        ("/api/notifications/send-user", {"user_id": "u-bob", "title": "t", "body": "b"}),
        ("/api/reviews/moderate", {"review_id": "r1", "is_approved": True}),
        ("/api/reviews/batch-embed", None),
    ]

    def setUp(self):
        super().setUp()
        service = notifications.notification_service
        self.senders = [
            self.start_patch(patch.object(service, name, AsyncMock(return_value={"success": True})))
            for name in ("send_broadcast_notification", "send_user_notification")
        ]

    def assert_all(self, expected, headers):
        for path, body in self.ENDPOINTS:
            with self.subTest(path=path):
                self.assertEqual(self.client.post(path, json=body, headers=headers).status_code, expected)

    def assert_nothing_happened(self):
        for sender in self.senders:
            sender.assert_not_called()
        self.assertFalse(self.db.tables["reviews"][0]["is_approved"])

    def test_rejects_missing_token(self):
        self.assert_all(401, headers={})
        self.assert_nothing_happened()

    def test_rejects_invalid_token(self):
        self.assert_all(401, headers=bearer("forged"))
        self.assert_nothing_happened()

    def test_rejects_ordinary_user(self):
        self.assert_all(403, headers=bearer("alice"))
        self.assert_nothing_happened()

    def test_allows_manager(self):
        self.assert_all(200, headers=bearer("manager"))
        self.assertTrue(self.db.tables["reviews"][0]["is_approved"])

    def test_allows_owner(self):
        self.assert_all(200, headers=bearer("owner"))


class ContractAccessTest(EndpointAuthTestCase):
    def setUp(self):
        super().setUp()
        service = contracts.contract_service
        contract = asyncio.run(service.build_preview(ContractPreviewRequest(buyer_name="Alice")))
        for name, result in {
            "get_contract": contract,
            "generate_contract_for_order": contract,
            "sign_and_generate_contract": contract,
            "get_contract_pdf_bytes": (b"%PDF-", "contract.pdf"),
        }.items():
            self.start_patch(patch.object(service, name, AsyncMock(return_value=result)))

    def statuses(self, order_id, headers):
        return {
            "get": self.client.get(f"/api/contracts/{order_id}", headers=headers).status_code,
            "pdf": self.client.get(f"/api/contracts/{order_id}/pdf", headers=headers).status_code,
            "generate": self.client.post(f"/api/contracts/generate/{order_id}", headers=headers).status_code,
            "sign": self.client.post(
                "/api/contracts/sign", json={**SIGN_BODY, "order_id": order_id}, headers=headers
            ).status_code,
        }

    def assert_all(self, expected, order_id, headers):
        self.assertEqual(
            self.statuses(order_id, headers), dict.fromkeys(("get", "pdf", "generate", "sign"), expected)
        )

    def test_rejects_missing_token(self):
        self.assert_all(401, ORDER, headers={})

    def test_rejects_invalid_token(self):
        self.assert_all(401, ORDER, headers=bearer("forged"))

    def test_rejects_other_customer(self):
        self.assert_all(403, ORDER, headers=bearer("bob"))

    def test_rejects_customer_when_order_has_no_owner(self):
        self.assert_all(403, ORPHAN_ORDER, headers=bearer("bob"))

    def test_reports_unknown_order(self):
        self.assert_all(404, "missing", headers=bearer("bob"))

    def test_allows_order_owner(self):
        self.assert_all(200, ORDER, headers=bearer("alice"))

    def test_allows_manager(self):
        self.assert_all(200, ORDER, headers=bearer("manager"))

    def test_preview_stays_open_to_guests(self):
        response = self.client.post("/api/contracts/preview", json={"buyer_name": "Guest"})
        self.assertEqual(response.status_code, 200)


if __name__ == "__main__":
    unittest.main()

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from render_dashboard import ticket_details


class DashboardTests(unittest.TestCase):
    def test_archive_link_requires_same_show_and_preserves_unknown_status(self):
        event = dict(venue_id="suntory", hall="大ホール", start_datetime="2027-01-09T11:00:00+09:00",
                     ticket_status="UNKNOWN", ticket_checked_at="", event_status="UNKNOWN",
                     official_url="https://example.test/concert/11", ticket_url="")
        observation = dict(ticket_status="UNKNOWN", ticket_url="", checked_at="2026-12-04T21:18:00+09:00",
                           evidence_url=event["official_url"])
        old = dict(venue_id=event["venue_id"], hall=event["hall"], date="2027-01-09", start_time="11:00",
                   ticket_url="https://eticket.japanphil.or.jp/order-start.php?ko=123",
                   ticket_checked_at="2026-12-02T22:41:00+09:00", ticket_evidence="https://japanphil.or.jp/concert/123/")
        ticket = ticket_details(event, observation, old, True)
        self.assertEqual((ticket["button"], ticket["href"], ticket["status"]),
                         ("日本爱乐购票", old["ticket_url"], "UNKNOWN"))
        self.assertEqual(ticket["channel_evidence"], old["ticket_evidence"])
        for invalid in (dict(old, start_time="13:30"), dict(old, hall="ブルーローズ（小ホール）"),
                        dict(old, ticket_url="https://example.test/tickets"), dict(old, ticket_url="javascript:alert(1)"),
                        dict(old, ticket_url="https://[")):
            with self.subTest(invalid=invalid):
                ticket = ticket_details(event, observation, invalid, True)
                self.assertEqual((ticket["button"], ticket["href"]), ("查看官方详情", event["official_url"]))
        self.assertFalse(ticket_details(event, observation, old, False)["direct"])





if __name__ == "__main__":
    unittest.main()

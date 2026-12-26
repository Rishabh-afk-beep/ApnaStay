from datetime import datetime, timedelta, timezone
import jwt
from fastapi.testclient import TestClient

from app.core.config import get_settings


def _dev_token(uid: str, role: str, email: str | None = None, name: str | None = None) -> str:
    settings = get_settings()
    payload = {
        "uid": uid,
        "role": role,
        "exp": datetime.now(timezone.utc) + timedelta(hours=1),
    }
    if email:
        payload["email"] = email
    if name:
        payload["name"] = name
    return jwt.encode(payload, settings.dev_auth_secret, algorithm="HS256")


def test_health_check(client: TestClient):
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert "version" in data
    assert "timestamp" in data


def test_public_stats(client: TestClient):
    response = client.get("/api/v1/health/stats")
    assert response.status_code == 200
    data = response.json()
    assert data["verified_listings"] >= 1
    assert data["colleges_covered"] >= 1


def test_list_colleges(client: TestClient):
    response = client.get("/api/v1/colleges")
    assert response.status_code == 200
    data = response.json()
    assert isinstance(data, list)
    assert len(data) >= 1
    assert "college_id" in data[0]
    assert "name" in data[0]


def test_search_properties_global_and_college(client: TestClient):
    res_all = client.get("/api/v1/properties/search")
    assert res_all.status_code == 200
    assert res_all.json()["total"] >= 3

    res_college = client.get("/api/v1/properties/search", params={"college_id": "sample-college-1", "radius_km": 5})
    assert res_college.status_code == 200
    assert res_college.json()["total"] >= 1


def test_property_detail_redacts_owner_contact_for_guests(client: TestClient):
    owner_token = _dev_token("owner_demo", "owner", "owner@nearmycolleges.in", "Owner Demo")
    create_res = client.post(
        "/api/v1/owner/properties",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={
            "title": "Test Contact PG",
            "property_type": "pg",
            "primary_college_id": "sample-college-1",
            "address_text": "123 Campus Lane",
            "latitude": 17.386,
            "longitude": 78.487,
            "rent_min": 6000,
            "rent_max": 8000,
            "security_deposit": 5000,
            "owner_contact": "9876543210",
            "owner_whatsapp": "9876543210",
        },
    )
    assert create_res.status_code == 200
    prop_id = create_res.json()["property_id"]

    # Hidden before approval: guest gets 404, owner gets full detail
    assert client.get(f"/api/v1/properties/{prop_id}").status_code == 404
    assert client.get(
        f"/api/v1/properties/{prop_id}",
        headers={"Authorization": f"Bearer {owner_token}"},
    ).status_code == 200

    # Approve via admin
    admin_token = _dev_token("admin_demo", "admin", "admin@nearmycolleges.in", "Admin User")
    approve_res = client.patch(
        f"/api/v1/admin/properties/{prop_id}/approve",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert approve_res.status_code == 200

    # Guest can view approved property, but phone numbers are redacted
    guest_res = client.get(f"/api/v1/properties/{prop_id}")
    assert guest_res.status_code == 200
    assert guest_res.json()["owner_contact"] is None
    assert guest_res.json()["owner_whatsapp"] is None

    # Logged-in student sees contact numbers
    student_token = _dev_token("student_demo", "student", "student@nearmycolleges.in", "Student Demo")
    authed_res = client.get(
        f"/api/v1/properties/{prop_id}",
        headers={"Authorization": f"Bearer {student_token}"},
    )
    assert authed_res.status_code == 200
    assert authed_res.json()["owner_contact"] == "9876543210"


def test_owner_cannot_bypass_moderation_visibility(client: TestClient):
    owner_token = _dev_token("owner_demo", "owner", "owner@nearmycolleges.in", "Owner Demo")
    create_res = client.post(
        "/api/v1/owner/properties",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={
            "title": "Pending Bypass Test PG",
            "property_type": "pg",
            "primary_college_id": "sample-college-1",
            "address_text": "456 Campus Lane",
            "latitude": 17.386,
            "longitude": 78.487,
            "rent_min": 6000,
            "rent_max": 8000,
            "security_deposit": 5000,
        },
    )
    assert create_res.status_code == 200
    prop_id = create_res.json()["property_id"]

    patch_res = client.patch(
        f"/api/v1/owner/properties/{prop_id}",
        headers={"Authorization": f"Bearer {owner_token}"},
        json={"visibility_status": "live", "title": "Updated Pending PG"},
    )
    assert patch_res.status_code == 200
    assert patch_res.json()["title"] == "Updated Pending PG"
    assert patch_res.json()["visibility_status"] == "hidden"


def test_review_updates_property_rating_and_user_name(client: TestClient):
    student_token = _dev_token("student_demo", "student", "student@nearmycolleges.in", "Student Demo")
    review_res = client.post(
        "/api/v1/properties/p1/reviews",
        headers={"Authorization": f"Bearer {student_token}"},
        json={"rating": 5, "comment": "Great place!"},
    )
    assert review_res.status_code == 200
    assert review_res.json()["user_name"] == "Student Demo"

    detail_res = client.get("/api/v1/properties/p1")
    assert detail_res.status_code == 200
    assert detail_res.json()["review_count"] == 1
    assert detail_res.json()["rating_avg"] == 5.0


def test_blocked_user_is_rejected(client: TestClient):
    admin_token = _dev_token("admin_demo", "admin", "admin@nearmycolleges.in", "Admin User")
    block_res = client.patch(
        "/api/v1/admin/users/student_demo/status",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"status": "blocked", "reason": "Spam"},
    )
    assert block_res.status_code == 200

    student_token = _dev_token("student_demo", "student", "student@nearmycolleges.in", "Student Demo")
    me_res = client.get("/api/v1/me", headers={"Authorization": f"Bearer {student_token}"})
    assert me_res.status_code == 403

    # Restore student status for isolation
    client.patch(
        "/api/v1/admin/users/student_demo/status",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"status": "active"},
    )


def test_warm_endpoint_and_swr_cache(client: TestClient):
    warm_res = client.get("/api/v1/health/warm")
    assert warm_res.status_code == 200
    warm_data = warm_res.json()
    assert warm_data["status"] == "ok"
    assert warm_data["warmed"]["stats"] is True
    assert warm_data["warmed"]["colleges"] is True
    assert warm_data["warmed"]["search"] is True

    stats_res = client.get("/api/v1/health/stats")
    assert stats_res.status_code == 200
    assert "stale-while-revalidate" in stats_res.headers.get("cache-control", "")

    from app.services.cache_service import CacheService

    calls = 0

    def _loader():
        nonlocal calls
        calls += 1
        return {"count": calls}

    cache = CacheService()
    cache.delete("test:swr:key")
    first = cache.get_swr("test:swr:key", _loader, fresh_ttl=60, stale_ttl=300)
    second = cache.get_swr("test:swr:key", _loader, fresh_ttl=60, stale_ttl=300)
    assert first == {"count": 1}
    assert second == {"count": 1}
    assert calls == 1

    # Inject stale wrapper (fresh_until in the past) — must return stale immediately without blocking
    cache.set("test:swr:key", {"__swr__": True, "fresh_until": 0, "v": {"count": 99}}, ttl=300)
    stale_val = cache.get_swr("test:swr:key", _loader, fresh_ttl=60, stale_ttl=300, background_refresh=False)
    assert stale_val == {"count": 99}
    assert calls == 1
    cache.delete("test:swr:key")


def test_search_city_and_multiple_amenities(client):
    url = "/api/v1/properties/search"
    assert client.get(url, params={"city": "Warangal"}).json()["total"] == 0
    response = client.get(url, params={"city": "Hyderabad", "amenities": ["wifi", "parking"]})
    assert response.status_code == 200
    assert [p["property_id"] for p in response.json()["items"]] == ["p2"]
    assert client.get(url, params={"amenities": "gym", "city": "Warangal"}).json()["total"] == 0


def test_invalid_inquiries_are_rejected(client):
    for name, phone in [("   ", "9000000000"), ("Student", ""), ("Student", "wrong")]:
        assert client.post("/api/v1/properties/p1/inquiries", json={"name": name, "phone": phone}).status_code == 422


def test_production_storage_failure(client, monkeypatch):
    from app.repositories import firestore_client
    from firebase_admin import firestore

    def unavailable():
        raise ValueError("missing credentials")

    monkeypatch.setattr(get_settings(), "app_env", "production")
    monkeypatch.setattr(firestore_client, "_firestore_client", None)
    monkeypatch.setattr(firestore, "client", unavailable)
    assert client.get("/api/v1/health/ready").status_code == 503
    assert client.post("/api/v1/properties/p1/inquiries", json={"name": "Student", "phone": "9000000000"}).status_code == 503


def test_readiness_checks_storage_connectivity(client, monkeypatch):
    from unittest.mock import Mock
    from google.api_core.exceptions import ServiceUnavailable
    from app.api.v1.endpoints import health

    storage = Mock()
    monkeypatch.setattr(health, "get_firestore_client", lambda: storage)
    probe = storage.collection.return_value.document.return_value.get
    assert client.get("/api/v1/health/ready").json() == {"status": "ready", "storage": "firestore"}
    probe.assert_called_once_with(retry=None, timeout=3)
    probe.side_effect = ServiceUnavailable("offline")
    assert client.get("/api/v1/health/ready").status_code == 503
    assert client.get("/api/v1/health").status_code == 200


def test_inquiry_phone_separators_are_normalized(client):
    response = client.post(
        "/api/v1/properties/p1/inquiries", json={"name": " Student ", "phone": "+91 98765-43210"}
    )
    assert response.status_code == 200
    assert response.json()["phone"] == "+919876543210"
    assert response.json()["name"] == "Student"


def test_inquiry_notification_never_logs_contact_details(monkeypatch, caplog):
    import sys
    from app.services.notification_service import send_inquiry_notification

    args = ("+919111111111", "Green Nest PG", "Asha Student", "+919222222222", "private message")
    caplog.set_level("DEBUG")
    send_inquiry_notification(*args)
    for key in ("TWILIO_ACCOUNT_SID", "TWILIO_AUTH_TOKEN", "TWILIO_FROM_NUMBER"):
        monkeypatch.setenv(key, "x")
    monkeypatch.setitem(sys.modules, "twilio", None)  # force the delivery-failure path
    send_inquiry_notification(*args)
    assert len(caplog.records) == 2
    for secret in ("9111111111", "9222222222", "Asha", "private message"):
        assert secret not in caplog.text


def test_dev_tokens_are_rejected_in_production(client, monkeypatch):
    from firebase_admin import auth as firebase_auth

    def reject(token):
        raise ValueError("not a Firebase token")

    monkeypatch.setattr(firebase_auth, "verify_id_token", reject)
    headers = {"Authorization": f"Bearer {_dev_token('admin_demo', 'admin')}"}
    assert client.get("/api/v1/admin/listings/pending", headers=headers).status_code == 200
    monkeypatch.setattr(get_settings(), "app_env", "production")
    assert client.get("/api/v1/admin/listings/pending", headers=headers).status_code == 401


def test_admin_registration_only_trusts_verified_token_email(client, monkeypatch):
    from firebase_admin import auth as firebase_auth

    monkeypatch.setattr(firebase_auth, "set_custom_user_claims", lambda *args: None)
    allowed = "boss@example.com"
    monkeypatch.setattr(get_settings(), "admin_allowed_emails", allowed)

    def register(uid, claims, role="admin", **extra):
        token = jwt.encode(
            {"uid": uid, "role": "student", "exp": datetime.now(timezone.utc) + timedelta(hours=1), **claims},
            get_settings().dev_auth_secret,
            algorithm="HS256",
        )
        return client.post(
            "/api/v1/auth/register",
            json={"role": role, "name": "Someone", "email": allowed, **extra},
            headers={"Authorization": f"Bearer {token}"},
        ).status_code

    attacker = {"email": "attacker@example.com", "email_verified": True}
    # Claiming an allowlisted email in the request body must not grant admin
    assert register("atk1", attacker) == 403
    # ...nor storing it on a student profile first and upgrading afterwards
    assert register("atk2", attacker, role="student", college_id="sample-college-1") == 200
    assert register("atk2", attacker) == 403
    # ...nor signing up with that address without proving ownership of it
    assert register("atk3", {"email": allowed, "email_verified": False}) == 403
    assert register("boss", {"email": allowed, "email_verified": True}) == 200


def _auth(uid: str, role: str) -> dict:
    return {"Authorization": f"Bearer {_dev_token(uid, role)}"}


def _live_listing(client, **extra) -> str:
    created = client.post(
        "/api/v1/owner/properties",
        headers=_auth("owner_demo", "owner"),
        json={
            "title": "Reviewed PG",
            "property_type": "pg",
            "primary_college_id": "sample-college-1",
            "address_text": "1 Campus Lane",
            "latitude": 17.386,
            "longitude": 78.487,
            "rent_min": 6000,
            "rent_max": 8000,
            "security_deposit": 5000,
            **extra,
        },
    )
    assert created.status_code == 200
    property_id = created.json()["property_id"]
    approved = client.patch(f"/api/v1/admin/properties/{property_id}/approve", headers=_auth("admin_demo", "admin"))
    assert approved.status_code == 200
    return property_id


def test_editing_an_approved_listing(client):
    property_id = _live_listing(client, metadata={"gate_timing": "10 PM", "lift": False})
    url, owner = f"/api/v1/owner/properties/{property_id}", _auth("owner_demo", "owner")

    def edit(**patch):
        body = client.patch(url, headers=owner, json=patch).json()
        return body["approval_status"], body["visibility_status"]

    # Price, availability and re-saving unchanged details stay live
    assert edit(rent_min=6500, availability_status="occupied", amenities=["wifi"]) == ("approved", "live")
    assert edit(title="Reviewed PG", rules="", metadata={"gate_timing": "10 PM"}) == ("approved", "live")
    assert client.get(f"/api/v1/properties/{property_id}").status_code == 200
    # Anything students rely on is hidden until an admin approves it again
    assert edit(title="Something else entirely") == ("pending", "hidden")
    assert client.get(f"/api/v1/properties/{property_id}").status_code == 404
    listed = client.get("/api/v1/properties/search", params={"limit": 50}).json()["items"]
    assert property_id not in [p["property_id"] for p in listed]
    assert edit(rent_min=7000) == ("pending", "hidden")


def test_listing_video_link_must_be_a_web_url(client):
    property_id = _live_listing(client, video_tour_url="youtu.be/abc")
    url, owner = f"/api/v1/owner/properties/{property_id}", _auth("owner_demo", "owner")
    assert client.get(f"/api/v1/properties/{property_id}").json()["video_tour_url"] == "https://youtu.be/abc"
    for bad in ("javascript:alert(1)", " JavaScript:alert(1)", "data:text/html,x"):
        assert client.patch(url, headers=owner, json={"video_tour_url": bad}).status_code == 422


def test_reviews_count_once_per_person_and_never_from_the_owner(client):
    property_id = _live_listing(client)
    url = f"/api/v1/properties/{property_id}/reviews"
    assert client.post(url, headers=_auth("owner_demo", "owner"), json={"rating": 5}).status_code == 403
    for rating in (5, 5, 1):
        assert client.post(url, headers=_auth("rev1", "student"), json={"rating": rating}).status_code == 200
    assert client.post(url, headers=_auth("rev2", "student"), json={"rating": 4}).status_code == 200
    assert len(client.get(url).json()) == 2
    detail = client.get(f"/api/v1/properties/{property_id}").json()
    assert (detail["review_count"], detail["rating_avg"]) == (2, 2.5)


def test_inquiries_are_rate_limited_per_caller(client):
    url, body = "/api/v1/properties/p1/inquiries", {"name": "Student", "phone": "9000000000"}
    guest = {"cf-connecting-ip": "203.0.113.1"}
    assert [client.post(url, json=body, headers=guest).status_code for _ in range(10)] == [200] * 10
    # A forged x-forwarded-for does not get around the limit
    blocked = client.post(url, json=body, headers={**guest, "x-forwarded-for": "198.51.100.7"})
    assert blocked.status_code == 429
    assert int(blocked.headers["retry-after"]) > 0
    # Other visitors and signed-in students on the same network are unaffected
    assert client.post(url, json=body, headers={"cf-connecting-ip": "203.0.113.2"}).status_code == 200
    assert client.post(url, json=body, headers={**guest, **_auth("rate1", "student")}).status_code == 200


def test_hidden_listings_accept_no_inquiries_or_reviews(client):
    property_id = _live_listing(client)
    client.patch(f"/api/v1/admin/properties/{property_id}/hide", headers=_auth("admin_demo", "admin"))
    inquiry = client.post(f"/api/v1/properties/{property_id}/inquiries", json={"name": "S", "phone": "9000000000"})
    review = client.post(f"/api/v1/properties/{property_id}/reviews", headers=_auth("hid1", "student"), json={"rating": 1})
    assert (inquiry.status_code, review.status_code) == (404, 404)


def test_search_is_bounded_and_reads_the_database_once(client, monkeypatch):
    from app.repositories.property_repository import PropertyRepository

    url = "/api/v1/properties/search"
    for bad in ("limit=1000000", "limit=0", "page=0", "radius_km=-1", "budget_min=-5"):
        assert client.get(f"{url}?{bad}").status_code == 422
    reads = []
    original = PropertyRepository.search_all_live
    monkeypatch.setattr(PropertyRepository, "search_all_live", lambda self: reads.append(1) or original(self))
    for budget in range(30):
        assert client.get(url, params={"budget_min": budget}).status_code == 200
    assert len(reads) == 1


def test_city_search_tolerates_stray_spaces_in_saved_colleges(client, monkeypatch):
    from app.repositories.college_repository import _FALLBACK_COLLEGES

    college = _FALLBACK_COLLEGES["sample-college-1"]
    monkeypatch.setitem(college, "city", " Hyderabad ")
    monkeypatch.setitem(college, "name", "Sample Engineering College ")
    listed = {c["college_id"]: c for c in client.get("/api/v1/colleges").json()}["sample-college-1"]
    assert (listed["city"], listed["name"]) == ("Hyderabad", "Sample Engineering College")
    url = "/api/v1/properties/search"
    expected = client.get(url, params={"college_id": "sample-college-1"}).json()["total"]
    assert expected > 0
    for city in ("Hyderabad", " Hyderabad "):
        assert client.get(url, params={"city": city, "college_id": "sample-college-1"}).json()["total"] == expected
        assert client.get(url, params={"city": city}).json()["total"] >= expected


def test_removed_accounts_keep_no_role(client):
    # The token still says admin/owner, but there is no stored profile any more
    assert client.get("/api/v1/admin/properties", headers=_auth("ghost", "admin")).status_code == 403
    assert client.get("/api/v1/owner/properties", headers=_auth("ghost", "owner")).status_code == 403
    assert client.get("/api/v1/me", headers=_auth("ghost", "admin")).json()["role"] == "student"


def test_budget_search_only_counts_free_rooms(client):
    def room(price, status="available", count=1):
        return {"label": "Room", "price": price, "status": status, "available_count": count}

    rent = {"rent_min": 5000, "rent_max": 15000}
    partly = _live_listing(client, **rent, room_options=[room(5000, "occupied"), room(7000, count=0), room(15000)])
    full = _live_listing(client, **rent, room_options=[room(5000, "occupied"), room(15000, "reserved")])
    no_rooms = _live_listing(client, **rent)
    occupied = _live_listing(client, **rent)
    client.patch(
        f"/api/v1/owner/properties/{occupied}",
        headers=_auth("owner_demo", "owner"),
        json={"availability_status": "occupied"},
    )

    def found(**params):
        body = client.get("/api/v1/properties/search", params={"limit": 50, **params}).json()
        assert all("vacant_rents" not in item for item in body["items"])
        return {i["property_id"] for i in body["items"]} & {partly, full, no_rooms, occupied}

    assert found() == {partly, full, no_rooms, occupied}
    assert found(budget_max=6000) == {no_rooms, occupied}
    assert found(budget_min=8000, budget_max=10000) == {no_rooms, occupied}
    assert found(budget_min=14000) == {partly, no_rooms, occupied}
    assert found(availability_status="available") == {partly, no_rooms}
    for word in ("full", "occupied", "unavailable"):
        assert found(availability_status=word) == {full, occupied}
    assert found(availability_status="full", budget_max=6000) == {full, occupied}


def test_owner_rents_are_validated(client):
    property_id = _live_listing(client)
    url, owner = f"/api/v1/owner/properties/{property_id}", _auth("owner_demo", "owner")
    good_room = {"label": "Single", "price": 7000}
    for bad in (
        {"rent_min": -5, "rent_max": -10},
        {"rent_min": 0},
        {"rent_min": 9000},  # above the saved maximum of 8000
        {"security_deposit": -1},
        {"room_options": [{**good_room, "price": 0}]},
        {"room_options": [{**good_room, "available_count": -1}]},
        {"availability_status": "whatever"},
        # null would make the listing unreadable and break search for every visitor
        {"rent_min": None},
        {"amenities": None},
        {"room_options": None},
    ):
        assert client.patch(url, headers=owner, json=bad).status_code == 422, bad
    base = {"title": "T", "property_type": "pg", "primary_college_id": "sample-college-1", "address_text": "A"}
    base |= {"latitude": 17.386, "longitude": 78.487, "security_deposit": 0}
    created = client.post("/api/v1/owner/properties", headers=owner, json={**base, "rent_min": 9, "rent_max": 8})
    assert created.status_code == 422
    assert "Minimum rent" in created.json()["detail"]["message"]
    assert client.get("/api/v1/properties/search").status_code == 200
    # Every room option and optional charge can be removed again
    assert client.patch(url, headers=owner, json={"room_options": [good_room], "maintenance_charge": 5}).status_code == 200
    cleared = client.patch(url, headers=owner, json={"room_options": [], "maintenance_charge": None}).json()
    assert (cleared["room_options"], cleared["maintenance_charge"]) == ([], None)


def test_resending_an_inquiry_saves_and_notifies_once(client, monkeypatch):
    from app.api.v1.endpoints import engagement

    notified = []
    monkeypatch.setattr(engagement, "send_inquiry_notification", lambda **kwargs: notified.append(kwargs))
    property_id = _live_listing(client)
    url, body = f"/api/v1/properties/{property_id}/inquiries", {"name": "Asha", "phone": "9000000000", "message": "Hi"}

    def send(uid="dup1", **changes):
        response = client.post(url, headers=_auth(uid, "student"), json={**body, **changes})
        assert response.status_code == 200
        return response.json()["inquiry_id"]

    first = send()
    assert send() == first
    assert send(phone="90000 00000") == first
    assert len({first, send(message="Is it still free?"), send(uid="dup2")}) == 3
    saved = client.get(f"/api/v1/owner/properties/{property_id}/inquiries", headers=_auth("owner_demo", "owner")).json()
    assert (len(saved), len(notified)) == (3, 3)


def test_duplicate_inquiry_in_firestore_returns_the_saved_one(monkeypatch):
    from unittest.mock import Mock
    from google.api_core.exceptions import AlreadyExists
    from app.models.schemas.engagement import InquiryCreate
    from app.repositories import engagement_repository

    client = Mock()
    monkeypatch.setattr(engagement_repository, "get_firestore_client", lambda: client)
    ref = client.collection.return_value.document.return_value
    args = ("p1", "owner", "student", InquiryCreate(name="Asha", phone="9000000000"))
    repo = engagement_repository.EngagementRepository()
    saved, is_new = repo.create_inquiry(*args)
    assert is_new
    ref.create.side_effect = AlreadyExists("exists")
    ref.get.return_value.to_dict.return_value = saved.model_dump()
    assert repo.create_inquiry(*args) == (saved, False)


def test_upload_errors_reveal_nothing_internal(client, monkeypatch):
    from app.services import upload_service

    def upload():
        return client.post(
            "/api/v1/media/photo",
            headers=_auth("owner_demo", "owner"),
            files={"file": ("a.jpg", b"x", "image/jpeg")},
        )

    def fail(*args, **kwargs):
        raise RuntimeError("Unknown API key 12345")

    monkeypatch.setattr(upload_service, "_configure_cloudinary", lambda: True)
    monkeypatch.setattr(upload_service.cloudinary.uploader, "upload", fail)
    response = upload()
    assert response.status_code == 502
    assert "12345" not in response.text and "loudinary" not in response.text
    # Without storage, production says so instead of saving a placeholder picture
    monkeypatch.setattr(upload_service, "_configure_cloudinary", lambda: False)
    monkeypatch.setattr(get_settings(), "app_env", "production")
    from firebase_admin import auth as firebase_auth
    from app.repositories import user_repository

    monkeypatch.setattr(firebase_auth, "verify_id_token", lambda token: {"uid": "owner_demo"})
    monkeypatch.setattr(user_repository, "get_firestore_client", lambda: None)
    assert upload().status_code == 503

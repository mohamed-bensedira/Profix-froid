from datetime import datetime, timedelta, timezone

from tests.test_release_features import ORIGIN, create_admin, create_customer, create_equipment, login_admin

API = "/api/v1"


def setup_equipment(client, tmin="-22", tmax="-15"):
    create_admin(client)
    login_admin(client)
    customer = create_customer(client)
    equipment = create_equipment(client, customer["id"])
    r = client.patch(f"{API}/equipment/{equipment['id']}", headers=ORIGIN, json={"temp_min_c": tmin, "temp_max_c": tmax})
    assert r.status_code == 200, r.text
    return customer, equipment


def test_thresholds_validated(client):
    _, eq = setup_equipment(client)
    bad = client.patch(f"{API}/equipment/{eq['id']}", headers=ORIGIN, json={"temp_min_c": "5", "temp_max_c": "2"})
    assert bad.status_code == 422
    assert client.get(f"{API}/equipment/{eq['id']}").json()["temp_min_c"] == "-22.0"


def test_in_range_reading_creates_no_alert(client):
    _, eq = setup_equipment(client)
    r = client.post(f"{API}/equipment/{eq['id']}/readings", headers=ORIGIN, json={"value_c": "-18.5"})
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["out_of_range"] is False and body["alert_created"] is False
    summary = client.get(f"{API}/monitoring/summary").json()
    assert summary[0]["state"] == "ok"


def test_breach_creates_one_urgent_intervention_without_duplicates(client):
    _, eq = setup_equipment(client)
    first = client.post(f"{API}/equipment/{eq['id']}/readings", headers=ORIGIN, json={"value_c": "-5.0"}).json()
    assert first["out_of_range"] and first["alert_created"] and first["alert_intervention_id"]
    second = client.post(f"{API}/equipment/{eq['id']}/readings", headers=ORIGIN, json={"value_c": "-3.0"}).json()
    assert second["alert_created"] is False and second["alert_intervention_id"] == first["alert_intervention_id"]
    item = client.get(f"{API}/interventions/{first['alert_intervention_id']}").json()
    assert item["priority"] == "urgent" and item["auto_source"] == "temperature_alert" and item["equipment_id"] == eq["id"]
    assert client.get(f"{API}/monitoring/summary").json()[0]["state"] == "alert"


def test_old_backfill_reading_does_not_alert(client):
    _, eq = setup_equipment(client)
    old = (datetime.now(timezone.utc) - timedelta(hours=5)).isoformat()
    r = client.post(f"{API}/equipment/{eq['id']}/readings", headers=ORIGIN, json={"value_c": "-2", "recorded_at": old}).json()
    assert r["out_of_range"] is True and r["alert_created"] is False


def test_future_and_too_old_dates_rejected(client):
    _, eq = setup_equipment(client)
    future = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
    ancient = (datetime.now(timezone.utc) - timedelta(days=30)).isoformat()
    assert client.post(f"{API}/equipment/{eq['id']}/readings", headers=ORIGIN, json={"value_c": "-18", "recorded_at": future}).status_code == 422
    assert client.post(f"{API}/equipment/{eq['id']}/readings", headers=ORIGIN, json={"value_c": "-18", "recorded_at": ancient}).status_code == 422
    assert client.post(f"{API}/equipment/{eq['id']}/readings", headers=ORIGIN, json={"value_c": "999"}).status_code == 422


def test_device_key_flow(client):
    _, eq = setup_equipment(client)
    key = client.post(f"{API}/equipment/{eq['id']}/ingest-key", headers=ORIGIN).json()["key"]
    assert len(key) >= 32
    assert client.get(f"{API}/equipment/{eq['id']}").json()["has_ingest_key"] is True
    client.cookies.clear()  # un capteur n'a pas de session
    assert client.post(f"{API}/ingest/readings", json={"value_c": "-18"}).status_code == 401
    assert client.post(f"{API}/ingest/readings", headers={"X-Device-Key": "x" * 40}, json={"value_c": "-18"}).status_code == 401
    ok = client.post(f"{API}/ingest/readings", headers={"X-Device-Key": key}, json={"value_c": "-8.0"})
    assert ok.status_code == 201, ok.text
    assert ok.json()["alert_created"] is True
    login_admin(client)
    assert client.delete(f"{API}/equipment/{eq['id']}/ingest-key", headers=ORIGIN).status_code == 204
    client.cookies.clear()
    assert client.post(f"{API}/ingest/readings", headers={"X-Device-Key": key}, json={"value_c": "-18"}).status_code == 401


def test_readings_list_and_scope(client):
    _, eq = setup_equipment(client)
    client.post(f"{API}/equipment/{eq['id']}/readings", headers=ORIGIN, json={"value_c": "-19"})
    rows = client.get(f"{API}/equipment/{eq['id']}/readings?hours=24").json()
    assert len(rows) == 1 and rows[0]["source"] == "manual"
    assert client.get(f"{API}/equipment/99999/readings").status_code == 404


def test_other_branch_manager_cannot_see_or_write(client):
    from app.core.security import hash_password
    from app.models import Branch, User, UserRole
    from tests.test_release_features import db_for

    _, eq = setup_equipment(client)
    db, gen = db_for(client)
    other = Branch(name="Autre", code="B2", city="Oran")
    db.add(other)
    db.flush()
    db.add(User(email="mgr2@profix.dz", full_name="Mgr 2", password_hash=hash_password("ManagerStrong!123"), role=UserRole.MANAGER, branch_id=other.id))
    db.commit()
    gen.close()
    client.cookies.clear()
    assert client.post(f"{API}/auth/login", headers=ORIGIN, json={"email": "mgr2@profix.dz", "password": "ManagerStrong!123"}).status_code == 200
    assert client.get(f"{API}/equipment/{eq['id']}/readings").status_code == 404
    assert client.post(f"{API}/equipment/{eq['id']}/readings", headers=ORIGIN, json={"value_c": "-18"}).status_code == 404
    assert client.post(f"{API}/equipment/{eq['id']}/ingest-key", headers=ORIGIN).status_code == 404
    assert client.get(f"{API}/monitoring/summary").json() == []

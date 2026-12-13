from datetime import date, timedelta

from app.core.security import hash_password
from app.models import User, UserRole
from app.core.config import settings

ORIGIN = {"Origin": "http://localhost:5173"}


def db_for(client):
    override = client.app.dependency_overrides
    dep = next(item for item in override if item.__name__ == "get_db")
    generator = override[dep]()
    return next(generator), generator


def create_admin(client):
    db, generator = db_for(client)
    user = User(
        email="admin-release@profix.dz", full_name="Administrateur Release",
        password_hash=hash_password("ReleaseStrong!123"), role=UserRole.ADMIN,
    )
    db.add(user)
    db.commit()
    generator.close()


def login_admin(client):
    response = client.post("/api/v1/auth/login", headers=ORIGIN, json={"email": "admin-release@profix.dz", "password": "ReleaseStrong!123"})
    assert response.status_code == 200, response.text


def create_customer(client, **extra):
    payload = {
        "company_name": "Boucherie Release", "contact_name": "Contact Release",
        "phone": "0550123456", "address": "Rue de Test", "city": "Alger",
        **extra,
    }
    response = client.post("/api/v1/customers", headers=ORIGIN, json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def create_equipment(client, customer_id):
    response = client.post("/api/v1/equipment", headers=ORIGIN, json={
        "customer_id": customer_id, "label": "Chambre froide positive",
        "category": "Chambre froide", "brand": "TestBrand", "status": "active",
    })
    assert response.status_code == 201, response.text
    return response.json()


def create_intervention(client, customer_id, equipment_id=None, technician_id=None):
    response = client.post("/api/v1/interventions", headers=ORIGIN, json={
        "customer_id": customer_id, "equipment_id": equipment_id,
        "assigned_to_user_id": technician_id, "scheduled_at": "2026-12-10T09:00:00+01:00",
        "title": "Maintenance chambre froide", "priority": "normal",
    })
    assert response.status_code == 201, response.text
    return response.json()


def test_session_is_revoked_after_logout(client):
    create_admin(client)
    login_admin(client)
    assert client.get("/api/v1/auth/me").status_code == 200
    logout = client.post("/api/v1/auth/logout", headers=ORIGIN)
    assert logout.status_code == 204
    assert client.get("/api/v1/auth/me").status_code == 401


def test_cookie_write_requires_allowed_origin_including_missing_origin(client):
    create_admin(client)
    login_admin(client)
    response = client.post("/api/v1/customers", json={
        "company_name": "No Origin", "contact_name": "Test", "phone": "0550000000",
        "address": "Alger", "city": "Alger",
    })
    assert response.status_code == 403


def test_branch_scope_is_enforced_on_customer_data(client):
    create_admin(client)
    login_admin(client)
    branch_a = client.post("/api/v1/branches", headers=ORIGIN, json={"name": "Agence Alger", "code": "ALG", "city": "Alger"})
    branch_b = client.post("/api/v1/branches", headers=ORIGIN, json={"name": "Agence Oran", "code": "ORN", "city": "Oran"})
    assert branch_a.status_code == 201 and branch_b.status_code == 201
    b1, b2 = branch_a.json()["id"], branch_b.json()["id"]
    customer = create_customer(client, branch_id=b1)
    manager = client.post("/api/v1/users", headers=ORIGIN, json={
        "email": "manager-oran@profix.dz", "full_name": "Manager Oran",
        "password": "ManagerStrong!123", "role": "manager", "branch_id": b2,
    })
    assert manager.status_code == 201, manager.text
    client.post("/api/v1/auth/logout", headers=ORIGIN)
    login = client.post("/api/v1/auth/login", headers=ORIGIN, json={"email": "manager-oran@profix.dz", "password": "ManagerStrong!123"})
    assert login.status_code == 200
    page = client.get("/api/v1/customers")
    assert page.status_code == 200 and page.json()["total"] == 0
    hidden = client.get(f"/api/v1/customers/{customer['id']}")
    assert hidden.status_code == 404
    # A manager cannot force a new record into another branch.
    created = create_customer(client, branch_id=b1)
    assert created["branch_id"] == b2


def test_contract_preventive_visits_are_assigned_and_idempotent(client):
    create_admin(client)
    login_admin(client)
    customer = create_customer(client)
    equipment = create_equipment(client, customer["id"])
    start = date.today() - timedelta(days=15)
    end = date.today() + timedelta(days=180)
    contract = client.post("/api/v1/contracts", headers=ORIGIN, json={
        "customer_id": customer["id"], "reference": "PF-CTR-TEST-01", "plan_name": "Business",
        "start_date": start.isoformat(), "end_date": end.isoformat(), "monthly_fee": "15000.00",
        "visit_frequency_months": 1, "status": "active",
    })
    assert contract.status_code == 201, contract.text
    link = client.put(f"/api/v1/contracts/{contract.json()['id']}/equipment", headers=ORIGIN, json={"equipment_ids": [equipment["id"]]})
    assert link.status_code == 200, link.text
    generated = client.post(f"/api/v1/contracts/{contract.json()['id']}/generate-maintenance?months_ahead=2", headers=ORIGIN)
    assert generated.status_code == 200, generated.text
    assert len(generated.json()) >= 1
    again = client.post(f"/api/v1/contracts/{contract.json()['id']}/generate-maintenance?months_ahead=2", headers=ORIGIN)
    assert again.status_code == 200 and again.json() == []


def test_parts_inventory_is_decremented_atomically(client):
    create_admin(client)
    login_admin(client)
    customer = create_customer(client)
    intervention = create_intervention(client, customer["id"])
    part = client.post("/api/v1/parts", headers=ORIGIN, json={
        "sku": "THERMO-001", "name": "Thermostat", "category": "Régulation",
        "unit": "unité", "unit_price": "3500.00", "stock_quantity": "2", "reorder_level": "1",
    })
    assert part.status_code == 201, part.text
    usage = client.post(f"/api/v1/interventions/{intervention['id']}/parts", headers=ORIGIN, json={"part_id": part.json()["id"], "quantity": "1.5"})
    assert usage.status_code == 201, usage.text
    inventory = client.get("/api/v1/parts?low_stock=true")
    assert inventory.status_code == 200 and inventory.json()["items"][0]["stock_quantity"] == "0.500"
    overdraw = client.post(f"/api/v1/interventions/{intervention['id']}/parts", headers=ORIGIN, json={"part_id": part.json()["id"], "quantity": "1"})
    assert overdraw.status_code == 422


def test_complete_endpoint_is_atomic_and_pdf_is_generated(client):
    create_admin(client)
    login_admin(client)
    customer = create_customer(client)
    db, generator = db_for(client)
    technician = User(email="pdf-tech@profix.dz", full_name="Technicien PDF", password_hash=hash_password("TechnicianStrong!123"), role=UserRole.TECHNICIAN)
    db.add(technician)
    db.commit()
    db.refresh(technician)
    technician_id = technician.id
    generator.close()
    intervention = create_intervention(client, customer["id"], technician_id=technician_id)
    for state in ("scheduled", "in_progress"):
        response = client.patch(f"/api/v1/interventions/{intervention['id']}/status", headers=ORIGIN, json={"status": state})
        assert response.status_code == 200, response.text
    bypass = client.patch(f"/api/v1/interventions/{intervention['id']}/status", headers=ORIGIN, json={"status": "completed"})
    assert bypass.status_code == 422
    completed = client.post(f"/api/v1/interventions/{intervention['id']}/complete", headers=ORIGIN, json={
        "diagnosis": "Thermostat défectueux", "work_performed": "Remplacement et essai de fonctionnement", "amount": "7500.00",
    })
    assert completed.status_code == 200, completed.text
    assert completed.json()["status"] == "completed"
    report = client.get(f"/api/v1/interventions/{intervention['id']}/report.pdf")
    assert report.status_code == 200
    assert report.headers["content-type"].startswith("application/pdf")
    assert report.content.startswith(b"%PDF-")


def test_attachment_upload_and_authorized_download(client, tmp_path, monkeypatch):
    create_admin(client)
    login_admin(client)
    customer = create_customer(client)
    intervention = create_intervention(client, customer["id"])
    monkeypatch.setattr(settings, "upload_dir", str(tmp_path))
    tiny_png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16
    uploaded = client.post(
        f"/api/v1/interventions/{intervention['id']}/attachments", headers=ORIGIN,
        files={"file": ("preuve.png", tiny_png, "image/png")},
    )
    assert uploaded.status_code == 201, uploaded.text
    attachment_id = uploaded.json()["id"]
    listing = client.get(f"/api/v1/interventions/{intervention['id']}/attachments")
    assert listing.status_code == 200 and len(listing.json()) == 1
    downloaded = client.get(f"/api/v1/attachments/{attachment_id}/download")
    assert downloaded.status_code == 200 and downloaded.content == tiny_png
    invalid = client.post(
        f"/api/v1/interventions/{intervention['id']}/attachments", headers=ORIGIN,
        files={"file": ("fake.png", b"not a png", "image/png")},
    )
    assert invalid.status_code == 415


def test_parts_stock_is_branch_scoped_and_movements_are_audited(client):
    create_admin(client)
    login_admin(client)
    branch_a = client.post("/api/v1/branches", headers=ORIGIN, json={"name": "Stock Alger", "code": "STK-ALG", "city": "Alger"}).json()
    branch_b = client.post("/api/v1/branches", headers=ORIGIN, json={"name": "Stock Oran", "code": "STK-ORN", "city": "Oran"}).json()
    part_a = client.post("/api/v1/parts", headers=ORIGIN, json={
        "branch_id": branch_a["id"], "sku": "STK-ALG-001", "name": "Filtre A", "category": "Filtration",
        "unit_price": "1200", "stock_quantity": "5", "reorder_level": "2",
    })
    part_b = client.post("/api/v1/parts", headers=ORIGIN, json={
        "branch_id": branch_b["id"], "sku": "STK-ORN-001", "name": "Filtre B", "category": "Filtration",
        "unit_price": "1400", "stock_quantity": "7", "reorder_level": "2",
    })
    assert part_a.status_code == 201 and part_b.status_code == 201
    manager = client.post("/api/v1/users", headers=ORIGIN, json={
        "email": "stock-manager@profix.dz", "full_name": "Gestionnaire Stock",
        "password": "ManagerStock!123", "role": "manager", "branch_id": branch_b["id"],
    })
    assert manager.status_code == 201
    client.post("/api/v1/auth/logout", headers=ORIGIN)
    assert client.post("/api/v1/auth/login", headers=ORIGIN, json={"email": "stock-manager@profix.dz", "password": "ManagerStock!123"}).status_code == 200
    inventory = client.get("/api/v1/parts")
    assert inventory.status_code == 200
    assert [item["sku"] for item in inventory.json()["items"]] == ["STK-ORN-001"]
    forbidden = client.post(f"/api/v1/parts/{part_a.json()['id']}/adjust-stock", headers=ORIGIN, json={"delta": "1", "note": "Réception marchandise"})
    assert forbidden.status_code == 404
    movement = client.post(f"/api/v1/parts/{part_b.json()['id']}/adjust-stock", headers=ORIGIN, json={"delta": "3", "note": "Réception fournisseur"})
    assert movement.status_code == 201, movement.text
    history = client.get(f"/api/v1/parts/{part_b.json()['id']}/movements")
    assert history.status_code == 200 and history.json()[0]["movement_type"] == "IN"
    stock = client.get("/api/v1/parts")
    assert stock.json()["items"][0]["stock_quantity"] == "10.000"


def test_password_change_revokes_existing_session_and_accepts_new_password(client):
    create_admin(client)
    login_admin(client)
    changed = client.post("/api/v1/auth/change-password", headers=ORIGIN, json={
        "current_password": "ReleaseStrong!123",
        "new_password": "ReplacementStrong!456",
    })
    assert changed.status_code == 204
    # The cookie was cleared and the server-side session was revoked.
    assert client.get("/api/v1/auth/me").status_code == 401
    old_login = client.post("/api/v1/auth/login", headers=ORIGIN, json={
        "email": "admin-release@profix.dz", "password": "ReleaseStrong!123",
    })
    assert old_login.status_code == 401
    new_login = client.post("/api/v1/auth/login", headers=ORIGIN, json={
        "email": "admin-release@profix.dz", "password": "ReplacementStrong!456",
    })
    assert new_login.status_code == 200


def test_production_settings_reject_insecure_cookie_and_http_origin():
    from pydantic import ValidationError
    from app.core.config import Settings

    common = {
        "app_env": "production",
        "secret_key": "a" * 64,
        "allowed_origins": "https://profix.example.dz",
        "public_base_url": "https://profix.example.dz",
    }
    secure = Settings(**common, cookie_secure=True)
    assert secure.cookie_secure is True
    for invalid in (
        {**common, "cookie_secure": False},
        {**common, "cookie_secure": True, "allowed_origins": "http://profix.example.dz"},
        {**common, "cookie_secure": True, "public_base_url": "http://profix.example.dz"},
    ):
        try:
            Settings(**invalid)
        except ValidationError:
            pass
        else:
            raise AssertionError("Production settings must reject insecure cookie or HTTP origin")


def test_same_sku_can_exist_in_different_branches_but_not_twice_in_one_branch(client):
    create_admin(client)
    login_admin(client)
    branch_a = client.post("/api/v1/branches", headers=ORIGIN, json={"name": "Agence SKU A", "code": "SKU-A", "city": "Alger"}).json()
    branch_b = client.post("/api/v1/branches", headers=ORIGIN, json={"name": "Agence SKU B", "code": "SKU-B", "city": "Oran"}).json()
    payload = {
        "sku": "R134A-FILTER", "name": "Filtre déshydrateur", "category": "Froid",
        "unit_price": "2500", "stock_quantity": "4", "reorder_level": "1",
    }
    first = client.post("/api/v1/parts", headers=ORIGIN, json={**payload, "branch_id": branch_a["id"]})
    second = client.post("/api/v1/parts", headers=ORIGIN, json={**payload, "branch_id": branch_b["id"]})
    duplicate = client.post("/api/v1/parts", headers=ORIGIN, json={**payload, "branch_id": branch_a["id"]})
    assert first.status_code == 201 and second.status_code == 201
    assert duplicate.status_code == 409
    central = client.post("/api/v1/parts", headers=ORIGIN, json={**payload, "sku": "CENTRAL-01"})
    central_duplicate = client.post("/api/v1/parts", headers=ORIGIN, json={**payload, "sku": "CENTRAL-01"})
    assert central.status_code == 201 and central_duplicate.status_code == 409
    disabled = client.patch(f"/api/v1/parts/{first.json()['id']}", headers=ORIGIN, json={"is_active": False})
    assert disabled.status_code == 200 and disabled.json()["is_active"] is False
    active_list = client.get("/api/v1/parts?active=true")
    inactive_list = client.get("/api/v1/parts?active=false")
    assert all(item["id"] != first.json()["id"] for item in active_list.json()["items"])
    assert any(item["id"] == first.json()["id"] for item in inactive_list.json()["items"])


def test_negative_stock_adjustment_is_recorded_as_outgoing_movement(client):
    create_admin(client)
    login_admin(client)
    part = client.post("/api/v1/parts", headers=ORIGIN, json={
        "sku": "STOCK-OUT-01", "name": "Filtre de test", "category": "Froid",
        "unit_price": "1000", "stock_quantity": "5", "reorder_level": "1",
    })
    assert part.status_code == 201, part.text
    adjustment = client.post(
        f"/api/v1/parts/{part.json()['id']}/adjust-stock", headers=ORIGIN,
        json={"delta": "-2", "note": "Correction inventaire"},
    )
    assert adjustment.status_code == 201, adjustment.text
    assert adjustment.json()["movement_type"] == "OUT"
    assert adjustment.json()["quantity"] == "2.000"
    current = client.get("/api/v1/parts")
    assert current.status_code == 200
    assert current.json()["items"][0]["stock_quantity"] == "3.000"


def test_login_requires_an_allowed_origin(client):
    create_admin(client)
    payload = {"email": "admin-release@profix.dz", "password": "ReleaseStrong!123"}
    missing = client.post("/api/v1/auth/login", json=payload)
    assert missing.status_code == 403
    foreign = client.post("/api/v1/auth/login", headers={"Origin": "https://evil.example"}, json=payload)
    assert foreign.status_code == 403
    valid = client.post("/api/v1/auth/login", headers=ORIGIN, json=payload)
    assert valid.status_code == 200


def test_patch_rejects_null_for_required_business_fields(client):
    create_admin(client)
    login_admin(client)
    customer = create_customer(client)
    equipment = create_equipment(client, customer["id"])
    null_customer_name = client.patch(
        f"/api/v1/customers/{customer['id']}", headers=ORIGIN,
        json={"company_name": None},
    )
    null_equipment_status = client.patch(
        f"/api/v1/equipment/{equipment['id']}", headers=ORIGIN,
        json={"status": None},
    )
    assert null_customer_name.status_code == 422
    assert null_equipment_status.status_code == 422
    unchanged = client.get(f"/api/v1/customers/{customer['id']}")
    assert unchanged.status_code == 200
    assert unchanged.json()["company_name"] == "Boucherie Release"

from app.core.security import hash_password
from app.models import User, UserRole


def create_test_admin(client):
    # Use the test application's database override through the same dependency session factory.
    override = client.app.dependency_overrides
    get_db = next(dep for dep in override if dep.__name__ == "get_db")
    db_generator = override[get_db]()
    db = next(db_generator)
    user = User(email="admin@profix.dz", full_name="Admin Test", password_hash=hash_password("StrongPassword!123"), role=UserRole.ADMIN)
    db.add(user)
    db.commit()
    db.refresh(user)
    db_generator.close()
    return user


def test_login_and_customer_creation(client):
    create_test_admin(client)
    response = client.post("/api/v1/auth/login", headers={"Origin": "http://localhost:5173"}, json={"email": "admin@profix.dz", "password": "StrongPassword!123"})
    assert response.status_code == 200
    assert response.json()["role"] == "admin"
    assert "profix_session" in client.cookies

    created = client.post(
        "/api/v1/customers",
        headers={"Origin": "http://localhost:5173"},
        json={
            "company_name": "Boucherie El Baraka",
            "contact_name": "Karim B.",
            "phone": "0550000000",
            "email": None,
            "address": "Rue des Frères",
            "city": "Alger",
            "notes": None,
            "is_active": True,
        },
    )
    assert created.status_code == 201, created.text
    assert created.json()["company_name"] == "Boucherie El Baraka"


def test_intervention_status_transitions_are_enforced(client):
    create_test_admin(client)
    override = client.app.dependency_overrides
    get_db = next(dep for dep in override if dep.__name__ == "get_db")
    generator = override[get_db]()
    db = next(generator)
    technician = User(email="workflow-tech@profix.dz", full_name="Technicien Workflow", password_hash=hash_password("TechnicianPass!123"), role=UserRole.TECHNICIAN)
    db.add(technician)
    db.commit()
    db.refresh(technician)
    technician_id = technician.id
    generator.close()
    client.post("/api/v1/auth/login", headers={"Origin": "http://localhost:5173"}, json={"email": "admin@profix.dz", "password": "StrongPassword!123"})
    origin = {"Origin": "http://localhost:5173"}
    customer = client.post(
        "/api/v1/customers", headers=origin,
        json={"company_name": "Restaurant Test", "contact_name": "Test Contact", "phone": "0550112233", "address": "Alger", "city": "Alger", "is_active": True},
    )
    assert customer.status_code == 201, customer.text
    customer_id = customer.json()["id"]
    intervention = client.post(
        "/api/v1/interventions", headers=origin,
        json={"customer_id": customer_id, "assigned_to_user_id": technician_id, "scheduled_at": "2026-11-25T09:00:00+01:00", "title": "Chambre froide en panne", "description": "Température instable", "priority": "urgent"},
    )
    assert intervention.status_code == 201, intervention.text
    intervention_id = intervention.json()["id"]

    unassigned = client.post(
        "/api/v1/interventions", headers=origin,
        json={"customer_id": customer_id, "title": "Demande sans technicien"},
    )
    assert unassigned.status_code == 201, unassigned.text
    blocked_schedule = client.patch(
        f"/api/v1/interventions/{unassigned.json()['id']}/status", headers=origin,
        json={"status": "scheduled"},
    )
    assert blocked_schedule.status_code == 422

    invalid = client.patch(
        f"/api/v1/interventions/{intervention_id}/status", headers=origin,
        json={"status": "completed", "note": "Tentative de clôture directe"},
    )
    assert invalid.status_code == 422

    for state in ["scheduled", "in_progress"]:
        result = client.patch(
            f"/api/v1/interventions/{intervention_id}/status", headers=origin,
            json={"status": state, "note": f"Transition vers {state}"},
        )
        assert result.status_code == 200, result.text

    missing_report = client.patch(
        f"/api/v1/interventions/{intervention_id}/status", headers=origin,
        json={"status": "completed", "note": "Clôture sans rapport"},
    )
    assert missing_report.status_code == 422

    report = client.patch(
        f"/api/v1/interventions/{intervention_id}", headers=origin,
        json={"diagnosis": "Défaut du thermostat", "work_performed": "Contrôle et remplacement du thermostat"},
    )
    assert report.status_code == 200, report.text
    bypass_after_report = client.patch(
        f"/api/v1/interventions/{intervention_id}/status", headers=origin,
        json={"status": "completed", "note": "Compte rendu validé"},
    )
    assert bypass_after_report.status_code == 422, bypass_after_report.text
    result = client.post(
        f"/api/v1/interventions/{intervention_id}/complete", headers=origin,
        json={"diagnosis": "Défaut du thermostat", "work_performed": "Contrôle et remplacement du thermostat", "amount": "7000.00"},
    )
    assert result.status_code == 200, result.text
    assert len(result.json()["logs"]) == 4


def test_technician_scope_and_report_permissions(client):
    create_test_admin(client)
    override = client.app.dependency_overrides
    get_db = next(dep for dep in override if dep.__name__ == "get_db")
    generator = override[get_db]()
    db = next(generator)
    technician = User(email="tech@profix.dz", full_name="Technicien Test", password_hash=hash_password("TechnicianPass!123"), role=UserRole.TECHNICIAN)
    db.add(technician)
    db.commit()
    db.refresh(technician)
    technician_id = technician.id
    generator.close()

    client.post("/api/v1/auth/login", headers={"Origin": "http://localhost:5173"}, json={"email": "admin@profix.dz", "password": "StrongPassword!123"})
    origin = {"Origin": "http://localhost:5173"}
    customer = client.post(
        "/api/v1/customers", headers=origin,
        json={"company_name": "Boulangerie Test", "contact_name": "Test", "phone": "0550223344", "address": "Alger", "city": "Alger", "is_active": True},
    )
    assert customer.status_code == 201
    assigned = client.post(
        "/api/v1/interventions", headers=origin,
        json={"customer_id": customer.json()["id"], "assigned_to_user_id": technician_id, "scheduled_at": "2026-12-10T09:00:00+01:00", "title": "Contrôle vitrine réfrigérée"},
    )
    assert assigned.status_code == 201, assigned.text

    client.post("/api/v1/auth/logout", headers=origin)
    client.post("/api/v1/auth/login", headers={"Origin": "http://localhost:5173"}, json={"email": "tech@profix.dz", "password": "TechnicianPass!123"})
    customers_response = client.get("/api/v1/customers")
    assert customers_response.status_code == 403
    # The technician may edit the report only after the intervention has started.
    scheduled = client.patch(
        f"/api/v1/interventions/{assigned.json()['id']}/status", headers=origin,
        json={"status": "scheduled"},
    )
    assert scheduled.status_code == 200, scheduled.text
    started = client.patch(
        f"/api/v1/interventions/{assigned.json()['id']}/status", headers=origin,
        json={"status": "in_progress"},
    )
    assert started.status_code == 200, started.text

    update = client.patch(
        f"/api/v1/interventions/{assigned.json()['id']}", headers=origin,
        json={"diagnosis": "Thermostat à contrôler"},
    )
    assert update.status_code == 200, update.text
    forbidden = client.patch(
        f"/api/v1/interventions/{assigned.json()['id']}", headers=origin,
        json={"priority": "low"},
    )
    assert forbidden.status_code == 403


def test_csrf_origin_is_checked_for_cookie_authenticated_writes(client):
    create_test_admin(client)
    client.post("/api/v1/auth/login", headers={"Origin": "http://localhost:5173"}, json={"email": "admin@profix.dz", "password": "StrongPassword!123"})
    response = client.post(
        "/api/v1/customers",
        headers={"Origin": "https://attacker.invalid"},
        json={"company_name": "Test", "contact_name": "Contact", "phone": "0550000000", "address": "Alger", "city": "Alger"},
    )
    assert response.status_code == 403

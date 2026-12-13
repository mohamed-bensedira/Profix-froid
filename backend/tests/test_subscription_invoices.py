import calendar
from datetime import date, timedelta

from app.core.security import hash_password
from app.models import ContractStatus, Invoice, ServiceContract, User, UserRole
from app.services.subscriptions import run_scheduled_subscriptions

ORIGIN = {"Origin": "http://localhost:5173"}


def create_admin(client):
    db = client.session_factory()
    db.add(User(
        email="admin-subs@profix.dz", full_name="Administrateur Abonnements",
        password_hash=hash_password("SubsStrong!123"), role=UserRole.ADMIN,
    ))
    db.commit()
    db.close()


def login_admin(client):
    response = client.post("/api/v1/auth/login", headers=ORIGIN, json={"email": "admin-subs@profix.dz", "password": "SubsStrong!123"})
    assert response.status_code == 200, response.text


def create_customer(client, name="Boucherie Abonnement"):
    response = client.post("/api/v1/customers", headers=ORIGIN, json={
        "company_name": name, "contact_name": "Contact Abonnement", "phone": "0550112233",
        "address": "Rue de Test", "city": "Alger",
    })
    assert response.status_code == 201, response.text
    return response.json()


def create_contract(client, customer_id, reference, monthly_fee="15000.00", contract_status="active", start=None, end=None):
    today = date.today()
    response = client.post("/api/v1/contracts", headers=ORIGIN, json={
        "customer_id": customer_id, "reference": reference, "plan_name": "Business",
        "start_date": (start or today - timedelta(days=15)).isoformat(),
        "end_date": (end or today + timedelta(days=180)).isoformat(),
        "monthly_fee": monthly_fee, "visit_frequency_months": 1, "status": contract_status,
    })
    assert response.status_code == 201, response.text
    return response.json()


def current_period():
    first = date.today().replace(day=1)
    return first, f"{first.year:04d}-{first.month:02d}"


def test_generate_monthly_invoices_once_per_contract_and_month(client):
    create_admin(client)
    login_admin(client)
    customer = create_customer(client)
    contract = create_contract(client, customer["id"], "PF-SUB-01", monthly_fee="15000.00")
    paused = create_contract(client, customer["id"], "PF-SUB-02", monthly_fee="9000.00", contract_status="paused")
    first, period = current_period()

    preview = client.get(f"/api/v1/subscriptions/preview?period={period}")
    assert preview.status_code == 200, preview.text
    assert [item["contract_id"] for item in preview.json()["items"]] == [contract["id"]]
    assert preview.json()["items"][0]["already_invoiced"] is False
    assert preview.json()["total_ht"] == "15000.00"

    generated = client.post("/api/v1/subscriptions/generate", headers=ORIGIN, json={"period": period})
    assert generated.status_code == 201, generated.text
    body = generated.json()
    assert len(body["created"]) == 1 and body["skipped"] == 0
    assert body["created"][0]["status"] == "draft"
    assert body["created"][0]["contract_id"] == contract["id"]
    assert body["created"][0]["period_start"] == first.isoformat()
    assert body["created"][0]["total_ttc"] == "17850.00"  # 15 000 HT + 19 %

    # Deuxième passage : aucun doublon.
    again = client.post("/api/v1/subscriptions/generate", headers=ORIGIN, json={"period": period})
    assert again.status_code == 201, again.text
    assert again.json()["created"] == [] and again.json()["skipped"] == 1
    assert again.json()["total_ttc"] == "0.00"

    db = client.session_factory()
    invoices = db.query(Invoice).filter(Invoice.contract_id == contract["id"]).all()
    assert len(invoices) == 1
    assert db.query(Invoice).filter(Invoice.contract_id == paused["id"]).count() == 0
    invoice = invoices[0]
    assert invoice.status.value == "draft"
    assert invoice.period_start == first
    assert invoice.period_end == first.replace(day=calendar.monthrange(first.year, first.month)[1])
    assert invoice.lines[0].unit_price == 15000
    db.close()


def test_deleted_draft_can_be_generated_again(client):
    create_admin(client)
    login_admin(client)
    customer = create_customer(client)
    contract = create_contract(client, customer["id"], "PF-SUB-03")
    _, period = current_period()
    created = client.post("/api/v1/subscriptions/generate", headers=ORIGIN, json={"period": period})
    invoice_id = created.json()["created"][0]["id"]
    assert client.delete(f"/api/v1/invoices/{invoice_id}", headers=ORIGIN).status_code == 204
    regenerated = client.post("/api/v1/subscriptions/generate", headers=ORIGIN, json={"period": period})
    assert regenerated.status_code == 201
    assert len(regenerated.json()["created"]) == 1
    assert regenerated.json()["created"][0]["contract_id"] == contract["id"]


def test_contract_outside_period_or_inactive_is_not_billed(client):
    create_admin(client)
    login_admin(client)
    customer = create_customer(client)
    future = date.today() + timedelta(days=90)
    create_contract(client, customer["id"], "PF-SUB-04", contract_status="active", start=future, end=future + timedelta(days=90))
    create_contract(client, customer["id"], "PF-SUB-05", contract_status="draft")
    _, period = current_period()
    generated = client.post("/api/v1/subscriptions/generate", headers=ORIGIN, json={"period": period})
    assert generated.status_code == 201
    assert generated.json()["created"] == [] and generated.json()["skipped"] == 0


def test_scheduler_creates_subscription_drafts_without_duplicates(client):
    create_admin(client)
    login_admin(client)
    customer = create_customer(client)
    create_contract(client, customer["id"], "PF-SUB-06")
    assert run_scheduled_subscriptions(client.session_factory) == 1
    assert run_scheduled_subscriptions(client.session_factory) == 0
    db = client.session_factory()
    assert db.query(ServiceContract).filter(ServiceContract.status == ContractStatus.ACTIVE).count() == 1
    assert db.query(Invoice).count() == 1
    db.close()


def test_first_and_last_month_are_prorated(client):
    create_admin(client)
    login_admin(client)
    customer = create_customer(client)
    # Mars 2026 = 31 jours. 31 000 DA par mois.
    starts = create_contract(client, customer["id"], "PF-SUB-08", monthly_fee="31000.00",
                             start=date(2026, 3, 17), end=date(2026, 12, 31))
    ends = create_contract(client, customer["id"], "PF-SUB-09", monthly_fee="31000.00",
                           start=date(2025, 1, 1), end=date(2026, 3, 10))
    full = create_contract(client, customer["id"], "PF-SUB-10", monthly_fee="31000.00",
                           start=date(2025, 1, 1), end=date(2026, 12, 31))

    preview = client.get("/api/v1/subscriptions/preview?period=2026-03")
    assert preview.status_code == 200, preview.text
    amounts = {item["contract_reference"]: item["amount_ht"] for item in preview.json()["items"]}
    assert amounts == {"PF-SUB-08": "15000.00", "PF-SUB-09": "10000.00", "PF-SUB-10": "31000.00"}
    assert preview.json()["total_ht"] == "56000.00"

    generated = client.post("/api/v1/subscriptions/generate", headers=ORIGIN, json={"period": "2026-03"})
    assert generated.status_code == 201, generated.text
    by_contract = {item["contract_id"]: item for item in generated.json()["created"]}
    assert set(by_contract) == {starts["id"], ends["id"], full["id"]}
    # Début le 17 mars : 15 jours sur 31. Fin le 10 mars : 10 jours sur 31.
    assert by_contract[starts["id"]]["total_ttc"] == "17850.00"
    assert by_contract[ends["id"]]["total_ttc"] == "11900.00"
    assert by_contract[full["id"]]["total_ttc"] == "36890.00"

    db = client.session_factory()
    lines = {invoice.contract_id: invoice.lines[0] for invoice in db.query(Invoice).filter(Invoice.contract_id.isnot(None)).all()}
    assert lines[starts["id"]].unit_price == 15000
    assert lines[starts["id"]].quantity == 1
    assert "(15/31 jours)" in lines[starts["id"]].description
    assert lines[ends["id"]].unit_price == 10000
    assert lines[full["id"]].unit_price == 31000
    assert "prorata" not in lines[full["id"]].description
    db.close()


def test_generated_draft_keeps_contract_and_tva(client):
    create_admin(client)
    login_admin(client)
    customer = create_customer(client)
    contract = create_contract(client, customer["id"], "PF-SUB-07", monthly_fee="45000.00")
    _, period = current_period()
    result = client.post("/api/v1/subscriptions/generate", headers=ORIGIN, json={"period": period})
    assert result.status_code == 201, result.text
    item = result.json()["created"][0]
    assert item["customer_id"] == customer["id"] and item["total_ttc"] == "53550.00"
    detail = client.get(f"/api/v1/invoices/{item['id']}").json()
    assert detail["contract_id"] == contract["id"]
    assert detail["tva_rate"] == "19.00"

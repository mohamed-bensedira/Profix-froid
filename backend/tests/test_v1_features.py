"""Tests de la version 1.0 : fuseaux horaires, verrouillage, MFA, mot de passe oublié, audit, facturation, planificateur."""
import re
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

import pyotp
import pytest
from fastapi.testclient import TestClient

from app.core.security import hash_password
from app.main import app
from app.models import (
    Branch,
    ContractStatus,
    Customer,
    Equipment,
    Intervention,
    InterventionPart,
    InterventionStatus,
    Part,
    ServiceContract,
    User,
    UserRole,
)
from app.services.maintenance import run_scheduled_generation

ORIGIN = {"Origin": "http://localhost:5173"}
PASSWORD = "StrongPassword!123"
API = "/api/v1"


def add_user(client, email, role=UserRole.ADMIN, branch_id=None, password=PASSWORD):
    db = client.session_factory()
    user = User(email=email, full_name=email.split("@")[0].title() + " Test", password_hash=hash_password(password), role=role, branch_id=branch_id)
    db.add(user)
    db.commit()
    uid = user.id
    db.close()
    return uid


def add_branch(client, code="ALG"):
    db = client.session_factory()
    branch = Branch(name=f"Agence {code}", code=code, city="Alger")
    db.add(branch)
    db.commit()
    bid = branch.id
    db.close()
    return bid


def session_for(email, password=PASSWORD, totp=None):
    c = TestClient(app)
    body = {"email": email, "password": password}
    if totp:
        body["totp_code"] = totp
    response = c.post(f"{API}/auth/login", headers=ORIGIN, json=body)
    return c, response


def logged(email, password=PASSWORD):
    c, response = session_for(email, password)
    assert response.status_code == 200, response.text
    return c


def post(c, path, json=None):
    return c.post(f"{API}{path}", headers=ORIGIN, json=json)


def patch(c, path, json):
    return c.patch(f"{API}{path}", headers=ORIGIN, json=json)


def add_customer(client, branch_id, name="Boucherie Test", **extra):
    db = client.session_factory()
    customer = Customer(company_name=name, contact_name="Karim B", phone="0550000000", address="Rue 1", city="Alger", branch_id=branch_id, **extra)
    db.add(customer)
    db.commit()
    cid = customer.id
    db.close()
    return cid


# ------------------------------------------------------------------ fuseaux horaires ------------------------------------------------------------------

def test_datetimes_are_serialized_with_explicit_utc_offset(client):
    add_user(client, "admin@profix.dz")
    admin = logged("admin@profix.dz")
    created = post(admin, "/customers", {"company_name": "Client Horaire", "contact_name": "Karim", "phone": "0550000000", "address": "Rue 1", "city": "Alger"})
    assert created.status_code == 201, created.text
    stamp = created.json()["created_at"]
    assert stamp.endswith("Z") or stamp.endswith("+00:00"), stamp
    parsed = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    assert abs((datetime.now(timezone.utc) - parsed).total_seconds()) < 60


# ------------------------------------------------------------------ verrouillage ------------------------------------------------------------------

def test_account_locks_after_repeated_failures_and_admin_can_unlock(client):
    add_user(client, "admin@profix.dz")
    branch = add_branch(client)
    tech_id = add_user(client, "tech@profix.dz", UserRole.TECHNICIAN, branch)
    for _ in range(5):
        _, r = session_for("tech@profix.dz", "mauvais-mot-de-passe")
        assert r.status_code == 401
    _, locked = session_for("tech@profix.dz", PASSWORD)
    assert locked.status_code == 429
    assert int(locked.headers["Retry-After"]) > 0
    admin = logged("admin@profix.dz")
    unlocked = post(admin, f"/users/{tech_id}/unlock")
    assert unlocked.status_code == 200 and unlocked.json()["locked_until"] is None
    _, ok = session_for("tech@profix.dz", PASSWORD)
    assert ok.status_code == 200


def test_lock_expires_by_itself_and_success_resets_counter(client):
    uid = add_user(client, "admin@profix.dz")
    for _ in range(3):
        session_for("admin@profix.dz", "mauvais-mot-de-passe")
    assert logged("admin@profix.dz")  # un succès remet le compteur à zéro
    db = client.session_factory()
    user = db.get(User, uid)
    assert user.failed_login_count == 0
    user.locked_until = datetime.now(timezone.utc) - timedelta(minutes=1)
    db.commit()
    db.close()
    _, r = session_for("admin@profix.dz")
    assert r.status_code == 200


def test_unknown_and_known_users_get_identical_failure_response(client):
    add_user(client, "admin@profix.dz")
    _, unknown = session_for("inconnu@profix.dz", "mauvais-mot-de-passe")
    _, wrong = session_for("admin@profix.dz", "mauvais-mot-de-passe")
    assert unknown.status_code == wrong.status_code == 401
    assert unknown.json() == wrong.json()


def test_security_headers_also_present_on_csrf_rejection(client):
    response = client.post(f"{API}/auth/login", headers={"Origin": "https://evil.example"}, json={"email": "a@b.dz", "password": "x"})
    assert response.status_code == 403
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["x-content-type-options"] == "nosniff"


# ------------------------------------------------------------------ MFA ------------------------------------------------------------------

def test_mfa_full_lifecycle_with_replay_protection(client):
    add_user(client, "admin@profix.dz")
    admin = logged("admin@profix.dz")
    setup = post(admin, "/auth/mfa/setup")
    assert setup.status_code == 200
    secret = setup.json()["secret"]
    assert setup.json()["qr_svg"].startswith("<svg") and "otpauth://totp/" in setup.json()["otpauth_uri"]
    assert post(admin, "/auth/mfa/enable", {"code": "000000"}).status_code == 422
    totp = pyotp.TOTP(secret)
    assert post(admin, "/auth/mfa/enable", {"code": totp.now()}).json()["mfa_enabled"] is True

    _, no_code = session_for("admin@profix.dz")
    assert no_code.status_code == 401 and no_code.json()["detail"] == "MFA_REQUIRED"
    _, replay = session_for("admin@profix.dz", totp=totp.now())
    assert replay.status_code == 401  # le pas utilisé pour l'activation est déjà consommé
    ahead = totp.at(datetime.now().timestamp() + 30)  # pas suivant, dans la fenêtre de tolérance
    session, ok = session_for("admin@profix.dz", totp=ahead)
    assert ok.status_code == 200
    _, reused = session_for("admin@profix.dz", totp=ahead)
    assert reused.status_code == 401
    # désactivation : le pas suivant n'est pas encore consommé
    db = client.session_factory()
    user = db.query(User).filter(User.email == "admin@profix.dz").one()
    user.mfa_last_step = 0
    db.commit()
    db.close()
    assert post(session, "/auth/mfa/disable", {"password": "mauvais", "code": totp.now()}).status_code == 400
    off = post(session, "/auth/mfa/disable", {"password": PASSWORD, "code": totp.now()})
    assert off.status_code == 200 and off.json()["mfa_enabled"] is False
    assert session_for("admin@profix.dz")[1].status_code == 200


def test_admin_can_reset_lost_authenticator(client):
    add_user(client, "admin@profix.dz")
    branch = add_branch(client)
    tech_id = add_user(client, "tech@profix.dz", UserRole.TECHNICIAN, branch)
    db = client.session_factory()
    tech = db.get(User, tech_id)
    tech.mfa_secret, tech.mfa_enabled = pyotp.random_base32(), True
    db.commit()
    db.close()
    assert session_for("tech@profix.dz")[1].json()["detail"] == "MFA_REQUIRED"
    admin = logged("admin@profix.dz")
    reset = post(admin, f"/users/{tech_id}/mfa/reset")
    assert reset.status_code == 200 and reset.json()["mfa_enabled"] is False
    assert session_for("tech@profix.dz")[1].status_code == 200


# ------------------------------------------------------------------ mot de passe oublié ------------------------------------------------------------------

@pytest.fixture()
def mailbox(monkeypatch):
    sent = []
    monkeypatch.setattr("app.api.security.send_email", lambda to, subject, body: sent.append((to, subject, body)) or True)
    return sent


def test_password_reset_flow_is_single_use_and_revokes_sessions(client, mailbox):
    add_user(client, "admin@profix.dz")
    admin = logged("admin@profix.dz")
    unknown = post(client, "/auth/forgot-password", {"email": "personne@profix.dz"})
    assert unknown.status_code == 204 and mailbox == []
    assert post(client, "/auth/forgot-password", {"email": "admin@profix.dz"}).status_code == 204
    assert len(mailbox) == 1 and mailbox[0][0] == "admin@profix.dz"
    token = re.search(r"reset_token=([\w-]+)", mailbox[0][2]).group(1)
    assert post(client, "/auth/reset-password", {"token": token, "new_password": "court"}).status_code == 422
    assert post(client, "/auth/reset-password", {"token": "x" * 43, "new_password": "NouveauMotDePasse!456"}).status_code == 400
    assert post(client, "/auth/reset-password", {"token": token, "new_password": "NouveauMotDePasse!456"}).status_code == 204
    assert post(client, "/auth/reset-password", {"token": token, "new_password": "AutreMotDePasse!789"}).status_code == 400
    assert admin.get(f"{API}/auth/me").status_code == 401  # session précédente révoquée
    assert session_for("admin@profix.dz", PASSWORD)[1].status_code == 401
    assert session_for("admin@profix.dz", "NouveauMotDePasse!456")[1].status_code == 200


def test_reset_token_expires_and_requests_are_rate_limited(client, mailbox):
    add_user(client, "admin@profix.dz")
    for _ in range(5):
        post(client, "/auth/forgot-password", {"email": "admin@profix.dz"})
    assert len(mailbox) == 3  # au plus 3 jetons par heure et par compte
    token = re.search(r"reset_token=([\w-]+)", mailbox[0][2]).group(1)
    from app.models import PasswordResetToken
    db = client.session_factory()
    for row in db.query(PasswordResetToken).all():
        row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1)
    db.commit()
    db.close()
    assert post(client, "/auth/reset-password", {"token": token, "new_password": "NouveauMotDePasse!456"}).status_code == 400


# ------------------------------------------------------------------ audit ------------------------------------------------------------------

def test_audit_log_records_security_events_and_is_admin_only(client):
    add_user(client, "admin@profix.dz")
    branch = add_branch(client)
    add_user(client, "mgr@profix.dz", UserRole.MANAGER, branch)
    session_for("admin@profix.dz", "mauvais-mot-de-passe")
    admin = logged("admin@profix.dz")
    post(admin, "/customers", {"company_name": "Client Audit", "contact_name": "Karim", "phone": "0550000000", "address": "Rue 1", "city": "Alger"})
    logs = admin.get(f"{API}/audit-logs?page_size=50").json()
    actions = [row["action"] for row in logs["items"]]
    assert {"auth.login_failed", "auth.login", "customer.create"} <= set(actions)
    filtered = admin.get(f"{API}/audit-logs?action=auth.login_failed").json()
    assert filtered["total"] == 1 and filtered["items"][0]["actor_email"] == "admin@profix.dz"
    assert logged("mgr@profix.dz").get(f"{API}/audit-logs").status_code == 403


# ------------------------------------------------------------------ facturation ------------------------------------------------------------------

def setup_billing(client):
    add_user(client, "admin@profix.dz")
    alg, ora = add_branch(client, "ALG"), add_branch(client, "ORA")
    add_user(client, "mgr@profix.dz", UserRole.MANAGER, alg)
    add_user(client, "mgr-ora@profix.dz", UserRole.MANAGER, ora)
    add_user(client, "tech@profix.dz", UserRole.TECHNICIAN, alg)
    customer = add_customer(client, alg, nif="099916000123456", rc_number="16/00-1234567B21", nis="099916010000000", tax_article="16010123456")
    return logged("mgr@profix.dz"), customer


LINES = [{"description": "Remplacement compresseur", "quantity": "1", "unit_price": "8000.00"}, {"description": "Gaz R404A (kg)", "quantity": "2.5", "unit_price": "800.00"}]


def test_quote_totals_lifecycle_and_conversion_to_invoice(client):
    manager, customer = setup_billing(client)
    quote = post(manager, "/quotes", {"customer_id": customer, "lines": LINES})
    assert quote.status_code == 201, quote.text
    q = quote.json()
    assert q["number"].startswith("DV-") and q["number"].endswith("-0001")
    assert (q["subtotal_ht"], q["tva_amount"], q["total_ttc"]) == ("10000.00", "1900.00", "11900.00")
    assert q["lines"][1]["line_total"] == "2000.00"
    assert post(manager, f"/quotes/{q['id']}/invoice").status_code == 422  # pas encore accepté
    assert post(manager, f"/quotes/{q['id']}/status", {"status": "accepted"}).status_code == 422  # brouillon -> accepté interdit
    edited = patch(manager, f"/quotes/{q['id']}", {"tva_rate": "9", "lines": [LINES[0]]})
    assert edited.json()["total_ttc"] == "8720.00"
    assert post(manager, f"/quotes/{q['id']}/status", {"status": "sent"}).status_code == 200
    assert patch(manager, f"/quotes/{q['id']}", {"notes": "x"}).status_code == 422  # plus modifiable
    assert post(manager, f"/quotes/{q['id']}/status", {"status": "accepted"}).status_code == 200
    invoice = post(manager, f"/quotes/{q['id']}/invoice")
    assert invoice.status_code == 201 and invoice.json()["status"] == "draft" and invoice.json()["number"] is None
    assert post(manager, f"/quotes/{q['id']}/invoice").status_code == 409
    assert manager.get(f"{API}/quotes/{q['id']}").json()["invoice_id"] == invoice.json()["id"]


def test_invalid_tva_and_empty_lines_are_rejected(client):
    manager, customer = setup_billing(client)
    assert post(manager, "/quotes", {"customer_id": customer, "tva_rate": "7", "lines": LINES}).status_code == 422
    assert post(manager, "/quotes", {"customer_id": customer, "lines": []}).status_code == 422
    assert post(manager, "/invoices", {"customer_id": customer, "lines": [{"description": "x y", "quantity": "-1", "unit_price": "10"}]}).status_code == 422


def test_invoice_issue_numbering_snapshot_payments_and_cancellation(client):
    manager, customer = setup_billing(client)
    first = post(manager, "/invoices", {"customer_id": customer, "lines": LINES, "notes": "Paiement à 30 jours"}).json()
    issued = post(manager, f"/invoices/{first['id']}/issue")
    assert issued.status_code == 200, issued.text
    data = issued.json()
    year = datetime.now(ZoneInfo("Africa/Algiers")).year
    assert data["number"] == f"FA-{year}-0001" and data["status"] == "issued"
    assert data["bill_to_nif"] == "099916000123456" and data["bill_to_name"] == "Boucherie Test"
    assert data["total_ttc"] == "11900.00" and data["balance_due"] == "11900.00" and data["overdue"] is False
    assert patch(manager, f"/invoices/{first['id']}", {"notes": "x"}).status_code == 422  # immuable
    assert manager.delete(f"{API}/invoices/{first['id']}", headers=ORIGIN).status_code == 422

    # le snapshot ne bouge plus si le client change
    db = client.session_factory()
    db.get(Customer, customer).company_name = "Nouveau Nom"
    db.commit()
    db.close()
    assert manager.get(f"{API}/invoices/{first['id']}").json()["bill_to_name"] == "Boucherie Test"

    assert post(manager, f"/invoices/{first['id']}/payments", {"amount": "20000", "method": "cash"}).status_code == 422  # dépasse le solde
    part = post(manager, f"/invoices/{first['id']}/payments", {"amount": "5000", "method": "cash", "reference": "REC-1"})
    assert part.status_code == 201 and part.json()["status"] == "partially_paid" and part.json()["balance_due"] == "6900.00"
    assert post(manager, f"/invoices/{first['id']}/cancel", {"reason": "Erreur de saisie"}).status_code == 422  # déjà payée en partie
    done = post(manager, f"/invoices/{first['id']}/payments", {"amount": "6900", "method": "bank_transfer"})
    assert done.json()["status"] == "paid" and done.json()["balance_due"] == "0.00"
    assert post(manager, f"/invoices/{first['id']}/payments", {"amount": "1", "method": "cash"}).status_code == 422

    second = post(manager, "/invoices", {"customer_id": customer, "lines": [LINES[0]]}).json()
    assert post(manager, f"/invoices/{second['id']}/issue").json()["number"] == f"FA-{year}-0002"
    cancelled = post(manager, f"/invoices/{second['id']}/cancel", {"reason": "Client a annulé la commande"})
    assert cancelled.json()["status"] == "cancelled" and cancelled.json()["balance_due"] == "0.00"
    third = post(manager, "/invoices", {"customer_id": customer, "lines": [LINES[0]]}).json()
    assert post(manager, f"/invoices/{third['id']}/issue").json()["number"] == f"FA-{year}-0003"  # numéro annulé non réutilisé


def test_overdue_detection_and_dashboard_metrics(client):
    manager, customer = setup_billing(client)
    invoice = post(manager, "/invoices", {"customer_id": customer, "lines": LINES}).json()
    post(manager, f"/invoices/{invoice['id']}/issue")
    db = client.session_factory()
    from app.models import Invoice
    row = db.get(Invoice, invoice["id"])
    row.due_date = date.today() - timedelta(days=10)
    db.commit()
    db.close()
    listing = manager.get(f"{API}/invoices?overdue=true").json()
    assert listing["total"] == 1 and listing["items"][0]["overdue"] is True
    summary = manager.get(f"{API}/dashboard/summary").json()
    assert summary["overdue_invoices"] == 1
    assert Decimal(summary["outstanding_total"]) == Decimal("11900.00")
    assert Decimal(summary["invoiced_month"]) == Decimal("11900.00")


def test_invoice_from_completed_intervention_includes_labor_and_parts(client):
    manager, customer = setup_billing(client)
    admin_id = add_user(client, "boss@profix.dz")
    db = client.session_factory()
    branch_id = db.get(Customer, customer).branch_id
    part = Part(branch_id=branch_id, sku="CMP-9", name="Condenseur", category="froid", unit_price=Decimal("1500.00"), stock_quantity=10)
    open_one = Intervention(reference="PF-X-1", customer_id=customer, created_by_user_id=admin_id, title="Panne", status=InterventionStatus.IN_PROGRESS)
    done = Intervention(reference="PF-X-2", customer_id=customer, created_by_user_id=admin_id, title="Réparation", status=InterventionStatus.COMPLETED, amount=Decimal("3000.00"))
    empty = Intervention(reference="PF-X-3", customer_id=customer, created_by_user_id=admin_id, title="Visite", status=InterventionStatus.COMPLETED)
    db.add_all([part, open_one, done, empty])
    db.flush()
    db.add(InterventionPart(intervention_id=done.id, part_id=part.id, quantity=Decimal("2"), unit_price=Decimal("1500.00")))
    db.commit()
    open_id, done_id, empty_id = open_one.id, done.id, empty.id
    db.close()
    assert post(manager, f"/interventions/{open_id}/invoice", {}).status_code == 422
    assert post(manager, f"/interventions/{empty_id}/invoice", {}).status_code == 422
    made = post(manager, f"/interventions/{done_id}/invoice", {})
    assert made.status_code == 201, made.text
    body = made.json()
    assert [line["line_total"] for line in body["lines"]] == ["3000.00", "3000.00"] and body["total_ttc"] == "7140.00"
    assert post(manager, f"/interventions/{done_id}/invoice", {}).status_code == 409


def test_billing_is_isolated_by_branch_and_closed_to_technicians(client):
    manager, customer = setup_billing(client)
    invoice = post(manager, "/invoices", {"customer_id": customer, "lines": LINES}).json()
    other = logged("mgr-ora@profix.dz")
    assert other.get(f"{API}/invoices/{invoice['id']}").status_code == 404
    assert other.get(f"{API}/invoices").json()["total"] == 0
    assert post(other, "/invoices", {"customer_id": customer, "lines": LINES}).status_code == 404
    tech = logged("tech@profix.dz")
    assert tech.get(f"{API}/invoices").status_code == 403
    assert tech.get(f"{API}/quotes").status_code == 403
    assert logged("admin@profix.dz").get(f"{API}/invoices/{invoice['id']}").status_code == 200


def test_pdf_documents_and_csv_exports(client):
    manager, customer = setup_billing(client)
    invoice = post(manager, "/invoices", {"customer_id": customer, "lines": LINES}).json()
    post(manager, f"/invoices/{invoice['id']}/issue")
    pdf = manager.get(f"{API}/invoices/{invoice['id']}/pdf")
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF") and pdf.headers["content-type"] == "application/pdf"
    quote = post(manager, "/quotes", {"customer_id": customer, "lines": LINES}).json()
    assert manager.get(f"{API}/quotes/{quote['id']}/pdf").content.startswith(b"%PDF")
    csv_response = manager.get(f"{API}/invoices/export.csv")
    text = csv_response.content.decode("utf-8")
    assert text.startswith("﻿Numéro;Date;") and "FA-" in text and "11900,00" in text
    # injection de formule : une cellule commençant par = est neutralisée
    db = client.session_factory()
    db.get(Customer, customer).company_name = "=HYPERLINK(\"http://evil\")"
    db.commit()
    db.close()
    assert "'=HYPERLINK" in manager.get(f"{API}/customers/export.csv").content.decode("utf-8")


def test_amount_in_words_french():
    from app.api.billing import amount_in_words
    assert amount_in_words(Decimal("11900")) == "onze mille neuf cents dinars algériens"
    assert amount_in_words(Decimal("1.50")) == "un dinar algérien et cinquante centimes"


def test_production_blocks_invoice_issue_without_legal_identity(client, monkeypatch):
    manager, customer = setup_billing(client)
    invoice = post(manager, "/invoices", {"customer_id": customer, "lines": LINES}).json()
    from app.core.config import settings
    monkeypatch.setattr(settings, "app_env", "production")
    refused = post(manager, f"/invoices/{invoice['id']}/issue")
    assert refused.status_code == 422 and "mentions légales" in refused.json()["detail"]
    monkeypatch.setattr(settings, "company_name", "Froid Service SARL")
    monkeypatch.setattr(settings, "company_nif", "099916000999999")
    monkeypatch.setattr(settings, "company_address", "Zone industrielle, Alger")
    assert post(manager, f"/invoices/{invoice['id']}/issue").status_code == 200


# ------------------------------------------------------------------ planificateur ------------------------------------------------------------------

def test_scheduler_generates_visits_once_for_active_contracts(client):
    add_user(client, "admin@profix.dz")
    branch = add_branch(client)
    customer = add_customer(client, branch)
    today = datetime.now(ZoneInfo("Africa/Algiers")).date()
    db = client.session_factory()
    equipment = Equipment(customer_id=customer, label="Chambre froide 1", category="chambre froide")
    contract = ServiceContract(
        customer_id=customer, reference="CT-SCH-1", plan_name="Premium", start_date=today - timedelta(days=30),
        end_date=today + timedelta(days=400), monthly_fee=Decimal("10000"), visit_frequency_months=1, status=ContractStatus.ACTIVE,
    )
    paused = ServiceContract(
        customer_id=customer, reference="CT-SCH-2", plan_name="Pause", start_date=today, end_date=today + timedelta(days=400),
        monthly_fee=Decimal("1"), visit_frequency_months=1, status=ContractStatus.PAUSED,
    )
    contract.equipment.append(equipment)
    paused.equipment.append(equipment)
    db.add_all([equipment, contract, paused])
    db.commit()
    contract_id, paused_id = contract.id, paused.id
    db.close()
    created = run_scheduled_generation(client.session_factory)
    assert created >= 3
    assert run_scheduled_generation(client.session_factory) == 0  # idempotent
    db = client.session_factory()
    assert db.query(Intervention).filter(Intervention.contract_id == contract_id).count() == created
    assert db.query(Intervention).filter(Intervention.contract_id == paused_id).count() == 0
    db.close()

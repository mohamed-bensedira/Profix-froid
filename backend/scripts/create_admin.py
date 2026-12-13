import argparse
from getpass import getpass

from sqlalchemy import func

from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import User, UserRole


def main() -> None:
    parser = argparse.ArgumentParser(description="Créer le premier compte administrateur ProFix Froid")
    parser.add_argument("--email", required=True)
    parser.add_argument("--name", required=True)
    args = parser.parse_args()

    password = getpass("Mot de passe administrateur (12 caractères minimum) : ")
    confirmation = getpass("Confirmer le mot de passe : ")
    if password != confirmation:
        raise SystemExit("Les mots de passe ne correspondent pas.")
    if len(password) < 12:
        raise SystemExit("Le mot de passe doit contenir au moins 12 caractères.")

    db = SessionLocal()
    try:
        existing = db.query(User).filter(func.lower(User.email) == args.email.lower()).first()
        if existing:
            raise SystemExit("Un utilisateur avec cette adresse existe déjà.")
        user = User(email=args.email.lower(), full_name=args.name.strip(), password_hash=hash_password(password), role=UserRole.ADMIN)
        db.add(user)
        db.commit()
        print(f"Administrateur créé : {user.email} (id={user.id})")
    finally:
        db.close()


if __name__ == "__main__":
    main()

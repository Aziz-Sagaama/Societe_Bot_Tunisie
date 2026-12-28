"""Crée et alimente db/societes.db. Données d'entreprises entièrement fictives."""
import random
import sqlite3
from pathlib import Path

DB_DIR = Path(__file__).resolve().parent
DB_PATH = DB_DIR / "societes.db"

# id, sigle, nom, min, max, capital min, responsabilité, référence
FORMES = [
    (1, "SARL", "Société à responsabilité limitée", 2, 50, None, "limitée aux apports", "CSC art. 90, 92, 93"),
    (2, "SUARL", "Société unipersonnelle à responsabilité limitée", 1, 1, None, "limitée aux apports", "CSC art. 90, 148, 149"),
    (3, "SA", "Société anonyme", 7, None, 5000, "limitée aux apports", "CSC art. 160, 161 (50000 TND si appel public à l'épargne)"),
    (4, "SNC", "Société en nom collectif", 2, None, None, "illimitée et solidaire", "CSC art. 54, 55"),
    (5, "SCA", "Société en commandite par actions", 4, None, None, "mixte (commandités et commanditaires)", "CSC art. 390"),
]

# nom, forme, gouvernorat, secteur, capital, effectif, CA, date, label
ENTREPRISES = [
    ("Carthage Soft", 1, "Tunis", "Informatique", 20000, 14, 620000, "2019-03-12", 1),
    ("Sahel Textile", 3, "Sousse", "Textile", 800000, 210, 9400000, "2008-06-01", 0),
    ("Gafsa Agro", 1, "Gafsa", "Agroalimentaire", 45000, 23, 1150000, "2015-09-20", 0),
    ("MedTech Sfax", 1, "Sfax", "Santé", 60000, 31, 1850000, "2020-01-15", 1),
    ("Jasmin Conseil", 2, "Ariana", "Conseil", 5000, 3, 140000, "2021-05-04", 0),
    ("Djerba Voyages", 1, "Médenine", "Tourisme", 30000, 12, 730000, "2012-04-18", 0),
    ("Bizerte Marine", 3, "Bizerte", "Transport", 1200000, 95, 6200000, "2005-11-30", 0),
    ("GreenWatt", 1, "Nabeul", "Énergie", 15000, 8, 260000, "2022-02-08", 1),
    ("Kairouan Frères", 4, "Kairouan", "Commerce", 25000, 6, 380000, "2010-07-07", 0),
    ("EduNova", 2, "Tunis", "Éducation", 3000, 5, 95000, "2023-10-02", 1),
    ("Tozeur Dattes Export", 3, "Tozeur", "Agroalimentaire", 250000, 64, 5100000, "2011-12-14", 0),
    ("Monastir Data", 1, "Monastir", "Informatique", 10000, 11, 410000, "2021-09-27", 1),
    ("Béja Laiterie", 3, "Béja", "Agroalimentaire", 600000, 130, 7800000, "2001-03-03", 0),
    ("Atlas BTP", 5, "Ben Arous", "BTP", 400000, 72, 3900000, "2014-08-19", 0),
    ("PayLink", 1, "Tunis", "Fintech", 100000, 27, 990000, "2020-11-11", 1),
    ("Olivia Bio", 2, "Sfax", "Agroalimentaire", 8000, 4, 120000, "2024-01-22", 0),
]

# Nombre d'associés par forme, conforme aux minima et maxima ci-dessus.
NB_ASSOCIES = {1: 3, 2: 1, 3: 7, 4: 2, 5: 4}
PRENOMS = ["Amine", "Sarra", "Youssef", "Ines", "Mehdi", "Rim", "Karim", "Nour", "Walid", "Salma"]
NOMS = ["Ben Ali", "Trabelsi", "Gharbi", "Jlassi", "Mabrouk", "Haddad", "Chebbi", "Ayari", "Saidi", "Mejri"]


def create_database(path=DB_PATH):
    rng = random.Random(42)  # données reproductibles
    path = Path(path)
    path.unlink(missing_ok=True)
    connection = sqlite3.connect(path)
    connection.executescript((DB_DIR / "schema.sql").read_text(encoding="utf-8"))
    connection.executemany("INSERT INTO formes_juridiques VALUES (?,?,?,?,?,?,?,?)", FORMES)
    for company_id, row in enumerate(ENTREPRISES, start=1):
        connection.execute("INSERT INTO entreprises VALUES (?,?,?,?,?,?,?,?,?,?)", (company_id, *row))
        count = NB_ASSOCIES[row[1]]
        weights = [rng.randint(10, 40) for _ in range(count)]
        shares = [round(100 * w / sum(weights), 2) for w in weights]
        shares[0] = round(100 - sum(shares[1:]), 2)
        for index, share in enumerate(shares):
            connection.execute(
                "INSERT INTO associes (entreprise_id, nom, type_personne, part_capital_pct, est_dirigeant)"
                " VALUES (?,?,?,?,?)",
                (company_id, f"{rng.choice(PRENOMS)} {rng.choice(NOMS)}", "physique", share, int(index == 0)),
            )
    connection.commit()
    connection.close()
    return path


if __name__ == "__main__":
    print(f"Base créée : {create_database()}")
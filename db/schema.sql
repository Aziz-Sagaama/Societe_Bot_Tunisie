PRAGMA foreign_keys = ON;

-- Règles issues du Code des sociétés commerciales (PDF du corpus).
CREATE TABLE formes_juridiques (
    id INTEGER PRIMARY KEY,
    sigle TEXT NOT NULL UNIQUE,
    nom TEXT NOT NULL,
    associes_min INTEGER NOT NULL,
    associes_max INTEGER,              -- NULL : aucun maximum enregistré
    capital_min_tnd REAL,              -- NULL : aucun minimum enregistré
    responsabilite TEXT NOT NULL,
    article_reference TEXT NOT NULL
);

-- Entreprises FICTIVES (données de démonstration).
CREATE TABLE entreprises (
    id INTEGER PRIMARY KEY,
    nom TEXT NOT NULL UNIQUE,
    forme_id INTEGER NOT NULL REFERENCES formes_juridiques(id),
    gouvernorat TEXT NOT NULL,
    secteur TEXT NOT NULL,
    capital_tnd REAL NOT NULL CHECK (capital_tnd > 0),
    effectif INTEGER NOT NULL CHECK (effectif >= 0),
    chiffre_affaires_tnd REAL NOT NULL CHECK (chiffre_affaires_tnd >= 0),
    date_creation TEXT NOT NULL,       -- AAAA-MM-JJ
    label_startup INTEGER NOT NULL DEFAULT 0 CHECK (label_startup IN (0, 1))
);

CREATE TABLE associes (
    id INTEGER PRIMARY KEY,
    entreprise_id INTEGER NOT NULL REFERENCES entreprises(id),
    nom TEXT NOT NULL,
    type_personne TEXT NOT NULL CHECK (type_personne IN ('physique', 'morale')),
    part_capital_pct REAL NOT NULL CHECK (part_capital_pct > 0 AND part_capital_pct <= 100),
    est_dirigeant INTEGER NOT NULL DEFAULT 0 CHECK (est_dirigeant IN (0, 1))
);
-- Objekte im Datenordner: je Art eine Tabelle, je Merkmal eine Spalte, je Liste
-- eine Tabelle ART_MERKMAL. Eine Bedingung heißt wie ihr Merkmal, weil SQLite
-- im Fehler nur diesen Namen nennt.

-- Kennung: kein ASCII-Zeichen außer Buchstaben, Ziffern, - und _.
CREATE TABLE projekt (
    id TEXT NOT NULL PRIMARY KEY CONSTRAINT id CHECK (
        id <> '' AND id NOT GLOB '*[' || char(1) || '-,./:-@[-^`{-' || char(127) || ']*'
    ),
    "commit" TEXT NOT NULL CONSTRAINT "commit" CHECK (
        length("commit") = 40 AND "commit" NOT GLOB '*[^0-9a-f]*'
    ),
    date TEXT NOT NULL CONSTRAINT date CHECK (
        date GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'
    )
);

CREATE TABLE projekt_passages (
    projekt TEXT NOT NULL REFERENCES projekt (id),
    position INTEGER NOT NULL,
    -- PFAD:ZEILE oder PFAD:VON-BIS; genau prüft es der Vertrag der Kopie.
    source TEXT NOT NULL CONSTRAINT source CHECK (source GLOB '?*:[1-9]*'),
    section TEXT CONSTRAINT section CHECK (section <> ''),
    text TEXT NOT NULL CONSTRAINT text CHECK (text <> ''),
    PRIMARY KEY (projekt, position)
);

CREATE TABLE projekt_parts (
    projekt TEXT NOT NULL REFERENCES projekt (id),
    position INTEGER NOT NULL,
    path TEXT NOT NULL CONSTRAINT path CHECK (path <> ''),
    language TEXT NOT NULL CONSTRAINT language CHECK (language <> ''),
    files INTEGER NOT NULL CONSTRAINT files CHECK (
        typeof(files) = 'integer' AND files >= 1
    ),
    source TEXT NOT NULL CONSTRAINT source CHECK (source <> ''),
    PRIMARY KEY (projekt, position)
);

CREATE TABLE projekt_packages (
    projekt TEXT NOT NULL REFERENCES projekt (id),
    position INTEGER NOT NULL,
    packages TEXT NOT NULL CONSTRAINT packages CHECK (packages <> ''),
    PRIMARY KEY (projekt, position)
);

CREATE TABLE quelle (
    id TEXT NOT NULL PRIMARY KEY CONSTRAINT id CHECK (
        id <> '' AND id NOT GLOB '*[' || char(1) || '-,./:-@[-^`{-' || char(127) || ']*'
    ),
    typ TEXT NOT NULL CONSTRAINT typ CHECK (
        typ IN ('projekt', 'empfehlung', 'aeusserung', 'dokument')
    ),
    titel TEXT NOT NULL CONSTRAINT titel CHECK (titel <> ''),
    projekt TEXT REFERENCES projekt (id),
    frage TEXT CONSTRAINT frage CHECK (frage <> ''),
    -- Name aus [quellen]; fundstelle ist dann PFAD[:ZEILEN] darin.
    ordner TEXT CONSTRAINT ordner CHECK (ordner <> ''),
    fundstelle TEXT CONSTRAINT fundstelle CHECK (fundstelle <> ''),
    zitat TEXT CONSTRAINT zitat CHECK (zitat <> ''),
    -- Tag, an dem das Zitat zuletzt an der Fundstelle stand.
    gefunden TEXT CONSTRAINT gefunden CHECK (
        gefunden GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'
    ),
    datum TEXT CONSTRAINT datum CHECK (
        datum GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'
    ),
    "commit" TEXT CONSTRAINT "commit" CHECK (
        length("commit") = 40 AND "commit" NOT GLOB '*[^0-9a-f]*'
    )
);

CREATE TABLE aussage (
    id TEXT NOT NULL PRIMARY KEY CONSTRAINT id CHECK (
        id <> '' AND id NOT GLOB '*[' || char(1) || '-,./:-@[-^`{-' || char(127) || ']*'
    ),
    text TEXT NOT NULL CONSTRAINT text CHECK (text <> ''),
    status TEXT NOT NULL CONSTRAINT status CHECK (
        status IN ('offen', 'bestaetigt', 'abgelehnt')
    ),
    typ TEXT CONSTRAINT typ CHECK (typ IN ('rolle', 'tatsache', 'zahl')),
    umfang TEXT CONSTRAINT umfang CHECK (
        umfang IN ('grundentwurf', 'wiederkehrende_rolle', 'einzelbeispiel')
    ),
    datum TEXT CONSTRAINT datum CHECK (
        datum GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'
    ),
    "commit" TEXT CONSTRAINT "commit" CHECK (
        length("commit") = 40 AND "commit" NOT GLOB '*[^0-9a-f]*'
    ),
    projekt TEXT REFERENCES projekt (id),
    -- Nur der Mensch urteilt (Befehl urteil).
    urteil_grund TEXT CONSTRAINT "urteil.grund" CHECK (urteil_grund <> ''),
    urteil_datum TEXT CONSTRAINT "urteil.datum" CHECK (
        urteil_datum GLOB '[0-9][0-9][0-9][0-9]-[0-9][0-9]-[0-9][0-9]'
    ),
    CONSTRAINT urteil CHECK ((urteil_grund IS NULL) = (urteil_datum IS NULL))
);

CREATE TABLE aussage_quellen (
    aussage TEXT NOT NULL REFERENCES aussage (id),
    position INTEGER NOT NULL,
    quelle TEXT REFERENCES quelle (id),
    projekt TEXT REFERENCES projekt (id),
    PRIMARY KEY (aussage, position),
    CONSTRAINT quellen CHECK ((quelle IS NULL) <> (projekt IS NULL))
);

-- Ersetzte Wortlaute, der älteste zuerst.
CREATE TABLE aussage_frueher (
    aussage TEXT NOT NULL REFERENCES aussage (id),
    position INTEGER NOT NULL,
    frueher TEXT NOT NULL CONSTRAINT frueher CHECK (frueher <> ''),
    PRIMARY KEY (aussage, position)
);

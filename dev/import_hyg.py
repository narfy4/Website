
import csv
import getpass
import psycopg

CSV_PATH = "/datasets/stars/hygdata_v41.csv"

# Official constellation abbreviations and names.
CONSTELLATIONS = {
    "And": "Andromeda", "Ant": "Antlia", "Aps": "Apus",
    "Aqr": "Aquarius", "Aql": "Aquila", "Ara": "Ara",
    "Ari": "Aries", "Aur": "Auriga", "Boo": "Bootes",
    "Cae": "Caelum", "Cam": "Camelopardalis", "Cnc": "Cancer",
    "CVn": "Canes Venatici", "CMa": "Canis Major",
    "CMi": "Canis Minor", "Cap": "Capricornus",
    "Car": "Carina", "Cas": "Cassiopeia", "Cen": "Centaurus",
    "Cep": "Cepheus", "Cet": "Cetus", "Cha": "Chamaeleon",
    "Cir": "Circinus", "Col": "Columba", "Com": "Coma Berenices",
    "CrA": "Corona Australis", "CrB": "Corona Borealis",
    "Crv": "Corvus", "Crt": "Crater", "Cru": "Crux",
    "Cyg": "Cygnus", "Del": "Delphinus", "Dor": "Dorado",
    "Dra": "Draco", "Equ": "Equuleus", "Eri": "Eridanus",
    "For": "Fornax", "Gem": "Gemini", "Gru": "Grus",
    "Her": "Hercules", "Hor": "Horologium", "Hya": "Hydra",
    "Hyi": "Hydrus", "Ind": "Indus", "Lac": "Lacerta",
    "Leo": "Leo", "LMi": "Leo Minor", "Lep": "Lepus",
    "Lib": "Libra", "Lup": "Lupus", "Lyn": "Lynx",
    "Lyr": "Lyra", "Men": "Mensa", "Mic": "Microscopium",
    "Mon": "Monoceros", "Mus": "Musca", "Nor": "Norma",
    "Oct": "Octans", "Oph": "Ophiuchus", "Ori": "Orion",
    "Pav": "Pavo", "Peg": "Pegasus", "Per": "Perseus",
    "Phe": "Phoenix", "Pic": "Pictor", "Psc": "Pisces",
    "PsA": "Piscis Austrinus", "Pup": "Puppis",
    "Pyx": "Pyxis", "Ret": "Reticulum", "Sge": "Sagitta",
    "Sgr": "Sagittarius", "Sco": "Scorpius", "Scl": "Sculptor",
    "Sct": "Scutum", "Ser": "Serpens", "Sex": "Sextans",
    "Tau": "Taurus", "Tel": "Telescopium",
    "TrA": "Triangulum Australe", "Tri": "Triangulum",
    "Tuc": "Tucana", "UMa": "Ursa Major",
    "UMi": "Ursa Minor", "Vel": "Vela", "Vir": "Virgo",
    "Vol": "Volans", "Vul": "Vulpecula"
}


def optional_float(value):
    value = value.strip()
    return float(value) if value else None


def main():
    password = getpass.getpass("PostgreSQL password: ")

    print("Reading HYG dataset...")

    with open(CSV_PATH, newline="", encoding="utf-8-sig") as file:
        rows = list(csv.DictReader(file))

    print(f"Records found: {len(rows):,}")

    # Identify all distinct reference values.
    abbreviations = {
        row["con"].strip()
        for row in rows
        if row["con"].strip()
    }

    spectral_classes = {
        row["spect"].strip()
        for row in rows
        if row["spect"].strip()
    }

    # Make sure every constellation is recognized.
    unknown = abbreviations - CONSTELLATIONS.keys()

    if unknown:
        raise ValueError(f"Unknown constellations: {unknown}")

    imported_stars = 0
    skipped_stars = 0

    print("Connecting to PostgreSQL...")

    with psycopg.connect(
        host="localhost",
        port=5432,
        dbname="astronomy_db",
        user="postgres",
        password=password
    ) as connection:

        with connection.cursor() as cursor:

            # Prevent accidental duplicate star imports.
            cursor.execute("SELECT COUNT(*) FROM Star")
            existing_stars = cursor.fetchone()[0]

            if existing_stars > 0:
                raise RuntimeError(
                    f"Star already contains {existing_stars:,} records. "
                    "Import cancelled to prevent duplicates."
                )

            print("Importing constellations...")

            cursor.executemany(
                """
                INSERT INTO Constellation (abbreviation, name)
                VALUES (%s, %s)
                ON CONFLICT (abbreviation) DO NOTHING
                """,
                [
                    (abbr, CONSTELLATIONS[abbr])
                    for abbr in sorted(abbreviations)
                ]
            )

            print("Importing spectral classifications...")

            cursor.executemany(
                """
                INSERT INTO SpectralClass (class_code)
                VALUES (%s)
                ON CONFLICT (class_code) DO NOTHING
                """,
                [(code,) for code in sorted(spectral_classes)]
            )

            print("Importing stars...")

            with cursor.copy(
                """
                COPY Star (
                    hyg_id,
                    name,
                    right_ascension,
                    declination,
                    apparent_magnitude,
                    absolute_magnitude,
                    distance,
                    constellation_abbreviation,
                    class_code
                ) FROM STDIN
                """
            ) as copy:

                for row in rows:

                    hyg_id = int(row["id"])

                    # Skip the Sun because it has no HYG constellation.
                    if hyg_id == 0:
                        skipped_stars += 1
                        continue

                    ra_degrees = float(row["ra"]) * 15

                    name = row["proper"].strip() or None
                    constellation = row["con"].strip()
                    spectral_class = row["spect"].strip() or None

                    copy.write_row((
                        hyg_id,
                        name,
                        ra_degrees,
                        float(row["dec"]),
                        optional_float(row["mag"]),
                        optional_float(row["absmag"]),
                        optional_float(row["dist"]),
                        constellation,
                        spectral_class
                    ))

                    imported_stars += 1

    print("\nImport completed successfully!")
    print("--------------------------------")
    print(f"CSV records: {len(rows):,}")
    print(f"Constellations: {len(abbreviations):,}")
    print(f"Spectral classifications: {len(spectral_classes):,}")
    print(f"Stars imported: {imported_stars:,}")
    print(f"Stars skipped: {skipped_stars:,}")


if __name__ == "__main__":
    main()

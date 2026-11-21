from sqlalchemy import text

from app.databases import stars_engine


# Altitudes and telescope apertures are in meters.
# Some site elevations are approximate published reference values.

OBSERVATORIES = [
    {
        "name": "Mauna Kea Observatories",
        "country": "United States",
        "altitude": 4123.0,
    },
    {
        "name": "Paranal Observatory",
        "country": "Chile",
        "altitude": 2635.0,
    },
    {
        "name": "Palomar Observatory",
        "country": "United States",
        "altitude": 1900.0,
    },
    {
        "name": "Green Bank Observatory",
        "country": "United States",
        "altitude": None,
    },
    {
        "name": "McDonald Observatory",
        "country": "United States",
        "altitude": 2072.0,
    },
    {
        "name": "Roque de los Muchachos Observatory",
        "country": "Spain",
        "altitude": 2350.0,
    },
    {
        "name": "Kitt Peak National Observatory",
        "country": "United States",
        "altitude": 2100.0,
    },
]


# Observatory name, telescope name, aperture in meters, type.
TELESCOPES = [
    # Mauna Kea
    ("Mauna Kea Observatories", "Keck I", 10.0, "Optical/infrared"),
    ("Mauna Kea Observatories", "Keck II", 10.0, "Optical/infrared"),
    ("Mauna Kea Observatories", "Subaru Telescope", 8.2, "Optical/infrared"),
    ("Mauna Kea Observatories", "Gemini North", 8.0, "Optical/infrared"),
    ("Mauna Kea Observatories", "Canada-France-Hawaii Telescope", 3.6, "Optical/infrared"),

    # Paranal
    ("Paranal Observatory", "VLT Unit Telescope 1 (Antu)", 8.2, "Optical/infrared"),
    ("Paranal Observatory", "VLT Unit Telescope 2 (Kueyen)", 8.2, "Optical/infrared"),
    ("Paranal Observatory", "VLT Unit Telescope 3 (Melipal)", 8.2, "Optical/infrared"),
    ("Paranal Observatory", "VLT Unit Telescope 4 (Yepun)", 8.2, "Optical/infrared"),
    ("Paranal Observatory", "VISTA", 4.1, "Infrared"),

    # Palomar
    ("Palomar Observatory", "Hale Telescope", 5.0, "Optical"),
    ("Palomar Observatory", "Samuel Oschin Telescope", 1.2, "Optical"),

    # Green Bank
    ("Green Bank Observatory", "Green Bank Telescope", 100.0, "Radio"),

    # McDonald
    ("McDonald Observatory", "Hobby-Eberly Telescope", 9.2, "Optical"),
    ("McDonald Observatory", "Harlan J. Smith Telescope", 2.7, "Optical"),
    ("McDonald Observatory", "Otto Struve Telescope", 2.1, "Optical"),

    # Roque de los Muchachos
    ("Roque de los Muchachos Observatory", "Gran Telescopio Canarias", 10.4, "Optical/infrared"),
    ("Roque de los Muchachos Observatory", "William Herschel Telescope", 4.2, "Optical/infrared"),
    ("Roque de los Muchachos Observatory", "Telescopio Nazionale Galileo", 3.58, "Optical/infrared"),

    # Kitt Peak
    ("Kitt Peak National Observatory", "Mayall Telescope", 4.0, "Optical/infrared"),
    ("Kitt Peak National Observatory", "WIYN Telescope", 3.5, "Optical"),
    ("Kitt Peak National Observatory", "Bok Telescope", 2.3, "Optical"),
]


def import_observatories(conn):
    """Insert or update observatory reference records."""

    observatory_ids = {}
    created = 0
    updated = 0

    for observatory in OBSERVATORIES:
        existing_id = conn.execute(
            text("""
                SELECT observatory_id
                FROM observatory
                WHERE name = :name
            """),
            {"name": observatory["name"]},
        ).scalar_one_or_none()

        if existing_id is None:
            result = conn.execute(
                text("""
                    INSERT INTO observatory (name, country, altitude)
                    VALUES (:name, :country, :altitude)
                    RETURNING observatory_id
                """),
                observatory,
            )

            observatory_id = result.scalar_one()
            created += 1

        else:
            observatory_id = existing_id

            conn.execute(
                text("""
                    UPDATE observatory
                    SET country = :country,
                        altitude = COALESCE(:altitude, altitude)
                    WHERE observatory_id = :observatory_id
                """),
                {
                    **observatory,
                    "observatory_id": observatory_id,
                },
            )

            updated += 1

        observatory_ids[observatory["name"]] = observatory_id

    print(f"Observatories created: {created}")
    print(f"Observatories updated: {updated}")

    return observatory_ids


def import_telescopes(conn, observatory_ids):
    """Insert or update telescope records."""

    created = 0
    updated = 0

    for observatory_name, name, aperture, telescope_type in TELESCOPES:
        observatory_id = observatory_ids[observatory_name]

        existing_id = conn.execute(
            text("""
                SELECT telescope_id
                FROM telescope
                WHERE observatory_id = :observatory_id
                  AND name = :name
            """),
            {
                "observatory_id": observatory_id,
                "name": name,
            },
        ).scalar_one_or_none()

        parameters = {
            "observatory_id": observatory_id,
            "name": name,
            "aperture": aperture,
            "type": telescope_type,
        }

        if existing_id is None:
            conn.execute(
                text("""
                    INSERT INTO telescope
                        (observatory_id, name, aperture, "type")
                    VALUES
                        (:observatory_id, :name, :aperture, :type)
                """),
                parameters,
            )

            created += 1

        else:
            conn.execute(
                text("""
                    UPDATE telescope
                    SET aperture = :aperture,
                        "type" = :type
                    WHERE telescope_id = :telescope_id
                """),
                {
                    **parameters,
                    "telescope_id": existing_id,
                },
            )

            updated += 1

    print(f"Telescopes created: {created}")
    print(f"Telescopes updated: {updated}")


def main():
    print("Importing observatory and telescope reference data...")

    with stars_engine.begin() as conn:
        observatory_ids = import_observatories(conn)
        import_telescopes(conn, observatory_ids)

    print("Import completed successfully.")


if __name__ == "__main__":
    main()
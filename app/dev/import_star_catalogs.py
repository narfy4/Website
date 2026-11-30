import pandas as pd
from sqlalchemy import text

from app.databases import stars_engine


CSV_PATH = "datasets/stars/hygdata_v41.csv"

# Source CSV column -> database catalog name
CATALOGS = {
    "id": "HYG",
    "hip": "Hipparcos",
    "hd": "Henry Draper",
    "hr": "Harvard Revised",
    "gl": "Gliese",
    "bayer": "Bayer",
    "flam": "Flamsteed",
}


def format_number(value):
    """Convert numeric identifiers to integer strings; preserve text identifiers."""
    if pd.isna(value):
        return None

    try:
        return str(int(value))
    except (ValueError, TypeError):
        return str(value).strip()

def build_designation(row, source_column):
    """Build the designation stored in starcatalog."""

    value = row[source_column]

    if pd.isna(value):
        return None

    if source_column in ("id", "hip", "hd", "hr", "gl"):
        return format_number(value)

    constellation = row["con"]

    if pd.isna(constellation):
        return None

    constellation = str(constellation).strip()

    if source_column == "bayer":
        return f"{str(value).strip()} {constellation}"

    if source_column == "flam":
        return f"{format_number(value)} {constellation}"

    return None

def import_catalogs(conn, df, star_ids):
    """Create catalog records and import unique star designations."""

    existing_catalogs = dict(
        conn.execute(
            text("SELECT name, catalog_id FROM catalog")
        ).fetchall()
    )

    for catalog_name in CATALOGS.values():
        if catalog_name not in existing_catalogs:
            result = conn.execute(
                text("""
                    INSERT INTO catalog (name)
                    VALUES (:name)
                    RETURNING catalog_id
                """),
                {"name": catalog_name},
            )

            existing_catalogs[catalog_name] = result.scalar_one()

    total_inserted = 0

    for source_column, catalog_name in CATALOGS.items():
        catalog_id = existing_catalogs[catalog_name]

        records = []

        for _, row in df.iterrows():
            designation = build_designation(row, source_column)

            if designation is None:
                continue

            hyg_id = int(row["id"])

            if hyg_id not in star_ids:
                continue

            records.append({
                "star_id": star_ids[hyg_id],
                "catalog_id": catalog_id,
                "designation": designation,
            })

        designations = pd.DataFrame(records)

        if designations.empty:
            print(f"{catalog_name}: no matching records")
            continue

        # Exclude every occurrence of an ambiguous designation.
        ambiguous = designations["designation"].duplicated(
            keep=False
        )

        ambiguous_count = int(ambiguous.sum())

        designations = designations.loc[~ambiguous]

        insert_records = designations.to_dict("records")

        if insert_records:
            conn.execute(
                text("""
                    INSERT INTO starcatalog
                        (star_id, catalog_id, designation)
                    VALUES
                        (:star_id, :catalog_id, :designation)
                    ON CONFLICT DO NOTHING
                """),
                insert_records,
            )

        total_inserted += len(insert_records)

        print(
            f"{catalog_name}: "
            f"{len(insert_records)} unique designations prepared; "
            f"{ambiguous_count} ambiguous rows excluded"
        )

    print(f"Total catalog designations prepared: {total_inserted}")

def import_star_systems(conn, df, star_ids):
    """Create multiple-star systems and associate their component stars."""

    multiple_components = df[df["comp"] > 1]

    primary_ids = sorted(
        multiple_components["comp_primary"].dropna().unique()
    )

    existing_systems = dict(
        conn.execute(
            text("""
                SELECT name, system_id
                FROM starsystem
                WHERE name IS NOT NULL
            """)
        ).fetchall()
    )

    systems_created = 0
    stars_assigned = 0
    systems_skipped = 0

    for primary_id in primary_ids:
        primary_id = int(primary_id)

        # Include the primary star and all its components.
        group = df[df["comp_primary"] == primary_id]

        system_names = (
            multiple_components.loc[
                multiple_components["comp_primary"] == primary_id,
                "base"
            ]
            .dropna()
            .astype(str)
            .unique()
        )

        if len(system_names) == 0:
            systems_skipped += 1
            continue

        system_name = system_names[0]

        # Find the existing database stars for this system.
        member_ids = {
            star_ids[int(hyg_id)]
            for hyg_id in group["id"]
            if int(hyg_id) in star_ids
        }

        # Do not create systems with fewer than two database stars.
        # A system may have only one cataloged component.
        if len(member_ids) < 1:
            systems_skipped += 1
            continue

        if system_name in existing_systems:
            system_id = existing_systems[system_name]
        else:
            result = conn.execute(
                text("""
                    INSERT INTO starsystem (name)
                    VALUES (:name)
                    RETURNING system_id
                """),
                {"name": system_name},
            )

            system_id = result.scalar_one()
            existing_systems[system_name] = system_id
            systems_created += 1

        updates = [
            {
                "star_id": star_id,
                "system_id": system_id,
            }
            for star_id in member_ids
        ]

        result = conn.execute(
            text("""
                UPDATE star
                SET system_id = :system_id
                WHERE star_id = :star_id
                  AND system_id IS NULL
            """),
            updates,
        )

        stars_assigned += result.rowcount

    print(f"Multiple-star systems created: {systems_created}")
    print(f"Stars assigned to systems: {stars_assigned}")
    print(f"Systems skipped: {systems_skipped}")

def main():
    print("Reading HYG catalog data...")

    df = pd.read_csv(
        CSV_PATH,
        usecols=[
            "id",
            "hip",
            "hd",
            "hr",
            "gl",
            "bayer",
            "flam",
            "con",
            "comp",
            "comp_primary",
            "base",
        ],
    )

    print(f"CSV records loaded: {len(df)}")

    with stars_engine.begin() as conn:
        database_stars = conn.execute(
            text("""
                SELECT star_id, hyg_id
                FROM star
                WHERE hyg_id IS NOT NULL
            """)
        ).fetchall()

        star_ids = {
            int(hyg_id): int(star_id)
            for star_id, hyg_id in database_stars
        }

        print(f"Existing database stars matched: {len(star_ids)}")

        import_catalogs(conn, df, star_ids)
        import_star_systems(conn, df, star_ids)

    print("Import completed successfully.")

if __name__ == "__main__":
    main()
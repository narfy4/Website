from sqlalchemy import select, func, String, cast
from sqlalchemy.orm import Session

from app.astronomy_details import get_detail_url, get_record_label
from app.databases import stars_engine, stars_tables


def get_stars_records(
    model,
    search_query,
    search_column,
    order_by1,
    sort_direction1,
    order_by2,
    sort_direction2,
    page,
    per_page
):
    with Session(stars_engine) as session:

        stmt = select(model)

        if search_query:
            column = getattr(model, search_column)
            stmt = stmt.where(
                cast(column, String).ilike(f'%{search_query}%')
            )

        sort_column1 = getattr(model, order_by1)
        sort_column2 = getattr(model, order_by2)

        if sort_direction1 == 'desc':
            stmt = stmt.order_by(sort_column1.desc())
        else:
            stmt = stmt.order_by(sort_column1.asc())

        if sort_direction2 == 'desc':
            stmt = stmt.order_by(sort_column2.desc())
        else:
            stmt = stmt.order_by(sort_column2.asc())

        count_stmt = select(func.count()).select_from(model)

        if search_query:
            column = getattr(model, search_column)
            count_stmt = count_stmt.where(
                cast(column, String).ilike(f'%{search_query}%')
            )

        total_records = session.scalar(count_stmt)
        total_pages = max(1, (total_records + per_page - 1) // per_page)

        page = min(page, total_pages)
        offset = (page - 1) * per_page

        stmt = stmt.limit(per_page).offset(offset)

        records = session.scalars(stmt).all()

        return total_records, total_pages, page, records


def get_stars_display_records(table_name, records):
    """
    Build display-ready dictionaries for the normal astronomy browser.

    Converts foreign keys into readable names and formats measurements.
    The original ORM records remain unchanged for Nerd Mode.
    """

    def format_number(value, decimals=2, suffix=''):
        if value is None:
            return 'Unknown'

        return f'{value:,.{decimals}f}{suffix}'

    display_records = []

    with Session(stars_engine) as session:

        constellation_names = {}
        spectral_class_details = {}
        star_system_names = {}
        star_names = {}
        telescope_names = {}
        observatory_names = {}

        if table_name == 'star':

            constellation_names = {
                abbreviation: name
                for abbreviation, name in session.query(
                    stars_tables.constellation.abbreviation,
                    stars_tables.constellation.name
                ).all()
            }

            spectral_class_details = {
                class_code: (
                    f'{class_code} — {typical_color}, '
                    f'{temperature_range}'
                )
                for class_code, temperature_range, typical_color
                in session.query(
                    stars_tables.spectralclass.class_code,
                    stars_tables.spectralclass.temperature_range,
                    stars_tables.spectralclass.typical_color
                ).all()
            }

            star_system_names = {
                system_id: name
                for system_id, name in session.query(
                    stars_tables.starsystem.system_id,
                    stars_tables.starsystem.name
                ).all()
            }

        elif table_name == 'planet':

            page_star_ids = {
                record.star_id
                for record in records
                if record.star_id is not None
            }

            if page_star_ids:
                star_names = {
                    star_id: name
                    for star_id, name in session.query(
                        stars_tables.star.star_id,
                        stars_tables.star.name
                    ).filter(
                        stars_tables.star.star_id.in_(page_star_ids)
                    ).all()
                }

        elif table_name == 'observation':

            page_telescope_ids = {
                record.telescope_id
                for record in records
                if record.telescope_id is not None
            }

            if page_telescope_ids:
                telescope_names = {
                    telescope_id: name
                    for telescope_id, name in session.query(
                        stars_tables.telescope.telescope_id,
                        stars_tables.telescope.name
                    ).filter(
                        stars_tables.telescope.telescope_id.in_(
                            page_telescope_ids
                        )
                    ).all()
                }

        elif table_name == 'telescope':

            page_observatory_ids = {
                record.observatory_id
                for record in records
                if record.observatory_id is not None
            }

            if page_observatory_ids:
                observatory_names = {
                    observatory_id: name
                    for observatory_id, name in session.query(
                        stars_tables.observatory.observatory_id,
                        stars_tables.observatory.name
                    ).filter(
                        stars_tables.observatory.observatory_id.in_(
                            page_observatory_ids
                        )
                    ).all()
                }

        for record in records:

            row = {
                column.name: getattr(record, column.name)
                for column in record.__table__.columns
            }

            # URL for this record's own detail page.
            row['_detail_url'] = get_detail_url(
                table_name,
                record
            )

            # Identify the column that should link to this record.
            label_fields = (
                'name',
                'designation',
                'planet_letter',
                'abbreviation',
                'class_code',
                'model_name',
                'file_path',
                'observation_date'
            )

            row['_label_column'] = next(
                (
                    field for field in label_fields
                    if getattr(record, field, None) is not None
                    and str(getattr(record, field)).strip()
                ),
                list(record.__table__.primary_key.columns)[0].name
            )

            # Store links for foreign-key columns.
            row['_column_urls'] = {}

            for column in record.__table__.columns:

                if not column.foreign_keys:
                    continue

                value = getattr(record, column.name)

                if value is None:
                    continue

                foreign_key = next(iter(column.foreign_keys))
                target_table = foreign_key.column.table.name
                target_column = foreign_key.column.name

                target_model = getattr(
                    stars_tables,
                    target_table,
                    None
                )

                if target_model is None:
                    continue

                target_record = (
                    session.query(target_model)
                    .filter(
                        getattr(target_model, target_column) == value
                    )
                    .first()
                )

                if target_record is None:
                    continue

                target_url = get_detail_url(
                    target_table,
                    target_record
                )

                if target_url:
                    row['_column_urls'][column.name] = target_url

                    # Use the readable record name instead of its ID.
                    row[column.name] = get_record_label(target_record)

            if table_name == 'star':

                abbreviation = row.get('constellation_abbreviation')
                class_code = row.get('class_code')
                system_id = row.get('system_id')

                # Replace database codes with readable descriptions.
                row['constellation_abbreviation'] = (
                    constellation_names.get(abbreviation, abbreviation)
                    if abbreviation else 'Unknown'
                )

                row['class_code'] = (
                    spectral_class_details.get(class_code, class_code)
                    if class_code else 'Unknown'
                )

                row['system_id'] = (
                    star_system_names.get(system_id, 'Not assigned')
                    if system_id is not None else 'Not assigned'
                )

                # Format stellar measurements.
                row['right_ascension'] = format_number(
                    row.get('right_ascension'), 6, '°'
                )

                row['declination'] = format_number(
                    row.get('declination'), 6, '°'
                )

                row['apparent_magnitude'] = format_number(
                    row.get('apparent_magnitude'), 2
                )

                row['absolute_magnitude'] = format_number(
                    row.get('absolute_magnitude'), 2
                )

                row['distance'] = format_number(
                    row.get('distance'), 2, ' pc'
                )

                row['temperature'] = format_number(
                    row.get('temperature'), 0, ' K'
                )

            elif table_name == 'planet':

                star_id = row.get('star_id')

                # Preserve the actual ID for the detail-page link.
                row['related_star_id'] = star_id

                # Display the host star's name instead of its ID.
                row['star_id'] = (
                    star_names.get(star_id, f'Star #{star_id}')
                    if star_id is not None else 'Unknown'
                )

                row['mass'] = format_number(
                    row.get('mass'), 4, ' Jupiter masses'
                )

                row['orbital_period'] = format_number(
                    row.get('orbital_period'), 3, ' days'
                )

            elif table_name == 'observation':

                telescope_id = row.get('telescope_id')

                row['telescope_id'] = (
                    telescope_names.get(
                        telescope_id,
                        f'Telescope #{telescope_id}'
                    )
                    if telescope_id is not None else 'Unknown'
                )

                row['measured_magnitude'] = format_number(
                    row.get('measured_magnitude'), 2
                )

            elif table_name == 'telescope':

                observatory_id = row.get('observatory_id')

                row['observatory_id'] = (
                    observatory_names.get(
                        observatory_id,
                        f'Observatory #{observatory_id}'
                    )
                    if observatory_id is not None else 'Unknown'
                )

                row['aperture'] = format_number(
                    row.get('aperture'), 2
                )

            display_records.append(row)

    return display_records
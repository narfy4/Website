
from flask import url_for


TABLE_LABELS = {
    'star': 'Stars',
    'starsystem': 'Star Systems',
    'constellation': 'Constellations',
    'spectralclass': 'Spectral Classes',
    'planet': 'Planets',
    'catalog': 'Catalogs',
    'starcatalog': 'Star Catalog Entries',
    'observatory': 'Observatories',
    'telescope': 'Telescopes',
    'observation': 'Observations',
    'observationstar': 'Observation Star Entries',
    'image': 'Images',
    'identificationresult': 'Identification Results',
    'mlmodelversion': 'ML Model Versions'
}


def get_record_label(record):
    """Return a human-readable label for a database record."""

    for field in (
        'name',
        'designation',
        'planet_letter',
        'abbreviation',
        'class_code',
        'model_name',
        'file_path',
        'observation_date'
    ):
        value = getattr(record, field, None)

        if value is not None and str(value).strip():
            if field == 'planet_letter':
                return f'Planet {value}'

            if field == 'file_path':
                return str(value).split('/')[-1]

            return str(value)

    primary_keys = list(record.__table__.primary_key.columns)

    if primary_keys:
        values = [
            str(getattr(record, column.name))
            for column in primary_keys
        ]
        return ' / '.join(values)

    return 'Database Record'


def get_detail_url(table_name, record):
    """Build the correct detail URL for a database record."""

    primary_keys = list(record.__table__.primary_key.columns)

    if not primary_keys:
        return None

    key_values = [
        str(getattr(record, column.name))
        for column in primary_keys
    ]

    record_id = ','.join(key_values)

    if table_name == 'star':
        return url_for(
            'starDetailPage',
            star_id=record.star_id
        )

    if table_name not in TABLE_LABELS:
        return None

    return url_for(
        'astronomyDetailPage',
        table_name=table_name,
        record_id=record_id
    )


def format_detail_value(value):
    """Format values for display in detail pages."""

    if value is None:
        return 'Unknown'

    if hasattr(value, 'isoformat'):
        return value.isoformat(sep=' ')

    return str(value)


def build_detail_context(session, table_name, record, stars_tables):
    """Build fields and relationships for a generic detail page."""

    model = getattr(stars_tables, table_name)
    table = model.__table__

    fields = []
    related_sections = {}

    # --------------------------------------------------
    # DIRECT REFERENCES
    # Find records referenced by this record's foreign
    # keys and turn those values into clickable links.
    # --------------------------------------------------

    for column in table.columns:

        value = getattr(record, column.name)

        field = {
            'name': column.name.replace('_', ' ').title(),
            'value': format_detail_value(value),
            'url': None
        }

        if column.foreign_keys and value is not None:

            foreign_key = next(iter(column.foreign_keys))
            target_table_name = foreign_key.column.table.name

            target_model = getattr(
                stars_tables,
                target_table_name,
                None
            )

            if target_model is not None:

                target_column = foreign_key.column.name

                target_record = (
                    session.query(target_model)
                    .filter(
                        getattr(target_model, target_column) == value
                    )
                    .first()
                )

                if target_record is not None:

                    field['value'] = get_record_label(target_record)

                    field['url'] = get_detail_url(
                        target_table_name,
                        target_record
                    )

        fields.append(field)

    # --------------------------------------------------
    # REVERSE REFERENCES
    # Find other tables containing foreign keys that
    # point to this record.
    # --------------------------------------------------

    primary_keys = list(table.primary_key.columns)

    for primary_key in primary_keys:

        primary_value = getattr(record, primary_key.name)

        for source_name in stars_tables.keys():

            source_model = getattr(stars_tables, source_name)
            source_table = source_model.__table__

            for source_column in source_table.columns:

                for foreign_key in source_column.foreign_keys:

                    if (
                        foreign_key.column.table.name
                        != table.name
                        or foreign_key.column.name
                        != primary_key.name
                    ):
                        continue

                    related_records = (
                        session.query(source_model)
                        .filter(
                            getattr(source_model, source_column.name)
                            == primary_value
                        )
                        .limit(100)
                        .all()
                    )

                    if not related_records:
                        continue

                    section_label = TABLE_LABELS.get(
                        source_name,
                        source_name.replace('_', ' ').title()
                    )

                    section = related_sections.setdefault(
                        section_label,
                        {
                            'table_name': source_name,
                            'records': []
                        }
                    )

                    for related_record in related_records:

                        related_item = {
                            'label': get_record_label(related_record),
                            'url': get_detail_url(
                                source_name,
                                related_record
                            ),
                            'references': []
                        }

                        # Also show the other records connected
                        # through this related record's foreign keys.
                        for related_column in source_table.columns:

                            if not related_column.foreign_keys:
                                continue

                            related_value = getattr(
                                related_record,
                                related_column.name
                            )

                            if related_value is None:
                                continue

                            related_fk = next(
                                iter(related_column.foreign_keys)
                            )

                            target_name = related_fk.column.table.name
                            target_model = getattr(
                                stars_tables,
                                target_name,
                                None
                            )

                            if target_model is None:
                                continue

                            target_record = (
                                session.query(target_model)
                                .filter(
                                    getattr(
                                        target_model,
                                        related_fk.column.name
                                    ) == related_value
                                )
                                .first()
                            )

                            if target_record is None:
                                continue

                            target_url = get_detail_url(
                                target_name,
                                target_record
                            )

                            if target_url:
                                related_item['references'].append({
                                    'label': get_record_label(target_record),
                                    'url': target_url
                                })

                        section['records'].append(related_item)

                    # Avoid duplicate sections when a table has
                    # multiple foreign keys to the same record.
                    break

    return {
        'fields': fields,
        'related_sections': related_sections
    }
from sqlalchemy import select, func, String, Integer, Date, DateTime, cast
from sqlalchemy.orm import Session
from app.databases import stars_engine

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

        # INSPECTION PRINTS FOR DEVELOPMENT: REMOVE LATER
        print(f'model: {model}')
        print(f'search_query: {search_query}')
        print(f'search_column: {search_column}')
        print(f'order_by1: {order_by1}')
        print(f'sort_direction1: {sort_direction1}')
        print(f'order_by2: {order_by2}')
        print(f'sort_direction2: {sort_direction2}')
        print(f'page: {page}')
        print(f'per_page: {per_page}')
        
        # stmt =
        # SELECT *
        # FROM model
        stmt = select(model)

        # stmt =
        # SELECT *
        # FROM model
        # WHERE CAST(model.search_column AS VARCHAR) ILIKE ('%{search_query}%')
        if search_query:
            column = getattr(model, search_column)
            stmt = stmt.where(
                cast(column, String).ilike(f'%{search_query}%')
            )

        sort_column1 = getattr(model, order_by1)
        sort_column2 = getattr(model, order_by2)

        # stmt =
        # SELECT *
        # FROM model
        # WHERE CAST(model.search_column AS VARCHAR) ILIKE ('%{search_query}%')
        # ORDER BY sort_column1 sort_direction1, sort_column2 sort_direction2
        if sort_direction1 == 'desc':
            stmt = stmt.order_by(sort_column1.desc())
        else:
            stmt = stmt.order_by(sort_column1.asc())

        if sort_direction2 == 'desc':
            stmt = stmt.order_by(sort_column2.desc())
        else:
            stmt = stmt.order_by(sort_column2.asc())

        # count_stmt =
        # SELECT COUNT(*)
        # FROM model
        count_stmt = select(func.count()).select_from(model)

        # count_stmt =
        # SELECT COUNT(*)
        # FROM model
        # WHERE CAST(model.search_column AS VARCHAR) ILIKE ('%{search_query}%')
        if search_query:
            column = getattr(model, search_column)
            count_stmt = count_stmt.where(
                cast(column, String).ilike(f'%{search_query}%')
            )

        # calculations for pagination
        total_records = session.scalar(count_stmt)
        total_pages = max(1, (total_records + per_page - 1) // per_page)
        page = min(page, total_pages)
        offset = (page - 1) * per_page
        stmt = stmt.limit(per_page).offset(offset)

        # retrieve all records for current page
        records = session.scalars(stmt).all()

        # return data to put to HTML
        return total_records, total_pages, page, records
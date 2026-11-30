from app import app, db
from flask import render_template, redirect, url_for, flash, request, send_from_directory, jsonify
from app.models import User
from app.forms import RegisterForm, LoginForm
from app.f1_queries import get_f1_records
from app.stars_queries import get_stars_records, get_stars_display_records
from flask_login import login_user, login_required
from time import sleep
from pathlib import Path

@app.route('/test')
def testPage():
    return render_template('test.html')

@app.route('/')
@app.route('/index')
@app.route('/home')
def index():
    return render_template('index.html')

@app.route('/register', methods=['GET', 'POST'])
def registerPage():

    # create resgistration form
    form = RegisterForm()

    # on form submission:
    if form.validate_on_submit():

        # new User record
        user_to_create = User(username=form.username.data, 
                              email_address=form.email_address.data, 
                              password=form.password1.data)

        # record insertion and db commit
        db.session.add(user_to_create)
        db.session.commit()

        #  success message
        flash(f'Successfully registered!', category='success')

        return redirect(url_for('starsPage'))

    # registration error handling
    if form.errors != {}:
        for err in form.errors.values():
            flash(f'ERROR REGISTERING USER: {err}', category='danger')

    # registration page displayed
    return render_template('register.html', form=form)

@app.route('/login', methods=['GET', 'POST'])
def loginPage():

    # create login form
    form = LoginForm()

    # on form submission:
    if form.validate_on_submit():

        # find first user object with mathcing username in db
        attempted_user = User.query.filter_by(username=form.username.data).first()

        # if we find one and the provided pasword's hash mathces our stored hash:
        if attempted_user and attempted_user.check_password(attempted_password=form.password.data):

            # log the user in, display success message, redirect
            login_user(attempted_user)
            flash(f'Successfully logged in as: {attempted_user.username}', category='success')
            return redirect(url_for('starsPage'))

        # no user/password match found
        else:
            flash(f'ERROR SIGNING IN USER: USERNAME/PASSWORD DO NOT MATCH', category='danger')

    # login page displayed
    return render_template('login.html', form=form)

@app.route('/f1', methods=['GET'])
def f1Page():

    # column.name -> Beatufied Text
    table_names = {
    'circuits' : 'Circuits',
    'constructorresults': 'Constructor Results',
    'constructorstandings': 'Constructor Standings',
    'constructors': 'Constructors',
    'driverstandings': 'Driver Standings',
    'drivers': 'Drivers',
    'laptimes': 'Lap Times',
    'pitstops': 'Pit Stops',
    'qualifying': 'Qualifying',
    'races': 'Races',
    'results': 'Results',
    'seasons': 'Seasons',
    'status': 'Status',
    'sprintresults': 'Sprint Results'
    }

    # Map for columns to display for each table
    pretty_display_columns = {
    'status': {
        'status': 'Status'
    },

    'constructors': {
        'name': 'Constructor',
        'nationality': 'Nationality'
    },

    'drivers': {
        'number': 'Number',
        'code': 'Code',
        'forename': 'First Name',
        'surname': 'Last Name',
        'dob': 'Date of Birth',
        'nationality': 'Nationality'
    },

    'circuits': {
        'name': 'Circuit',
        'location': 'Location',
        'country': 'Country'
    },

    'seasons': {
        'year': 'Season'
    },

    'races': {
        'year': 'Season',
        'round': 'Round',
        'name': 'Grand Prix',
        'date': 'Date',
        'time': 'Start Time'
    },

    'pitstops': {
        'stop': 'Stop',
        'lap': 'Lap',
        'time': 'Time',
        'duration': 'Duration'
    },

    'laptimes': {
        'lap': 'Lap',
        'position': 'Position',
        'time': 'Lap Time'
    },

    'driverstandings': {
        'position': 'Position',
        'driverId': 'Driver ID',
        'points': 'Points',
        'wins': 'Wins'
    },

    'constructorstandings': {
        'position': 'Position',
        'constructorId': 'Constructor ID',
        'points': 'Points',
        'wins': 'Wins'
    },

    'constructorresults': {
        'points': 'Points',
        'status': 'Status'
    },

    'qualifying': {
        'number': 'Number',
        'position': 'Position',
        'q1': 'Q1',
        'q2': 'Q2',
        'q3': 'Q3'
    },

    'sprintresults': {
        'number': 'Number',
        'grid': 'Starting Grid',
        'position': 'Position',
        'points': 'Points',
        'laps': 'Laps',
        'time': 'Race Time',
        'fastestLapTime': 'Fastest Lap'
    },

    'results': {
        'number': 'Number',
        'grid': 'Starting Grid',
        'position': 'Position',
        'points': 'Points',
        'laps': 'Laps',
        'time': 'Race Time',
        'fastestLapTime': 'Fastest Lap',
        'rank': 'Fastest Lap Rank'
    }
}

    pretty_all_columns = {
    'status': {
        'statusId': 'Status ID',
        'status': 'Status'
    },

    'constructors': {
        'constructorId': 'Constructor ID',
        'constructorRef': 'Constructor Ref.',
        'name': 'Constructor',
        'nationality': 'Nationality',
        'url': 'URL'
    },

    'drivers': {
        'driverId': 'Driver ID',
        'driverRef': 'Driver Ref.',
        'number': 'Number',
        'code': 'Code',
        'forename': 'First Name',
        'surname': 'Last Name',
        'dob': 'Date of Birth',
        'nationality': 'Nationality',
        'url': 'URL'
    },

    'circuits': {
        'circuitId': 'Circuit ID',
        'circuitRef': 'Circuit Ref.',
        'name': 'Circuit',
        'location': 'Location',
        'country': 'Country',
        'lat': 'Latitude',
        'lng': 'Longitude',
        'alt': 'Altitude',
        'url': 'URL'
    },

    'seasons': {
        'year': 'Season',
        'url': 'URL'
    },

    'races': {
        'raceId': 'Race ID',
        'year': 'Season',
        'round': 'Round',
        'circuitId': 'Circuit ID',
        'name': 'Grand Prix',
        'date': 'Date',
        'time': 'Start Time',
        'url': 'URL',
        'fp1_date': 'FP1 Date',
        'fp1_time': 'FP1 Time',
        'fp2_date': 'FP2 Date',
        'fp2_time': 'FP2 Time',
        'fp3_date': 'FP3 Date',
        'fp3_time': 'FP3 Time',
        'quali_date': 'Qualifying Date',
        'quali_time': 'Qualifying Time',
        'sprint_date': 'Sprint Date',
        'sprint_time': 'Sprint Time'
    },

    'pitstops': {
        'raceId': 'Race ID',
        'driverId': 'Driver ID',
        'stop': 'Stop',
        'lap': 'Lap',
        'time': 'Time',
        'duration': 'Duration',
        'milliseconds': 'Milliseconds'
    },

    'laptimes': {
        'raceId': 'Race ID',
        'driverId': 'Driver ID',
        'lap': 'Lap',
        'position': 'Position',
        'time': 'Lap Time',
        'milliseconds': 'Milliseconds'
    },

    'driverstandings': {
        'raceId': 'Race ID',
        'driverId': 'Driver ID',
        'points': 'Points',
        'position': 'Position',
        'positionText': 'Position STR',
        'wins': 'Wins'
    },

    'constructorstandings': {
        'raceId': 'Race ID',
        'constructorId': 'Constructor ID', 
        'points': 'Points',
        'position': 'Position',
        'positionText': 'Position STR',
        'wins': 'Wins'
    },

    'constructorresults': {
        'raceId': 'Race ID',
        'constructorId': 'Constructor ID',
        'points': 'Points',
        'status': 'Status'
    },

    'qualifying': {
        'raceId': 'Race ID',
        'driverId': 'Driver ID',
        'constructorId': 'Constructor ID',
        'number': 'Number',
        'position': 'Position',
        'q1': 'Q1',
        'q2': 'Q2',
        'q3': 'Q3'
    },

    'sprintresults': {
        'raceId': 'Race ID',
        'driverId': 'Driver ID',
        'constructorId': 'Constructor ID',
        'number': 'Number',
        'grid': 'Starting Grid',
        'position': 'Position',
        'positionText': 'Position STR',
        'positionOrder': 'Position Order',
        'points': 'Points',
        'laps': 'Laps',
        'time': 'Sprint Time',
        'milliseconds': 'Milliseconds',
        'fastestLap': 'Fastest Lap',
        'fastestLapTime': 'Fastest Lap Time',
        'fastestLapSpeed': 'Fastest Lap Speed',
        'statusId': 'Status ID'
    },

    'results': {
        'resultId': 'Result ID',
        'raceId': 'Race ID',
        'driverId': 'Driver ID',
        'constructorId': 'Constructor ID',
        'number': 'Number',
        'grid': 'Starting Grid',
        'position': 'Position',
        'positionText': 'Position STR',
        'positionOrder': 'Position Order',
        'points': 'Points',
        'laps': 'Laps',
        'time': 'Race Time',
        'milliseconds': 'Milliseconds',
        'fastestLap': 'Fastest Lap',
        'rank': 'Fastest Lap Rank',
        'fastestLapTime': 'Fastest Lap Time',
        'fastestLapSpeed': 'Fastest Lap Speed',
        'statusId': 'Status ID'
    }
}
    
    from app.databases import f1_tables

    # retrieve search/sort paramteres from GET if any
    selected_table = request.args.get('table', 'drivers')
    search_query = request.args.get('search_query', '')
    sort_direction1 = request.args.get('sort_direction1', 'asc').lower()
    sort_direction2 = request.args.get('sort_direction2', 'asc').lower()
    nerdmode = request.args.get('imnurd', '0') == '1'
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 25, type=int)

    # input validation: safeguard against user potentailly altering URL
    if selected_table not in table_names:
        return f'Expected table_name {list(table_names.keys())}, got {selected_table}', 404

    # selected table is valid as far as the function knows
    table_name = table_names[selected_table]
    model = getattr(f1_tables, selected_table, None)

    # table potentially removed from DB
    if model is None:
        return 'Table not found', 404

    # retrieve list of all columns in the selected table
    display_columns = pretty_display_columns.get(selected_table, {
                                                column.name: column.name
                                                for column in model.__table__.columns
                                                })
    all_columns = pretty_all_columns.get(selected_table, {
                                                    column.name: column.name
                                                    for column in model.__table__.columns
                                                    })

    # extract selected table primary key
    primary_keys = list(model.__table__.primary_key.columns)

    if not primary_keys:
        return 'Selected table does not have a primary key', 500

    primary_key = primary_keys[0]

    # search/sort parameters from GET if any; default to primary_key 
    search_column = request.args.get('search_column', primary_key.name)
    order_by1 = request.args.get('order_by1', primary_key.name)
    order_by2 = request.args.get('order_by2', primary_key.name)

    # input validation: safeguard against user potentailly altering URL
    allowed_columns = all_columns if nerdmode else display_columns
    default_column = next(iter(allowed_columns), primary_key.name)
        
    if search_column not in allowed_columns:
        search_column = default_column

    if order_by1 not in allowed_columns:
            order_by1 = default_column

    if order_by2 not in allowed_columns:
        order_by2 = default_column

    if sort_direction1 not in ('asc', 'desc'):
        sort_direction1 = 'asc' 
        
    if sort_direction2 not in ('asc', 'desc'):
        sort_direction2 = 'asc'
    
    if per_page not in (25, 50, 100):
        per_page = 25

    page = max(1, page)

    # retrieve data to put to HTML
    total_records, total_pages, page, records = get_f1_records(model=model, 
                                                               search_query=search_query, 
                                                               search_column=search_column, 
                                                               order_by1=order_by1, 
                                                               sort_direction1=sort_direction1,
                                                               order_by2=order_by2, 
                                                               sort_direction2=sort_direction2, 
                                                               page=page, 
                                                               per_page=per_page
                                                               )

    # INSPECTION PRINTS FOR DEVELOPMENT: REMOVE LATER
    print('\n\n========= START DEBUG STATEMENTS IN f1Page() ========')


    print('\n========= ALL FIELDS ========\n')

    print(f'selected_table:   {selected_table}')
    print(f'\nCOLUMN NAMES FOR {selected_table.upper()}:\n')
    for k, v in all_columns.items():
        print(f'{k.ljust(20, ".")} {v}')

    print(f'\n{"search_query: ".ljust(25, ".")} "{search_query}"')
    print(f'{"search_column: ".ljust(25, ".")} {search_column}')
    print(f'{"order_by1: ".ljust(25, ".")} {order_by1}')
    print(f'{"sort_direction1:".ljust(25, ".")} {sort_direction1}')
    print(f'{"order_by2: ".ljust(25, ".")} {order_by2}')
    print(f'{"sort_direction2: ".ljust(25, ".")} {sort_direction2}')
    print(f'{"primary_key: ".ljust(25, ".")} {primary_key}\n')

    print(f'{"display_columns.items(): ".ljust(25, ".")} {display_columns.items()}\n')

    print(f'{"all_columns.items(): ".ljust(25, ".")} {all_columns.items()}\n')

    print(f'{"page: ".ljust(25, ".")} {page}')
    print(f'{"per_page: ".ljust(25, ".")} {per_page}')
    print(f'{"total_pages: ".ljust(25, ".")} {total_pages}')
    print(f'{"total_records: ".ljust(25, ".")} {total_records}')
    print(f'{"Nerd Mode?: ".ljust(25, ".")} {nerdmode}')

    print('\n========= END DEBUG STATEMENTS IN f1Page() ========\n')

    # render HTML with given data
    return render_template('f1.html',
                           records=records,
                           all_columns=all_columns,
                           display_columns=display_columns,
                           table_name=table_name,
                           table_names=table_names,
                           selected_table=selected_table,
                           page=page,
                           per_page=per_page,
                           total_pages=total_pages, 
                           total_records=total_records,
                           search_query=search_query,
                           search_column=search_column,
                           order_by1=order_by1,
                           sort_direction1=sort_direction1,
                           order_by2=order_by2,
                           sort_direction2=sort_direction2,
                           imnurd=nerdmode
                        )

@app.route('/upload-star-image')
@login_required
def uploadStarImagePage():
    return render_template('upload-star-image.html')

@app.route('/api/stars/upload', methods=['POST'])
@login_required
def uploadStarImage():
    import uuid
    from pathlib import Path
    from PIL import Image
    from werkzeug.utils import secure_filename
    from sqlalchemy.orm import Session
    from app.databases import stars_engine, stars_tables

    uploaded_file = request.files.get('image')

    if not uploaded_file or not uploaded_file.filename:
        return jsonify({'error': 'Please select an image.'}), 400

    # Validate the file extension
    allowed_extensions = {
        '.png', '.jpg', '.jpeg', '.gif', '.webp',
        '.fits', '.fit'
    }
    extension = Path(uploaded_file.filename).suffix.lower()
    is_fits = extension in {'.fits', '.fit'}

    if extension not in allowed_extensions:
        return jsonify({'error': 'Unsupported image format.'}), 400

    # Read the uploaded file into memory so validation
    # cannot close Flask's original upload stream.
    file_bytes = uploaded_file.read()

    # Validate file size (10 MB maximum)
    file_size = len(file_bytes)

    if file_size == 0 or file_size > 10 * 1024 * 1024:
        return jsonify({
            'error': 'Image must be smaller than 10 MB.'
        }), 400

    # Verify FITS files with Astropy and ordinary images with Pillow.
    try:
        import io

        if is_fits:
            from astropy.io import fits

            with fits.open(
                io.BytesIO(file_bytes),
                memmap=False
            ) as hdul:

                valid_image = any(
                    hdu.data is not None and hdu.data.ndim == 2
                    for hdu in hdul
                )

                if not valid_image:
                    raise ValueError(
                        "No two-dimensional image found in the FITS file."
                    )

        else:
            image = Image.open(io.BytesIO(file_bytes))
            image.verify()

    except Exception as error:
        app.logger.exception(
            "Image validation failed for %s",
            uploaded_file.filename
        )

        response = {
            'error': 'The uploaded file is not a valid supported image.'
        }

        if app.debug:
            response['detail'] = (
                f'{type(error).__name__}: {error}'
            )

        return jsonify(response), 400

    # Validate the selected star
    try:
        star_id = int(request.form.get('star_id', ''))
    except (ValueError, TypeError):
        return jsonify({'error': 'Please select a valid star.'}), 400

    # Read optional image metadata
    def optional_number(field):
        value = request.form.get(field, '').strip()
        return float(value) if value else None

    try:
        center_ra = optional_number('center_ra')
        center_dec = optional_number('center_dec')
        field_of_view = optional_number('field_of_view')
    except ValueError:
        return jsonify({
            'error': 'Image metadata must contain valid numbers.'
        }), 400

    # Ordinary images require manually supplied coordinates and FOV.
    # FITS images can obtain these values from their WCS headers.
    if not is_fits and any(value is None for value in (
        center_ra,
        center_dec,
        field_of_view
    )):
        return jsonify({
            'error': 'Center RA, center declination, and field of view are required.'
        }), 400

    # Validate coordinate ranges
    if center_ra is not None and not 0 <= center_ra < 360:
        return jsonify({'error': 'Right ascension must be at least 0 and less than 360.'}), 400

    if center_dec is not None and not -90 <= center_dec <= 90:
        return jsonify({'error': 'Declination must be between -90 and 90.'}), 400

    if field_of_view is not None and field_of_view <= 0:
        return jsonify({'error': 'Field of view must be greater than 0.'}), 400

    # Create a unique filename
    safe_filename = secure_filename(uploaded_file.filename)
    filename = f'{uuid.uuid4().hex}_{safe_filename}'

    # Store uploads separately from reference images
    upload_directory = Path(app.root_path).parent / 'datasets' / 'uploaded_star_images'
    upload_directory.mkdir(parents=True, exist_ok=True)

    image_path = upload_directory / filename
    relative_path = f'uploaded_star_images/{filename}'


    try:
        with Session(stars_engine) as session:
            star = (
                session.query(stars_tables.star)
                .filter_by(star_id=star_id)
                .first()
            )

            if not star:
                return jsonify({
                    'error': 'Selected star does not exist.'
                }), 404

            # Create the database record without committing it.
            image_record = stars_tables.image(
                file_path=relative_path,
                center_right_ascension=center_ra,
                center_declination=center_dec,
                field_of_view=field_of_view,
                star_id=star_id
            )

            session.add(image_record)
            session.flush()

            # Temporarily save the file for identification.
            image_path.write_bytes(file_bytes)

            try:
                from app.identification import identify_upload

                identification = identify_upload(
                    session,
                    image_record,
                    image_path,
                    center_ra,
                    center_dec,
                    field_of_view
                )

                # Only successfully identified images are retained.
                if identification.get('status') != 'solved':
                    session.rollback()
                    image_path.unlink(missing_ok=True)

                    return jsonify({
                        'error': identification.get(
                            'message',
                            'The image could not be identified.'
                        ),
                        'identification': identification
                    }), 422

            except Exception as error:
                session.rollback()
                image_path.unlink(missing_ok=True)

                app.logger.exception(
                    'Star identification failed.'
                )

                response = {
                    'error': (
                        'The image could not be identified '
                        'and was not uploaded.'
                    )
                }

                if app.debug:
                    response['detail'] = (
                        f'{type(error).__name__}: {error}'
                    )

                return jsonify(response), 500

            return jsonify({
                'message': 'Image uploaded and identified successfully.',
                'image_id': image_record.image_id,
                'file_path': relative_path,
                'identification': identification
            }), 201

    except Exception:
        if image_path.exists():
            image_path.unlink()

        app.logger.exception(
            'Star image upload failed.'
        )

        return jsonify({
            'error': (
                'The image could not be identified '
                'and was not uploaded.'
            )
        }), 500

@app.route('/api/stars/search')
@login_required
def searchStars():
    from sqlalchemy import or_, cast, String
    from sqlalchemy.orm import Session
    from app.databases import stars_engine, stars_tables

    search_term = request.args.get('q', '').strip()

    # Require at least two characters before searching
    if len(search_term) < 2:
        return jsonify({'stars': []})

    star = stars_tables.star
    search_pattern = f'%{search_term}%'

    with Session(stars_engine) as session:
        matching_stars = (
            session.query(star)
            .filter(
                or_(
                    star.name.ilike(search_pattern),
                    cast(star.hyg_id, String).ilike(search_pattern)
                )
            )
            .order_by(star.star_id)
            .limit(20)
            .all()
        )

        results = [
            {
                'star_id': item.star_id,
                'hyg_id': item.hyg_id,
                'name': item.name,
                'right_ascension': item.right_ascension,
                'declination': item.declination,
                'apparent_magnitude': item.apparent_magnitude,
                'class_code': item.class_code
            }
            for item in matching_stars
        ]

    return jsonify({'stars': results})

@app.route('/star-images/<path:filename>')
def starImage(filename):
    from io import BytesIO
    import numpy as np
    from PIL import Image
    from flask import send_file
    from astropy.io import fits
    from astropy.visualization import (
        AsinhStretch,
        ImageNormalize,
        PercentileInterval
    )

    project_directory = Path(app.root_path).parent
    reference_directory = project_directory / 'datasets' / 'star_images'
    upload_directory = project_directory / 'datasets' / 'uploaded_star_images'

    if filename.startswith('uploaded_star_images/'):
        image_directory = upload_directory
    else:
        image_directory = reference_directory

    image_filename = Path(filename).name
    image_path = image_directory / image_filename

    # Convert FITS images into browser-displayable PNG previews.
    if image_path.suffix.lower() in ('.fits', '.fit'):
        with fits.open(image_path, memmap=False) as hdul:
            data = next(
                (
                    hdu.data
                    for hdu in hdul
                    if hdu.data is not None and hdu.data.ndim == 2
                ),
                None
            )

            if data is None:
                return 'No displayable image found in FITS file.', 404

            data = np.asarray(data, dtype=np.float32)
            finite_pixels = data[np.isfinite(data)]

            if finite_pixels.size == 0:
                return 'FITS image contains no valid pixels.', 404

            normalizer = ImageNormalize(
                finite_pixels,
                interval=PercentileInterval(99.5),
                stretch=AsinhStretch()
            )

            normalized = np.clip(normalizer(data), 0, 1)
            normalized = np.nan_to_num(normalized)
            pixels = (normalized * 255).astype(np.uint8)

            output = BytesIO()
            Image.fromarray(pixels).save(output, format='PNG')
            output.seek(0)

            return send_file(
                output,
                mimetype='image/png',
                download_name=f'{image_path.stem}.png'
            )

    return send_from_directory(image_directory, image_filename)

@app.route('/uploaded-star-images/<path:filename>')
@login_required
def uploadedStarImage(filename):
    upload_directory = Path(app.root_path).parent / 'datasets' / 'uploaded_star_images'
    return send_from_directory(upload_directory, filename)

@app.route('/stars/<int:star_id>')
def starDetailPage(star_id):
    from sqlalchemy import or_, select
    from sqlalchemy.orm import Session
    from app.databases import stars_engine, stars_tables

    with Session(stars_engine) as session:

        # Retrieve the requested star.
        star = (
            session.query(stars_tables.star)
            .filter_by(star_id=star_id)
            .first()
        )

        if star is None:
            return 'Star not found', 404

        # Retrieve the constellation.
        constellation = (
            session.query(stars_tables.constellation)
            .filter_by(
                abbreviation=star.constellation_abbreviation
            )
            .first()
        )

        # Retrieve the detailed spectral classification.
        spectral_class = None

        if star.class_code:
            spectral_class = (
                session.query(stars_tables.spectralclass)
                .filter_by(class_code=star.class_code)
                .first()
            )

        # Retrieve the star system.
        star_system = None

        if star.system_id is not None:
            star_system = (
                session.query(stars_tables.starsystem)
                .filter_by(system_id=star.system_id)
                .first()
            )

        # Retrieve all catalog designations for this star.
        catalog_rows = (
            session.query(
                stars_tables.starcatalog.designation,
                stars_tables.catalog.name
            )
            .join(
                stars_tables.catalog,
                stars_tables.starcatalog.catalog_id
                == stars_tables.catalog.catalog_id
            )
            .filter(stars_tables.starcatalog.star_id == star_id)
            .order_by(
                stars_tables.catalog.name,
                stars_tables.starcatalog.designation
            )
            .all()
        )

        catalog_designations = [
            {
                'designation': designation,
                'catalog_name': catalog_name
            }
            for designation, catalog_name in catalog_rows
        ]

        # Retrieve planets orbiting this star.
        planets = (
            session.query(stars_tables.planet)
            .filter_by(star_id=star_id)
            .order_by(stars_tables.planet.planet_letter)
            .all()
        )

        # Find images directly associated with this star OR images
        # where this star appears in an identification result.
        identified_image_ids = select(
            stars_tables.identificationresult.image_id
        ).where(
            stars_tables.identificationresult.star_id == star_id
        )

        images = (
            session.query(stars_tables.image)
            .filter(
                or_(
                    stars_tables.image.star_id == star_id,
                    stars_tables.image.image_id.in_(identified_image_ids)
                )
            )
            .order_by(
                stars_tables.image.upload_time.desc(),
                stars_tables.image.image_id.desc()
            )
            .all()
        )

        return render_template(
            'star-detail.html',
            star=star,
            constellation=constellation,
            spectral_class=spectral_class,
            star_system=star_system,
            catalog_designations=catalog_designations,
            planets=planets,
            images=images
        )

@app.route('/stars/<table_name>/<path:record_id>')
def astronomyDetailPage(table_name, record_id):
    from sqlalchemy.orm import Session
    from app.databases import stars_engine, stars_tables
    from app.astronomy_details import (
        TABLE_LABELS,
        build_detail_context,
        get_record_label
    )

    # Only allow known astronomy tables.
    if table_name not in TABLE_LABELS:
        return 'Astronomy table not found', 404

    model = getattr(stars_tables, table_name, None)

    if model is None:
        return 'Database table not found', 404

    primary_keys = list(model.__table__.primary_key.columns)
    key_values = record_id.split(',')

    if len(primary_keys) != len(key_values):
        return 'Invalid record identifier', 404

    # Convert URL values into the appropriate database types.
    filters = []

    try:
        for column, value in zip(primary_keys, key_values):
            python_type = column.type.python_type
            converted_value = python_type(value)

            filters.append(
                getattr(model, column.name) == converted_value
            )

    except (ValueError, TypeError, NotImplementedError):
        return 'Invalid record identifier', 404

    with Session(stars_engine) as session:

        record = (
            session.query(model)
            .filter(*filters)
            .first()
        )

        if record is None:
            return 'Record not found', 404

        detail = build_detail_context(
            session,
            table_name,
            record,
            stars_tables
        )

        return render_template(
            'astronomy-detail.html',
            record=record,
            table_name=table_name,
            table_label=TABLE_LABELS[table_name],
            record_label=get_record_label(record),
            fields=detail['fields'],
            related_sections=detail['related_sections']
        )

@app.route('/stars', methods=['GET', 'POST'])
def starsPage():

    # column.name -> Beatufied Text
    table_names = {
        'star': 'Stars',
        'starsystem': 'Star Systems',
        'catalog': 'Catalogs',
        'planet': 'Planets',
        'constellation': 'Constellations',
        'spectralclass': 'Spectral Classes',
        'observation': 'Observations',
        'observatory': 'Observatories',
        'telescope': 'Telescopes'
    }

    # Map for columns to display for each table
    pretty_display_columns = {
        'star': {
            'name': 'Star',
            'right_ascension': 'Right Ascension (°)',
            'declination': 'Declination (°)',
            'apparent_magnitude': 'Apparent Magnitude',
            'absolute_magnitude': 'Absolute Magnitude',
            'distance': 'Distance (parsecs)',
            'temperature': 'Surface Temperature (K)',
            'constellation_abbreviation': 'Constellation',
            'class_code': 'Spectral Classification',
            'system_id': 'Star System'
        },

        'starsystem': {
            'name': 'Star System'
        },

        'starcatalog': {
            'designation': 'Designation'
        },

        'catalog': {
            'name': 'Catalog',
            'release_year': 'Release Year'
        },

        'planet': {
            'star_id': 'Host Star',
            'planet_letter': 'Planet',
            'mass': 'Mass (Jupiter Masses)',
            'orbital_period': 'Orbital Period (Days)'
        },

        'constellation': {
            'name': 'Constellation',
            'area': 'Area'
        },

        'spectralclass': {
            'class_code': 'Class Code',
            'temperature_range': 'Temperature Range',
            'typical_color': 'Typical Color'
        },

        'image': {
            'file_path': 'File Path',
            'center_right_ascension': 'Center Right Ascension',
            'center_declination': 'Center Declination',
            'field_of_view': 'Field of View',
            'upload_time': 'Upload Time'
        },

        'mlmodelversion': {
            'model_name': 'Model Name',
            'version': 'Version'
        },

        'identificationresult': {
            'star_id': 'Star ID',
            'model_version_id': 'Model Version ID',
            'x_position': 'X Position',
            'y_position': 'Y Position',
            'confidence_score': 'Confidence Score',
            'detected_right_ascension': 'Detected Right Ascension',
            'detected_declination': 'Detected Declination'
        },

        'observation': {
            'observation_date': 'Observation Date',
            'filter_band': 'Filter Band',
            'measured_magnitude': 'Measured Magnitude',
            'telescope_id': 'Telescope'
        },

        'observationstar': {
            'star_id': 'Star ID'
        },

        'observatory': {
            'name': 'Observatory',
            'country': 'Country',
            'altitude': 'Altitude'
        },

        'telescope': {
            'name': 'Telescope',
            'aperture': 'Aperture',
            'type': 'Telescope Type',
            'observatory_id': 'Observatory'
        }
    }

    pretty_all_columns = {
        'star': {
            'star_id': 'Star ID',
            'hyg_id': 'HYG ID',
            'name': 'Name',
            'right_ascension': 'Right Ascension',
            'declination': 'Declination',
            'apparent_magnitude': 'Apparent Magnitude',
            'absolute_magnitude': 'Absolute Magnitude',
            'distance': 'Distance',
            'temperature': 'Temperature',
            'constellation_abbreviation': 'Constellation Abbreviation',
            'class_code': 'Spectral Class Code',
            'system_id': 'Star System ID'
        },

        'starsystem': {
            'system_id': 'Star System ID',
            'name': 'Star System'
        },

        'starcatalog': {
            'star_id': 'Star ID',
            'catalog_id': 'Catalog ID',
            'designation': 'Designation'
        },

        'catalog': {
            'catalog_id': 'Catalog ID',
            'name': 'Catalog',
            'release_year': 'Release Year'
        },

        'planet': {
            'star_id': 'Host Star ID',
            'planet_letter': 'Planet Letter',
            'mass': 'Mass',
            'orbital_period': 'Orbital Period'
        },

        'constellation': {
            'abbreviation': 'Abbreviation',
            'name': 'Constellation',
            'area': 'Area'
        },

        'spectralclass': {
            'class_code': 'Class Code',
            'temperature_range': 'Temperature Range',
            'typical_color': 'Typical Color'
        },

        'image': {
            'image_id': 'Image ID',
            'file_path': 'File Path',
            'center_right_ascension': 'Center Right Ascension',
            'center_declination': 'Center Declination',
            'field_of_view': 'Field of View',
            'upload_time': 'Upload Time'
        },

        'mlmodelversion': {
            'model_version_id': 'Model Version ID',
            'model_name': 'Model Name',
            'version': 'Version'
        },

        'identificationresult': {
            'result_id': 'Result ID',
            'image_id': 'Image ID',
            'model_version_id': 'Model Version ID',
            'star_id': 'Star ID',
            'x_position': 'X Position',
            'y_position': 'Y Position',
            'confidence_score': 'Confidence Score',
            'detected_right_ascension': 'Detected Right Ascension',
            'detected_declination': 'Detected Declination'
        },

        'observation': {
            'observation_id': 'Observation ID',
            'observation_date': 'Observation Date',
            'filter_band': 'Filter Band',
            'measured_magnitude': 'Measured Magnitude',
            'telescope_id': 'Telescope ID'
        },

        'observationstar': {
            'observation_id': 'Observation ID',
            'star_id': 'Star ID'
        },

        'observatory': {
            'observatory_id': 'Observatory ID',
            'name': 'Observatory',
            'country': 'Country',
            'altitude': 'Altitude'
        },

        'telescope': {
            'telescope_id': 'Telescope ID',
            'observatory_id': 'Observatory ID',
            'name': 'Telescope',
            'aperture': 'Aperture',
            'type': 'Telescope Type'
        }
    }

    from app.databases import stars_tables

    # retrieve search/sort paramteres from GET if any
    selected_table = request.args.get('table', 'star')
    search_query = request.args.get('search_query', '')
    sort_direction1 = request.args.get('sort_direction1', 'asc').lower()
    sort_direction2 = request.args.get('sort_direction2', 'asc').lower()
    nerdmode = request.args.get('imnurd', '0') == '1'
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 25, type=int)

    # input validation: safeguard against user potentailly altering URL
    if selected_table not in table_names:
        return f'Expected table_name {list(table_names.keys())}, got {selected_table}', 404

    # selected table is valid as far as the function knows
    table_name = table_names[selected_table]
    model = getattr(stars_tables, selected_table, None)

    # table potentially removed from DB
    if model is None:
        return 'Table not found', 404

    # retrieve list of all columns in the selected table
    display_columns = pretty_display_columns.get(selected_table, {
                                                column.name: column.name
                                                for column in model.__table__.columns
                                                })
    all_columns = pretty_all_columns.get(selected_table, {
                                                    column.name: column.name
                                                    for column in model.__table__.columns
                                                    })

    # extract selected table primary key
    primary_keys = list(model.__table__.primary_key.columns)

    if not primary_keys:
        return 'Selected table does not have a primary key', 500

    primary_key = primary_keys[0]

    # search/sort parameters from GET if any; default to primary_key 
    search_column = request.args.get('search_column', primary_key.name)
    order_by1 = request.args.get('order_by1', primary_key.name)
    order_by2 = request.args.get('order_by2', primary_key.name)

    # input validation: safeguard against user potentailly altering URL
    allowed_columns = all_columns if nerdmode else display_columns
    default_column = next(iter(allowed_columns), primary_key.name)
        
    if search_column not in allowed_columns:
        search_column = default_column

    if order_by1 not in allowed_columns:
            order_by1 = default_column

    if order_by2 not in allowed_columns:
        order_by2 = default_column

    if sort_direction1 not in ('asc', 'desc'):
        sort_direction1 = 'asc' 
        
    if sort_direction2 not in ('asc', 'desc'):
        sort_direction2 = 'asc'
    
    if per_page not in (25, 50, 100):
        per_page = 25

    page = max(1, page)

    # Retrieve the database records.
    total_records, total_pages, page, records = get_stars_records(
        model=model,
        search_query=search_query,
        search_column=search_column,
        order_by1=order_by1,
        sort_direction1=sort_direction1,
        order_by2=order_by2,
        sort_direction2=sort_direction2,
        page=page,
        per_page=per_page
    )

    # Convert foreign-key IDs into readable names for normal display.
    display_records = get_stars_display_records(
        selected_table,
        records
    )

    # INSPECTION PRINTS FOR DEVELOPMENT: REMOVE LATER
    print('\n\n========= START DEBUG STATEMENTS IN starsPage() ========')


    print('\n========= ALL FIELDS ========\n')

    print(f'selected_table:   {selected_table}')
    print(f'\nCOLUMN NAMES FOR {selected_table.upper()}:\n')
    for k, v in all_columns.items():
        print(f'{k.ljust(25, ".")} {v}')

    print(f'\n{"search_query".ljust(25, ".")} "{search_query}"')
    print(f'{"search_column".ljust(25, ".")} {search_column}')
    print(f'{"order_by1".ljust(25, ".")} {order_by1}')
    print(f'{"sort_direction1".ljust(25, ".")} {sort_direction1}')
    print(f'{"order_by2".ljust(25, ".")} {order_by2}')
    print(f'{"sort_direction2".ljust(25, ".")} {sort_direction2}')
    print(f'{"primary_key".ljust(25, ".")} {primary_key}\n')

    print(f'{"display_columns.items(): ".ljust(25, ".")} {display_columns.items()}\n')

    print(f'{"all_columns.items(): ".ljust(25, ".")} {all_columns.items()}\n')

    print(f'{"page".ljust(25, ".")} {page}')
    print(f'{"per_page".ljust(25, ".")} {per_page}')
    print(f'{"total_pages".ljust(25, ".")} {total_pages}')
    print(f'{"total_records".ljust(25, ".")} {total_records}')
    print(f'{"Nerd Mode".ljust(25, ".")} {nerdmode}')

    print('\n========= END DEBUG STATEMENTS IN starsPage() ========\n')

    # render HTML with given data
    return render_template('stars.html',
                           records=records,
                           all_columns=all_columns,
                           display_columns=display_columns,
                           table_name=table_name,
                           table_names=table_names,
                           selected_table=selected_table,
                           page=page,
                           per_page=per_page,
                           total_pages=total_pages, 
                           total_records=total_records,
                           search_query=search_query,
                           search_column=search_column,
                           order_by1=order_by1,
                           sort_direction1=sort_direction1,
                           order_by2=order_by2,
                           sort_direction2=sort_direction2,
                           imnurd=nerdmode,
                           display_records=display_records
                        )

    

    return render_template('stars.html')

# TEMPORARY: REMOVE/ALTER
@app.route('/users')
def usersPage():

    # show all users for data inspection
    users = User.query.all()
    return render_template('users.html', users=users)
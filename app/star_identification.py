
from pathlib import Path

import numpy as np
import sep
import astropy.units as u

from astropy.io import fits
from astropy.wcs import WCS
from astropy.coordinates import SkyCoord

from sqlalchemy.orm import Session

from app.databases import stars_engine, stars_tables
from app.astrometry import solve_image


# --------------------------------------------------
# IMAGE LOADING
# --------------------------------------------------

def load_fits_image(file_path):
    """
    Load a FITS astronomy image and extract its image
    data and celestial World Coordinate System.

    Returns:
        image_data: Two-dimensional NumPy array.
        wcs: Celestial WCS object.
    """

    with fits.open(file_path) as hdul:

        image_data = hdul[0].data

        if image_data is None:
            raise ValueError(
                "The FITS file does not contain image data."
            )

        image_data = np.asarray(
            image_data,
            dtype=np.float32
        )

        wcs = WCS(hdul[0].header)

    if image_data.ndim != 2:
        raise ValueError(
            "The FITS image must contain a two-dimensional image."
        )

    if not wcs.has_celestial:
        raise ValueError(
            "The FITS image does not contain celestial WCS coordinates."
        )

    if not np.isfinite(image_data).all():
        raise ValueError(
            "The FITS image contains invalid pixel values."
        )

    return image_data, wcs


# --------------------------------------------------
# SOURCE DETECTION
# --------------------------------------------------

def detect_stars(image_data, threshold=2.0):
    """
    Detect candidate astronomical sources using SEP.

    SEP estimates the image background and identifies
    sources that exceed the specified detection threshold.

    Returns:
        objects: Detected sources with pixel positions and flux.
        background: Estimated image background.
    """

    background = sep.Background(image_data)

    cleaned_image = image_data - background.back()

    objects = sep.extract(
        cleaned_image,
        threshold,
        err=background.globalrms
    )

    return objects, background


# --------------------------------------------------
# PIXEL TO CELESTIAL COORDINATES
# --------------------------------------------------

def convert_to_sky_coordinates(objects, wcs):
    """
    Convert detected pixel positions into celestial
    right ascension and declination coordinates.

    Returns:
        SkyCoord object containing detected coordinates.
    """

    if len(objects) == 0:
        return SkyCoord([], [], unit="deg")

    coordinates = SkyCoord.from_pixel(
        objects["x"],
        objects["y"],
        wcs,
        origin=0
    )

    return coordinates


# --------------------------------------------------
# CATALOG MATCHING
# --------------------------------------------------

def match_stars_to_catalog(
    objects,
    coordinates,
    max_separation=10
):
    """
    Match detected celestial coordinates against
    the HYG star catalog.

    Each catalog star can only be matched once.

    max_separation is measured in arcseconds.

    Returns:
        List of matched catalog stars and detection data.
    """

    star_table = stars_tables.star

    with Session(stars_engine) as session:

        catalog_stars = (
            session.query(
                star_table.star_id,
                star_table.name,
                star_table.right_ascension,
                star_table.declination
            )
            .filter(
                star_table.right_ascension.isnot(None),
                star_table.declination.isnot(None)
            )
            .all()
        )

    if not catalog_stars or len(coordinates) == 0:
        return []

    catalog_coordinates = SkyCoord(
        [
            star.right_ascension
            for star in catalog_stars
        ] * u.deg,

        [
            star.declination
            for star in catalog_stars
        ] * u.deg
    )

    nearest_indices, separations, _ = (
        coordinates.match_to_catalog_sky(
            catalog_coordinates
        )
    )

    matches = []

    matched_star_ids = set()

    for index, catalog_index in enumerate(nearest_indices):

        star = catalog_stars[catalog_index]

        separation = separations[index].arcsecond

        if separation > max_separation:
            continue

        if star.star_id in matched_star_ids:
            continue

        matched_star_ids.add(star.star_id)

        matches.append({
            "star_id": star.star_id,
            "name": star.name,
            "x_position": float(objects["x"][index]),
            "y_position": float(objects["y"][index]),
            "flux": float(objects["flux"][index]),
            "separation": float(separation),
            "detected_ra": float(coordinates[index].ra.deg),
            "detected_dec": float(coordinates[index].dec.deg)
        })

    return matches


# --------------------------------------------------
# DATABASE STORAGE
# --------------------------------------------------

def save_identification_results(
    image_id,
    matches,
    model_version_id=1
):
    """
    Save matched stars to the identificationresult table.

    The confidence_score currently stores a heuristic
    positional matching score, not a calibrated probability.

    Returns:
        Number of identification results saved.
    """

    result_table = stars_tables.identificationresult

    with Session(stars_engine) as session:

        results = []

        for match in matches:

            result = result_table(
                image_id=image_id,
                model_version_id=model_version_id,
                star_id=match["star_id"],
                x_position=match["x_position"],
                y_position=match["y_position"],
                confidence_score=max(
                    0.0,
                    1.0 - (match["separation"] / 10.0)
                ),
                detected_right_ascension=match["detected_ra"],
                detected_declination=match["detected_dec"]
            )

            results.append(result)

        session.add_all(results)

        session.commit()

    return len(results)


# --------------------------------------------------
# FITS IDENTIFICATION PIPELINE
# --------------------------------------------------

def identify_fits_image(
    file_path,
    image_id=None,
    model_version_id=1
):
    """
    Run the complete star identification pipeline
    on a FITS image that already contains celestial WCS.

    Steps:
        1. Load FITS image and WCS.
        2. Detect candidate sources.
        3. Convert pixel positions into RA and Dec.
        4. Match detections against the HYG catalog.
        5. Optionally save results to PostgreSQL.
    """

    image_data, wcs = load_fits_image(file_path)

    objects, background = detect_stars(image_data)

    coordinates = convert_to_sky_coordinates(
        objects,
        wcs
    )

    matches = match_stars_to_catalog(
        objects,
        coordinates
    )

    saved_results = 0

    if image_id is not None:

        saved_results = save_identification_results(
            image_id,
            matches,
            model_version_id
        )

    return {
        "detected_sources": len(objects),
        "matched_stars": len(matches),
        "saved_results": saved_results,
        "matches": matches
    }


# --------------------------------------------------
# RASTER IMAGE IDENTIFICATION PIPELINE
# --------------------------------------------------

def identify_raster_image(
    file_path,
    solved_fits_path,
    image_id=None,
    center_ra=None,
    center_dec=None,
    field_of_view=None,
    model_version_id=1,
    timeout=300
):
    """
    Identify stars in a raster image such as JPEG or PNG.

    Steps:
        1. Submit the raster image to Astrometry.net.
        2. Wait for successful plate-solving.
        3. Download the resulting FITS image with WCS.
        4. Run the existing FITS identification pipeline.

    The original uploaded image is not modified.

    Returns:
        Identification results and plate-solving information.
    """

    solved_fits_path = Path(solved_fits_path)

    # Plate-solve the uploaded raster image.
    plate_solution = solve_image(
        image_path=file_path,
        output_fits_path=solved_fits_path,
        center_ra=center_ra,
        center_dec=center_dec,
        field_of_view=field_of_view,
        timeout=timeout
    )

    # Identify stars using the resulting WCS FITS image.
    identification = identify_fits_image(
        file_path=solved_fits_path,
        image_id=image_id,
        model_version_id=model_version_id
    )

    identification["plate_solution"] = {
        "submission_id": plate_solution["submission_id"],
        "job_id": plate_solution["job_id"],
        "calibration": plate_solution["calibration"],
        "solved_fits_path": plate_solution["solved_fits_path"]
    }

    return identification


# --------------------------------------------------
# AUTOMATIC IMAGE IDENTIFICATION
# --------------------------------------------------

def identify_image(
    file_path,
    image_id=None,
    solved_fits_path=None,
    center_ra=None,
    center_dec=None,
    field_of_view=None,
    model_version_id=1,
    timeout=300
):
    """
    Automatically select the appropriate identification
    pipeline based on the input image extension.

    FITS:
        Uses existing WCS coordinates directly.

    JPEG / PNG / other raster formats:
        Uses Astrometry.net to obtain WCS coordinates,
        then runs the FITS identification pipeline.
    """

    file_path = Path(file_path)

    if not file_path.is_file():
        raise FileNotFoundError(
            f"Image file not found: {file_path}"
        )

    fits_extensions = {
        ".fits",
        ".fit",
        ".fts"
    }

    if file_path.suffix.lower() in fits_extensions:

        return identify_fits_image(
            file_path=file_path,
            image_id=image_id,
            model_version_id=model_version_id
        )

    if solved_fits_path is None:
        raise ValueError(
            "A destination path for the solved FITS image is required."
        )

    return identify_raster_image(
        file_path=file_path,
        solved_fits_path=solved_fits_path,
        image_id=image_id,
        center_ra=center_ra,
        center_dec=center_dec,
        field_of_view=field_of_view,
        model_version_id=model_version_id,
        timeout=timeout
    )

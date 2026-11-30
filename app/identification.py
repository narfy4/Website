"""
Identifies stars in uploaded images.

Ordinary images use the existing geometric matcher.
FITS images with celestial WCS use direct pixel-to-sky matching.
"""

from pathlib import Path

import numpy as np
from PIL import Image, ImageOps
from sqlalchemy import insert, text

from app.databases import stars_engine, stars_tables
from ml.detect_stars import detect_stars
from ml.match_stars import (
    MODEL_NAME,
    MODEL_VERSION,
    SETTINGS,
    Catalog,
    identify,
)

MAX_WORKING_WIDTH = 1600

_catalog = None


def get_catalog():
    """Load the reference star catalog once and cache it."""
    global _catalog

    if _catalog is None:
        with stars_engine.connect() as conn:
            rows = conn.execute(
                text(
                    "SELECT star_id, name, right_ascension, declination, apparent_magnitude "
                    "FROM star "
                    "WHERE apparent_magnitude IS NOT NULL "
                    "AND apparent_magnitude <= :m"
                ),
                {"m": SETTINGS["catalog_mag_limit"]},
            ).all()

        _catalog = Catalog([tuple(row) for row in rows])

    return _catalog


def _get_model_version(session, model_name, model_version):
    model = stars_tables.mlmodelversion

    record = session.query(model).filter_by(
        model_name=model_name,
        version=model_version
    ).first()

    if record is None:
        record = model(
            model_name=model_name,
            version=model_version
        )
        session.add(record)
        session.flush()

    return record


def _identify_fits(image_path, catalog, selected_star_id):
    """Identify stars using the FITS file's celestial WCS."""

    from astropy.io import fits
    from astropy.wcs import WCS
    from astropy.wcs.utils import proj_plane_pixel_scales
    import astropy.units as u

    with fits.open(image_path, memmap=False) as hdul:
        image_hdu = next(
            (
                hdu for hdu in hdul
                if hdu.data is not None and hdu.data.ndim == 2
            ),
            None
        )

        if image_hdu is None:
            return {
                "solved": False,
                "reason": "No two-dimensional FITS image was found."
            }

        pixels = np.asarray(image_hdu.data, dtype=np.float32)
        header = image_hdu.header.copy()

    finite = np.isfinite(pixels)

    if not finite.any():
        return {
            "solved": False,
            "reason": "The FITS image contains no valid pixel data."
        }

    background = float(np.median(pixels[finite]))
    pixels[~finite] = background

    height, width = pixels.shape

    try:
        wcs = WCS(header).celestial

        if not wcs.has_celestial or wcs.pixel_n_dim != 2:
            raise ValueError("No two-dimensional celestial WCS was found.")

        pixel_scales = np.asarray(
            proj_plane_pixel_scales(wcs),
            dtype=float
        )

        if len(pixel_scales) != 2 or not np.all(np.isfinite(pixel_scales)):
            raise ValueError("Invalid WCS pixel scale.")

        if np.any(pixel_scales <= 0):
            raise ValueError("Invalid WCS pixel scale.")

    except Exception as error:
        return {
            "solved": False,
            "reason": f"FITS WCS metadata is missing or invalid: {error}"
        }

    # Detect stars in the FITS pixel array.
    detections = detect_stars(pixels)

    if not detections:
        return {
            "solved": False,
            "detections": 0,
            "reason": "No stars were detected in the FITS image."
        }

    x = np.asarray([item["x"] for item in detections], dtype=float)
    y = np.asarray([item["y"] for item in detections], dtype=float)

    # Convert pixel positions directly into sky coordinates.
    sky_positions = wcs.pixel_to_world(x, y)

    detected_ra = np.asarray(sky_positions.ra.deg, dtype=float)
    detected_dec = np.asarray(sky_positions.dec.deg, dtype=float)

    # Match detections against catalog coordinates.
    from astropy.coordinates import SkyCoord

    catalog_positions = SkyCoord(
        ra=catalog.ra * u.deg,
        dec=catalog.dec * u.deg,
        frame="icrs"
    )

    detection_positions = SkyCoord(
        ra=detected_ra * u.deg,
        dec=detected_dec * u.deg,
        frame="icrs"
    )

    nearest_indices, separations, _ = (
        detection_positions.match_to_catalog_sky(catalog_positions)
    )

    # Use a tolerance based on the FITS pixel scale.
    # The upper limit prevents overly broad matches.
    pixel_scale_arcsec = float(np.max(pixel_scales) * 3600)

    tolerance_arcsec = min(
        30.0,
        max(5.0, pixel_scale_arcsec * 5.0)
    )

    matches = []
    used_catalog_indices = set()

    # Process the closest matches first.
    for detection_index in np.argsort(separations.arcsec):
        catalog_index = int(nearest_indices[detection_index])
        separation = float(separations[detection_index].arcsec)

        if separation > tolerance_arcsec:
            continue

        if catalog_index in used_catalog_indices:
            continue

        used_catalog_indices.add(catalog_index)

        confidence = max(
            0.0,
            1.0 - separation / tolerance_arcsec
        )

        matches.append({
            "star_id": int(catalog.star_id[catalog_index]),
            "name": catalog.name[catalog_index],
            "magnitude": float(catalog.mag[catalog_index]),
            "confidence": confidence,
            "x": float(x[detection_index]),
            "y": float(y[detection_index]),
            "ra": float(detected_ra[detection_index]),
            "dec": float(detected_dec[detection_index]),
        })

    # Enforce the selected-star requirement.
    if not any(
        match["star_id"] == selected_star_id
        for match in matches
    ):
        return {
            "solved": False,
            "detections": len(detections),
            "reason": (
                "The selected star was not detected at its WCS-predicted "
                "position. Check the selected star and FITS WCS metadata."
            )
        }

    if not matches:
        return {
            "solved": False,
            "detections": len(detections),
            "reason": "No catalog stars matched the FITS image."
        }

    # Calculate the actual image center from WCS.
    center_x = (width - 1) / 2
    center_y = (height - 1) / 2

    center_world = wcs.pixel_to_world(center_x, center_y)

    center_ra = float(center_world.ra.deg)
    center_dec = float(center_world.dec.deg)

    # Calculate horizontal and vertical FOV.
    fov_x = float(pixel_scales[0] * width)
    fov_y = float(pixel_scales[1] * height)

    # WCS pixel_scale_matrix gives the image orientation.
    matrix = wcs.pixel_scale_matrix

    rotation = float(
        np.degrees(np.arctan2(matrix[1, 0], matrix[0, 0]))
    )

    return {
        "solved": True,
        "detections": len(detections),
        "matches": matches,
        "model_name": "FITS WCS Star Matcher",
        "model_version": "1.0",
        "solution": {
            "center_ra": center_ra,
            "center_dec": center_dec,
            "fov_deg": fov_x,
            "fov_y_deg": fov_y,
            "rotation_deg": rotation
        },
        "stats": {
            "image_confidence": float(np.mean([
                match["confidence"] for match in matches
            ])),
            "rms_px": 0.0
        }
    }


def _load_comparison_pixels(image_path):
    """Load a FITS or raster image as a two-dimensional float array."""
    image_path = Path(image_path)

    if image_path.suffix.lower() in {".fits", ".fit"}:
        from astropy.io import fits

        with fits.open(image_path, memmap=False) as hdul:
            image_hdu = next(
                (
                    hdu for hdu in hdul
                    if hdu.data is not None and hdu.data.ndim == 2
                ),
                None
            )

            if image_hdu is None:
                return None

            pixels = np.asarray(image_hdu.data, dtype=np.float32)
    else:
        with Image.open(image_path) as source:
            pixels = np.asarray(
                ImageOps.exif_transpose(source).convert("L"),
                dtype=np.float32
            )

    if pixels.ndim != 2:
        return None

    finite = np.isfinite(pixels)

    if not finite.any():
        return None

    background = float(np.median(pixels[finite]))
    pixels[~finite] = background

    return pixels


def _star_radial_profile(pixels, x, y, radius=12, bins=16):
    """
    Build a flux-normalized radial brightness profile around one detected star.

    This describes image morphology; it is not a unique fingerprint of a star.
    """
    if pixels is None or pixels.ndim != 2:
        return None

    height, width = pixels.shape
    center_x = int(round(float(x)))
    center_y = int(round(float(y)))

    if not (0 <= center_x < width and 0 <= center_y < height):
        return None

    padded = np.pad(
        pixels,
        ((radius, radius), (radius, radius)),
        mode="edge"
    )

    padded_x = center_x + radius
    padded_y = center_y + radius

    patch = padded[
        padded_y - radius:padded_y + radius + 1,
        padded_x - radius:padded_x + radius + 1
    ]

    yy, xx = np.indices(patch.shape)
    distances = np.sqrt(
        (xx - radius) ** 2 + (yy - radius) ** 2
    )

    outer_pixels = patch[distances >= radius * 0.75]

    if outer_pixels.size == 0:
        return None

    background = float(np.median(outer_pixels))
    signal = np.clip(patch - background, 0.0, None)

    edges = np.linspace(0.0, radius + 1e-6, bins + 1)
    profile = np.zeros(bins, dtype=np.float32)

    for index in range(bins):
        annulus = (
            (distances >= edges[index]) &
            (distances < edges[index + 1])
        )

        values = signal[annulus]

        if values.size:
            profile[index] = float(np.mean(values))

    total = float(np.sum(profile))

    if not np.isfinite(total) or total <= 0:
        return None

    return profile / total


def _compare_with_prior_uploads(
    session,
    image_record,
    image_path,
    selected_x,
    selected_y,
    limit=25
):
    """
    Compare the selected star's radial profile with prior successful uploads
    of that same catalog star. Missing/deleted reference files are ignored.
    """
    result = {
        "status": "no_reference_images",
        "method": "normalized_radial_brightness_profile",
        "compared_images": 0,
        "best_similarity_percent": None,
        "references": []
    }

    try:
        current_pixels = _load_comparison_pixels(image_path)
        current_profile = _star_radial_profile(
            current_pixels,
            selected_x,
            selected_y
        )

        if current_profile is None:
            result["status"] = "unavailable"
            result["message"] = (
                "Could not extract a usable brightness profile "
                "from the uploaded image."
            )
            return result

        image_model = stars_tables.image
        identification_model = stars_tables.identificationresult

        prior_uploads = (
            session.query(
                image_model.image_id,
                image_model.file_path,
                identification_model.x_position,
                identification_model.y_position
            )
            .join(
                identification_model,
                identification_model.image_id == image_model.image_id
            )
            .filter(
                image_model.star_id == image_record.star_id,
                identification_model.star_id == image_record.star_id,
                image_model.file_path.like("uploaded_star_images/%"),
                image_model.image_id != image_record.image_id
            )
            .order_by(image_model.image_id.desc())
            .limit(limit)
            .all()
        )

        dataset_root = Path(image_path).parent.parent.resolve()
        comparisons = []

        for prior in prior_uploads:
            if not prior.file_path:
                continue

            reference_path = (
                dataset_root / prior.file_path
            ).resolve()

            # Only read files inside the dataset directory.
            if not reference_path.is_relative_to(dataset_root):
                continue

            # The user may have deleted old files without deleting DB rows.
            if not reference_path.is_file():
                continue

            reference_pixels = _load_comparison_pixels(reference_path)
            reference_profile = _star_radial_profile(
                reference_pixels,
                prior.x_position,
                prior.y_position
            )

            if reference_profile is None:
                continue

            denominator = (
                float(np.linalg.norm(current_profile)) *
                float(np.linalg.norm(reference_profile))
            )

            if denominator <= 0:
                continue

            similarity = float(
                np.clip(
                    np.dot(current_profile, reference_profile) / denominator,
                    0.0,
                    1.0
                )
            )

            comparisons.append({
                "image_id": int(prior.image_id),
                "similarity_percent": round(similarity * 100.0, 1)
            })

        comparisons.sort(
            key=lambda item: item["similarity_percent"],
            reverse=True
        )

        if comparisons:
            result.update({
                "status": "compared",
                "compared_images": len(comparisons),
                "best_similarity_percent": (
                    comparisons[0]["similarity_percent"]
                ),
                "references": comparisons[:5]
            })

        return result

    except Exception:
        # Reference comparison must never reject an otherwise valid
        # catalog/WCS identification.
        import logging
        logging.getLogger(__name__).exception(
            "Reference-image comparison failed."
        )

        result["status"] = "unavailable"
        result["message"] = (
            "The image was identified, but reference comparison "
            "could not be completed."
        )
        return result


def identify_upload(session, image_record, image_path,
                    center_ra, center_dec, field_of_view):
    """Identify an uploaded image and save its matched stars."""

    image_path = Path(image_path)
    is_fits = image_path.suffix.lower() in {".fits", ".fit"}

    catalog = get_catalog()

    if is_fits:
        result = _identify_fits(
            image_path,
            catalog,
            image_record.star_id
        )

        model_name = "FITS WCS Star Matcher"
        model_version = "1.0"
        scale = 1.0

    else:
        if center_ra is None or center_dec is None or field_of_view is None:
            return {
                "status": "skipped",
                "message": (
                    "Enter the center RA/Dec and field of view "
                    "to identify this image."
                )
            }

        image = ImageOps.exif_transpose(
            Image.open(image_path)
        ).convert("L")

        full_width, full_height = image.size
        scale = 1.0

        if full_width > MAX_WORKING_WIDTH:
            scale = MAX_WORKING_WIDTH / full_width
            image = image.resize(
                (
                    MAX_WORKING_WIDTH,
                    round(full_height * scale)
                ),
                Image.LANCZOS
            )

        pixels = np.asarray(image, dtype=np.float32)
        height, width = pixels.shape

        detections = detect_stars(pixels)

        result = identify(
            detections,
            width,
            height,
            center_ra,
            center_dec,
            field_of_view,
            catalog,
            anchor_star_id=image_record.star_id
        )

        model_name = MODEL_NAME
        model_version = MODEL_VERSION

    detections_count = result.get("detections", 0)

    if not result["solved"]:
        return {
            "status": "not_solved",
            "detections": detections_count,
            "message": (
                f"Found {detections_count} stars but could not identify "
                f"the image: {result['reason']}"
            )
        }

    named = [
        match for match in result["matches"]
        if match["star_id"] is not None
    ]

    # Verify the selected star before saving anything.
    if not any(
        match["star_id"] == image_record.star_id
        for match in named
    ):
        return {
            "status": "not_solved",
            "detections": detections_count,
            "identified": len(named),
            "message": (
                "The selected star was not found. "
                "The identification was rejected."
            )
        }

    model = _get_model_version(
        session,
        model_name,
        model_version
    )

    rows = [{
        "image_id": image_record.image_id,
        "model_version_id": model.model_version_id,
        "star_id": match["star_id"],
        "x_position": round(match["x"] / scale, 2),
        "y_position": round(match["y"] / scale, 2),
        "confidence_score": match["confidence"],
        "detected_right_ascension": match["ra"],
        "detected_declination": match["dec"],
    } for match in named]

    if rows:
        session.execute(
            insert(stars_tables.identificationresult.__table__),
            rows
        )

    solution = result["solution"]

    image_record.center_right_ascension = solution["center_ra"]
    image_record.center_declination = solution["center_dec"]
    image_record.field_of_view = solution["fov_deg"]

    # Get HYG IDs for the brightest identified stars.
    top = sorted(
        named,
        key=lambda match: match["magnitude"]
    )[:20]

    hyg = {}

    if top:
        star = stars_tables.star

        for star_id, hyg_id in session.query(
            star.star_id,
            star.hyg_id
        ).filter(
            star.star_id.in_([
                match["star_id"] for match in top
            ])
        ):
            hyg[star_id] = hyg_id

    selected_match = next(
        match for match in named
        if match["star_id"] == image_record.star_id
    )

    reference_comparison = _compare_with_prior_uploads(
        session,
        image_record,
        image_path,
        selected_match["x"] / scale,
        selected_match["y"] / scale
    )

    response = {
        "status": "solved",
        "model": f"{model_name} v{model_version}",
        "detections": detections_count,
        "identified": len(named),
        "image_confidence": result["stats"]["image_confidence"],
        "fit_error_px": round(
            result["stats"]["rms_px"] / scale,
            2
        ),
        "solution": solution,
        "reference_comparison": reference_comparison,
        "stars": [{
            "star_id": match["star_id"],
            "hyg_id": hyg.get(match["star_id"]),
            "name": match["name"],
            "magnitude": match["magnitude"],
            "confidence": match["confidence"],
            "x": round(match["x"] / scale, 1),
            "y": round(match["y"] / scale, 1),
        } for match in top],
    }

    # Commit only after identification and response preparation succeed.
    session.commit()

    return response

"""
Runs star identification on an uploaded image and saves the results.

Called by the /api/stars/upload route after the image record is saved:
  detect stars (ml/detect_stars.py) -> solve + name them (ml/match_stars.py)
  -> one identificationresult row per named star, tagged with the
     mlmodelversion that produced it.
"""
import math

import numpy as np
from PIL import Image, ImageOps
from sqlalchemy import insert, text

from app.databases import stars_engine, stars_tables
from ml.detect_stars import detect_stars
from ml.match_stars import MODEL_NAME, MODEL_VERSION, SETTINGS, Catalog, identify

MAX_WORKING_WIDTH = 1600  # big phone photos are scaled down for speed

_catalog = None


def get_catalog():
    """Reference stars from the star table (loaded once, then cached)."""
    global _catalog
    if _catalog is None:
        with stars_engine.connect() as conn:
            rows = conn.execute(
                text("SELECT star_id, name, right_ascension, declination, apparent_magnitude "
                     "FROM star WHERE apparent_magnitude IS NOT NULL AND apparent_magnitude <= :m"),
                {"m": SETTINGS["catalog_mag_limit"]},
            ).all()
        _catalog = Catalog([tuple(r) for r in rows])
    return _catalog


def _get_model_version(session):
    model = stars_tables.mlmodelversion
    record = session.query(model).filter_by(model_name=MODEL_NAME, version=MODEL_VERSION).first()
    if record is None:
        record = model(model_name=MODEL_NAME, version=MODEL_VERSION)
        session.add(record)
        session.flush()
    return record


def identify_upload(session, image_record, image_path, center_ra, center_dec, field_of_view):
    """Identify the stars in a saved upload. Returns a JSON-ready summary."""
    if center_ra is None or center_dec is None or field_of_view is None:
        return {"status": "skipped",
                "message": "Enter the center RA/Dec and field of view to identify the stars."}

    image = ImageOps.exif_transpose(Image.open(image_path)).convert("L")
    full_width, full_height = image.size
    scale = 1.0
    if full_width > MAX_WORKING_WIDTH:
        scale = MAX_WORKING_WIDTH / full_width
        image = image.resize((MAX_WORKING_WIDTH, round(full_height * scale)), Image.LANCZOS)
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
        get_catalog(),
        anchor_star_id=image_record.star_id
    )
    if not result["solved"]:
        return {"status": "not_solved", "detections": len(detections),
                "message": f"Found {len(detections)} stars but could not match them to the "
                           f"catalog ({result['reason']}). Check the center and field of view; "
                           f"this works on wide-field night-sky photos (about 10-90 degrees)."}

    named = [m for m in result["matches"] if m["star_id"] is not None]

    # The selected star must be present in the solved image.
    selected_star_id = image_record.star_id
    selected_star_found = any(
        match["star_id"] == selected_star_id
        for match in named
    )

    if not selected_star_found:
        return {
            "status": "not_solved",
            "detections": len(detections),
            "identified": len(named),
            "message": (
                "The image pattern was matched, but the selected star "
                "was not found. The identification was rejected. "
                "Check the image center, field of view, and selected star."
            )
        }

    model = _get_model_version(session)
    rows = [{
        "image_id": image_record.image_id,
        "model_version_id": model.model_version_id,
        "star_id": m["star_id"],
        # positions are stored in the ORIGINAL image's pixels
        "x_position": round(m["x"] / scale, 2),
        "y_position": round(m["y"] / scale, 2),
        "confidence_score": m["confidence"],
        "detected_right_ascension": m["ra"],
        "detected_declination": m["dec"],
    } for m in named]
    if rows:
        # one multi-row INSERT (faster than adding hundreds of objects)
        session.execute(insert(stars_tables.identificationresult.__table__), rows)
    # The solved pointing is more accurate than what was typed in.
    solution = result["solution"]
    image_record.center_right_ascension = solution["center_ra"]
    image_record.center_declination = solution["center_dec"]
    image_record.field_of_view = solution["fov_deg"]
    session.commit()

    # Brightest identified stars, with HYG ids for display
    top = sorted(named, key=lambda m: m["magnitude"])[:20]
    hyg = {}
    if top:
        star = stars_tables.star
        for star_id, hyg_id in session.query(star.star_id, star.hyg_id).filter(
                star.star_id.in_([m["star_id"] for m in top])):
            hyg[star_id] = hyg_id
    return {
        "status": "solved",
        "model": f"{MODEL_NAME} v{MODEL_VERSION}",
        "detections": len(detections),
        "identified": len(named),
        "image_confidence": result["stats"]["image_confidence"],
        "fit_error_px": round(result["stats"]["rms_px"] / scale, 2),
        "solution": solution,
        "stars": [{
            "star_id": m["star_id"],
            "hyg_id": hyg.get(m["star_id"]),
            "name": m["name"],
            "magnitude": m["magnitude"],
            "confidence": m["confidence"],
            "x": round(m["x"] / scale, 1),
            "y": round(m["y"] / scale, 1),
        } for m in top],
    }

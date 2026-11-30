import re
import time
from io import BytesIO
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

import numpy as np
from PIL import Image
from astropy.io import fits
from astropy.visualization import (
    AsinhStretch,
    ImageNormalize,
    PercentileInterval,
)
from sqlalchemy import text

from app.databases import stars_engine


# Configuration
MAX_STARS = 50
IMAGE_SIZE = 300
FIELD_OF_VIEW_DEGREES = 0.1
SURVEY = "Digitized Sky Survey"
OUTPUT_DIRECTORY = Path("datasets/star_images")

SKYVIEW_URL = "https://skyview.gsfc.nasa.gov/cgi-bin/images"


def get_stars():
    """Retrieve the brightest named stars with valid coordinates."""

    with stars_engine.connect() as conn:
        return conn.execute(
            text("""
                SELECT star_id, hyg_id, name, right_ascension, declination
                FROM star
                WHERE name IS NOT NULL
                AND right_ascension IS NOT NULL
                AND declination IS NOT NULL
                AND apparent_magnitude IS NOT NULL
                ORDER BY apparent_magnitude ASC
                LIMIT :limit
            """),
            {"limit": MAX_STARS},
        ).mappings().all()


def create_filename(hyg_id, name):
    """Create a filesystem-safe filename."""

    slug = re.sub(r"[^a-zA-Z0-9]+", "_", name).strip("_").lower()

    return f"{hyg_id}_{slug}"


def download_fits(ra, dec):
    """Download a DSS FITS image centered on the supplied coordinates."""

    parameters = {
        "Survey": SURVEY,
        "Position": f"{ra},{dec}",
        "Coordinates": "J2000",
        "Size": str(FIELD_OF_VIEW_DEGREES),
        "Pixels": str(IMAGE_SIZE),
        "Return": "FITS",
    }

    url = f"{SKYVIEW_URL}?{urlencode(parameters)}"

    with urlopen(url, timeout=120) as response:
        image_bytes = response.read()

        content_type = response.headers.get("Content-Type", "")

    if "fits" not in content_type.lower():
        raise ValueError(f"Unexpected response type: {content_type}")

    # Verify that the response is a readable FITS image.
    with fits.open(BytesIO(image_bytes)) as hdul:
        data = hdul[0].data

        if data is None or data.ndim != 2:
            raise ValueError("Downloaded FITS file has no 2D image.")

        if data.shape != (IMAGE_SIZE, IMAGE_SIZE):
            raise ValueError(f"Unexpected image dimensions: {data.shape}")

    return image_bytes


def create_png(fits_path, png_path):
    """Convert the original FITS image into a display-ready PNG."""

    data = fits.getdata(fits_path).astype(np.float32)

    finite_pixels = data[np.isfinite(data)]

    if finite_pixels.size == 0:
        raise ValueError("Image contains no valid pixel values.")

    normalizer = ImageNormalize(
        finite_pixels,
        interval=PercentileInterval(99.5),
        stretch=AsinhStretch(),
    )

    normalized = np.clip(normalizer(data), 0, 1)
    normalized = np.nan_to_num(normalized)

    pixels = (normalized * 255).astype(np.uint8)

    Image.fromarray(pixels).save(png_path)


def image_exists(file_path):
    """Check whether an image is already registered in the database."""

    with stars_engine.connect() as conn:
        return conn.execute(
            text("""
                SELECT image_id
                FROM image
                WHERE file_path = :file_path
            """),
            {"file_path": file_path},
        ).scalar_one_or_none() is not None


def register_image(file_path, star_id, ra, dec):
    """Insert image metadata and associate it with its catalog star."""

    with stars_engine.begin() as conn:
        conn.execute(
            text("""
                INSERT INTO image (
                    file_path,
                    star_id,
                    center_right_ascension,
                    center_declination,
                    field_of_view,
                    upload_time
                )
                VALUES (
                    :file_path,
                    :star_id,
                    :ra,
                    :dec,
                    :field_of_view,
                    CURRENT_TIMESTAMP
                )
            """),
            {
                "file_path": file_path,
                "star_id": star_id,
                "ra": ra,
                "dec": dec,
                "field_of_view": FIELD_OF_VIEW_DEGREES,
            },
        )


def main():
    OUTPUT_DIRECTORY.mkdir(parents=True, exist_ok=True)

    stars = get_stars()

    print(f"Found {len(stars)} stars to process.")
    print(f"Output directory: {OUTPUT_DIRECTORY}")
    print()

    downloaded = 0
    skipped = 0
    failed = 0

    for index, star in enumerate(stars, start=1):
        hyg_id = star["hyg_id"]
        name = star["name"]
        ra = star["right_ascension"]
        dec = star["declination"]

        filename = create_filename(hyg_id, name)

        fits_path = OUTPUT_DIRECTORY / f"{filename}.fits"
        png_path = OUTPUT_DIRECTORY / f"{filename}.png"

        database_path = png_path.as_posix()

        print(f"[{index}/{len(stars)}] {name}")

        if image_exists(database_path):
            print("  Already registered. Skipping.")
            skipped += 1
            continue

        try:
            fits_bytes = download_fits(ra, dec)

            fits_path.write_bytes(fits_bytes)

            create_png(fits_path, png_path)

            register_image(database_path, star["star_id"], ra, dec)

            print("  Downloaded FITS and PNG.")
            downloaded += 1

        except Exception as error:
            print(f"  Failed: {error}")
            failed += 1

        # Avoid sending requests too quickly.
        time.sleep(1)

    print()
    print("Import summary")
    print("--------------------")
    print(f"Downloaded: {downloaded}")
    print(f"Skipped:    {skipped}")
    print(f"Failed:     {failed}")
    print(f"Processed:  {len(stars)}")


if __name__ == "__main__":
    main()
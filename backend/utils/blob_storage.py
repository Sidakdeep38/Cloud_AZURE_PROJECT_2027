"""Upload an image to Azure Blob Storage.

Usage:
    python upload_image.py photo.jpg
    python upload_image.py photo.jpg desserts      (stores it in a folder)
"""

import mimetypes
import logging
import os
import sys
import time
from pathlib import Path
from uuid import UUID
from uuid import uuid4

from azure.core.exceptions import AzureError, ResourceExistsError
from azure.storage.blob import BlobServiceClient, ContentSettings
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_ROOT / ".env", override=True)
logger = logging.getLogger(__name__)


def upload_image(image_path, folder=""):
    """Upload one image under a UUID name and return its ID."""
    path = Path(image_path)
    if not path.is_file():
        logger.warning("Upload rejected; image file does not exist: %s", path)
        raise ValueError(f"File not found: {path}")

    content_type, _ = mimetypes.guess_type(path.name)
    if not content_type or not content_type.startswith("image/"):
        logger.warning("Upload rejected; unsupported image type: %s", path.name)
        raise ValueError(f"Not a recognised image type: {path.name}")

    connection_string = os.getenv("AZURE_STORAGE_CONNECTION_STRING")
    container_name = os.getenv("AZURE_STORAGE_CONTAINER")
    if not connection_string or not container_name:
        logger.error("Azure Blob Storage configuration is incomplete")
        raise ValueError(
            "Set both AZURE_STORAGE_CONNECTION_STRING and "
            "AZURE_STORAGE_CONTAINER in .env"
        )

    folder = folder.strip("/")
    image_id = str(uuid4())
    blob_filename = f"{image_id}{path.suffix.lower()}"
    blob_name = f"{folder}/{blob_filename}" if folder else blob_filename

    started_at = time.perf_counter()
    logger.info(
        "Starting image upload: file=%s container=%s blob=%s content_type=%s size_bytes=%s",
        path.name,
        container_name,
        blob_name,
        content_type,
        path.stat().st_size,
    )
    with BlobServiceClient.from_connection_string(connection_string) as service:
        blob = service.get_blob_client(container_name, blob_name)
        with path.open("rb") as data:
            blob.upload_blob(
                data,
                content_settings=ContentSettings(content_type=content_type),
            )
    elapsed = time.perf_counter() - started_at
    logger.info(
        "Image upload completed: image_id=%s container=%s blob=%s elapsed_seconds=%.2f",
        image_id,
        container_name,
        blob_name,
        elapsed,
    )
    return image_id


def _get_image_blob(image_id):
    try:
        normalized_id = str(UUID(image_id))
    except (ValueError, TypeError, AttributeError) as error:
        raise ValueError("Invalid image ID.") from error

    connection_string = os.getenv("AZURE_STORAGE_CONNECTION_STRING")
    container_name = os.getenv("AZURE_STORAGE_CONTAINER")
    if not connection_string or not container_name:
        raise ValueError(
            "Set both AZURE_STORAGE_CONNECTION_STRING and "
            "AZURE_STORAGE_CONTAINER in .env"
        )

    service = BlobServiceClient.from_connection_string(connection_string)
    container = service.get_container_client(container_name)
    allowed_names = {
        f"{normalized_id}{extension}"
        for extension in (".jpg", ".jpeg", ".png", ".webp")
    }
    matching_name = next(
        (
            item.name
            for item in container.list_blobs(name_starts_with=normalized_id)
            if item.name in allowed_names
        ),
        None,
    )
    if matching_name is None:
        service.close()
        raise FileNotFoundError("Image not found in blob storage.")
    return service, container.get_blob_client(matching_name)


def download_image(image_id, destination):
    """Download a UUID-named image to a local destination."""
    service, blob = _get_image_blob(image_id)
    try:
        target = Path(destination).with_suffix(Path(blob.blob_name).suffix)
        with target.open("wb") as output:
            blob.download_blob().readinto(output)
        logger.info("Downloaded stored image with image_id=%s", image_id)
        return str(target)
    finally:
        service.close()


def delete_image(image_id):
    """Delete a UUID-named image from blob storage."""
    service, blob = _get_image_blob(image_id)
    try:
        blob.delete_blob()
        logger.info("Deleted stored image with image_id=%s", image_id)
    finally:
        service.close()


def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    if len(sys.argv) not in (2, 3):
        logger.error("Invalid command-line arguments")
        sys.exit("Usage: python upload_image.py <image> [folder]")
    try:
        image_id = upload_image(*sys.argv[1:])
    except ResourceExistsError:
        logger.exception("Blob name collision during image upload")
        sys.exit("A file with that name already exists. Rename yours and retry.")
    except (ValueError, AzureError) as error:
        logger.error("Image upload failed: %s", error)
        sys.exit(f"Upload failed: {error}")
    except Exception:
        logger.exception("Unexpected error during image upload")
        sys.exit("Upload failed due to an unexpected error; see logs for details.")
    print(f"Uploaded successfully. Image ID: {image_id}")


if __name__ == "__main__":
    main()

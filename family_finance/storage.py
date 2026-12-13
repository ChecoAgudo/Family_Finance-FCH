import time

from cloudinary.utils import private_download_url


PRIVATE_MEDIA_URL_TTL_SECONDS = 300


def private_media_url(public_id, image_format="jpg", resource_type="image"):
    return private_download_url(
        public_id,
        image_format,
        type="authenticated",
        resource_type=resource_type,
        expires_at=int(time.time()) + PRIVATE_MEDIA_URL_TTL_SECONDS,
        secure=True,
    )


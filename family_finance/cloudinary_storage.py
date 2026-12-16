import os
from pathlib import PurePosixPath

import cloudinary.api
import cloudinary.uploader
from cloudinary_storage.storage import MediaCloudinaryStorage

from .storage import private_media_url

RAW_MEDIA_EXTENSIONS = {".pdf", ".txt", ".docx"}


class AuthenticatedMediaCloudinaryStorage(MediaCloudinaryStorage):
    def _get_resource_type(self, name):
        path = PurePosixPath(name)
        is_receipt = path.parts and path.parts[0] == "recibos"
        return "raw" if is_receipt and path.suffix.lower() in RAW_MEDIA_EXTENSIONS else "image"

    def _upload(self, name, content):
        options = {
            "use_filename": True,
            "resource_type": self._get_resource_type(name),
            "tags": self.TAG,
            "type": "authenticated",
        }
        folder = os.path.dirname(name)
        if folder:
            options["folder"] = folder
        return cloudinary.uploader.upload(content, **options)

    def url(self, name):
        resource_type = self._get_resource_type(name)
        asset = cloudinary.api.resource(
            name,
            resource_type=resource_type,
            type="authenticated",
        )
        return private_media_url(name, asset["format"], resource_type)

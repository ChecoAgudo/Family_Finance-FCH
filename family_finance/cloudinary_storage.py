import os

import cloudinary.api
import cloudinary.uploader
from cloudinary_storage.storage import MediaCloudinaryStorage

from .storage import private_media_url


class AuthenticatedMediaCloudinaryStorage(MediaCloudinaryStorage):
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

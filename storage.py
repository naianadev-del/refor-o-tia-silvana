from django.urls import reverse
from storages.backends.gcloud import GoogleCloudStorage


class ProtectedGoogleCloudStorage(GoogleCloudStorage):
    def url(self, name, parameters=None):
        return reverse("protected_media", kwargs={"file_path": name})

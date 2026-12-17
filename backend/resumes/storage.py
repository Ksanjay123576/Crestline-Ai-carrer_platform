from django.core.files.base import ContentFile
from django.core.files.storage import Storage
from django.utils.deconstruct import deconstructible


@deconstructible
class DatabaseStorage(Storage):
    """
    Keeps uploaded files inside the database instead of on disk.

    Hosts such as Render's free tier wipe the disk on every restart, which
    would delete everyone's resumes. Files here are only ever read back
    through the authenticated download endpoint, never through a public URL.
    """

    def _model(self):
        # Imported lazily so this module can load before apps are ready.
        from .models import StoredFile

        return StoredFile

    def _open(self, name, mode="rb"):
        try:
            stored = self._model().objects.get(name=name)
        except self._model().DoesNotExist:
            raise FileNotFoundError(name) from None

        return ContentFile(bytes(stored.content), name=name)

    def _save(self, name, content):
        content.seek(0)
        data = content.read()

        self._model().objects.update_or_create(
            name=name,
            defaults={"content": data, "size": len(data)},
        )

        return name

    def exists(self, name):
        return self._model().objects.filter(name=name).exists()

    def delete(self, name):
        self._model().objects.filter(name=name).delete()

    def size(self, name):
        try:
            return self._model().objects.values_list("size", flat=True).get(name=name)
        except self._model().DoesNotExist:
            raise FileNotFoundError(name) from None

    def url(self, name):
        raise ValueError(
            "Files are not publicly accessible. Use the download endpoint."
        )

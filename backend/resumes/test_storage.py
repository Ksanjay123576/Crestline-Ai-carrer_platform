from django.core.files.base import ContentFile
from django.test import TestCase

from resumes.models import StoredFile
from resumes.storage import DatabaseStorage


class DatabaseStorageTests(TestCase):

    def setUp(self):
        self.storage = DatabaseStorage()

    def test_save_and_read_back_exact_bytes(self):
        data = bytes(range(256)) * 40

        name = self.storage.save("resumes/1/a.bin", ContentFile(data))

        self.assertEqual(name, "resumes/1/a.bin")
        with self.storage.open(name, "rb") as handle:
            self.assertEqual(handle.read(), data)

    def test_exists_size_and_delete(self):
        name = self.storage.save("resumes/1/b.bin", ContentFile(b"12345"))

        self.assertTrue(self.storage.exists(name))
        self.assertEqual(self.storage.size(name), 5)

        self.storage.delete(name)

        self.assertFalse(self.storage.exists(name))
        self.assertEqual(StoredFile.objects.count(), 0)

    def test_deleting_a_missing_file_is_harmless(self):
        self.storage.delete("resumes/1/nothing.bin")

    def test_opening_a_missing_file_raises_file_not_found(self):
        with self.assertRaises(FileNotFoundError):
            self.storage.open("resumes/1/missing.bin", "rb")

        with self.assertRaises(FileNotFoundError):
            self.storage.size("resumes/1/missing.bin")

    def test_name_clash_gets_a_new_name_instead_of_overwriting(self):
        first = self.storage.save("resumes/1/c.bin", ContentFile(b"one"))
        second = self.storage.save("resumes/1/c.bin", ContentFile(b"two"))

        self.assertNotEqual(first, second)
        with self.storage.open(first, "rb") as handle:
            self.assertEqual(handle.read(), b"one")

    def test_files_have_no_public_url(self):
        with self.assertRaises(ValueError):
            self.storage.url("resumes/1/a.bin")

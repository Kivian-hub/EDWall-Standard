from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from src.exchange._wire import transport


class PublicationTests(TestCase):
    def test_concurrent_directory_publish(self):
        rename = Path.rename
        for winner in (b"same", b"different"):
            with self.subTest(winner=winner), TemporaryDirectory() as root:
                folder = Path(root) / "out"

                def compete(stage, target):
                    target.mkdir()
                    (target / "manifest.json").write_bytes(winner)
                    return rename(stage, target)

                def read(target, project, training):
                    return (target / "manifest.json").read_bytes(), {}

                with patch.object(transport, "read_directory", read), patch.object(Path, "rename", compete):
                    if winner == b"same":
                        transport.write_directory(folder, b"same", {}, "Example", True)
                    else:
                        with self.assertRaisesRegex(transport.ContractError, "IDEMPOTENCY_CONFLICT"):
                            transport.write_directory(folder, b"same", {}, "Example", True)
                self.assertEqual((folder / "manifest.json").read_bytes(), winner)
                self.assertEqual(list(Path(root).iterdir()), [folder])

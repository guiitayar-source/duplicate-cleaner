import hashlib
import os
import threading
from collections import defaultdict


class DuplicateScanner:
    SHORTCUT_EXTENSIONS = {".lnk", ".url", ".desktop", ".webloc"}
    WINDOWS_OFFLINE_ATTRIBUTE = 0x1000
    WINDOWS_RECALL_ON_DATA_ACCESS_ATTRIBUTE = 0x400000

    def __init__(
        self,
        root_dirs,
        update_callback=None,
        finished_callback=None,
        duplicate_callback=None,
        include_extensions=None,
        ignore_extensions=None,
        skip_links=True,
        skip_cloud_placeholders=True,
    ):
        self.root_dirs = root_dirs
        self.update_callback = update_callback  # func(status_text, progress_value)
        self.finished_callback = finished_callback  # func(duplicates_dict)
        self.duplicate_callback = duplicate_callback  # func(hash_value, paths)
        if ignore_extensions is None:
            ignore_extensions = self.SHORTCUT_EXTENSIONS

        self.include_extensions = self._normalize_extensions(include_extensions)
        self.ignore_extensions = self._normalize_extensions(ignore_extensions)
        self.skip_links = skip_links
        self.skip_cloud_placeholders = skip_cloud_placeholders
        self.is_cancelled = False
        self._thread = None

    def start(self):
        self._thread = threading.Thread(target=self._scan_process, daemon=True)
        self._thread.start()

    def cancel(self):
        self.is_cancelled = True

    def _scan_process(self):
        try:
            sizes = defaultdict(list)
            scanned_files = 0
            skipped_files = 0

            if self.update_callback:
                self.update_callback("Varrendo diretórios...", 0.0)

            for root_dir in self.root_dirs:
                if not os.path.exists(root_dir):
                    continue

                for dirpath, dirnames, filenames in os.walk(root_dir):
                    if self.is_cancelled:
                        if self.finished_callback:
                            self.finished_callback({})
                        return

                    dirnames[:] = [
                        dirname
                        for dirname in dirnames
                        if not self._should_skip_directory(os.path.join(dirpath, dirname))
                    ]

                    if self.update_callback:
                        self.update_callback(
                            f"Lendo: {dirpath} ({scanned_files} arquivos, {skipped_files} ignorados)",
                            None,
                        )

                    for filename in filenames:
                        filepath = os.path.join(dirpath, filename)
                        try:
                            if self._should_skip_file(filepath):
                                skipped_files += 1
                                continue

                            size = os.path.getsize(filepath)
                            sizes[size].append(filepath)
                            scanned_files += 1
                        except (OSError, FileNotFoundError):
                            skipped_files += 1

            potential_duplicates = {size: paths for size, paths in sizes.items() if len(paths) > 1}
            total_potential_files = sum(len(paths) for paths in potential_duplicates.values())
            processed_files = 0
            duplicates = {}

            if total_potential_files == 0:
                if self.update_callback:
                    self.update_callback(
                        f"Nenhum candidato encontrado. Arquivos lidos: {scanned_files}. Ignorados: {skipped_files}.",
                        1.0,
                    )
                if self.finished_callback:
                    self.finished_callback({})
                return

            hashes = defaultdict(list)

            for paths in potential_duplicates.values():
                hashes_for_size = defaultdict(list)

                for filepath in paths:
                    if self.is_cancelled:
                        if self.finished_callback:
                            self.finished_callback(duplicates)
                        return

                    try:
                        file_hash = self._calculate_hash(filepath)
                        hashes[file_hash].append(filepath)
                        hashes_for_size[file_hash].append(filepath)
                    except (OSError, FileNotFoundError):
                        skipped_files += 1

                    processed_files += 1
                    if self.update_callback:
                        progress = processed_files / total_potential_files
                        self.update_callback(
                            f"Analisando {processed_files}/{total_potential_files}: {os.path.basename(filepath)}",
                            progress,
                        )

                for hash_value, duplicate_paths in hashes_for_size.items():
                    if len(duplicate_paths) > 1:
                        duplicates[hash_value] = duplicate_paths
                        if self.duplicate_callback:
                            self.duplicate_callback(hash_value, duplicate_paths)

            duplicates = {h: paths for h, paths in hashes.items() if len(paths) > 1}

            if self.update_callback:
                self.update_callback(
                    f"Concluído. Arquivos lidos: {scanned_files}. Ignorados: {skipped_files}.",
                    1.0,
                )

            if self.finished_callback:
                self.finished_callback(duplicates)

        except Exception as e:
            if self.update_callback:
                self.update_callback(f"Erro na varredura: {str(e)}", 0.0)
            if self.finished_callback:
                self.finished_callback({})

    @staticmethod
    def _normalize_extensions(extensions):
        if not extensions:
            return None

        normalized = set()
        for extension in extensions:
            extension = extension.strip().lower()
            if not extension:
                continue
            if not extension.startswith("."):
                extension = f".{extension}"
            normalized.add(extension)
        return normalized

    def _should_skip_file(self, filepath):
        extension = os.path.splitext(filepath)[1].lower()

        if self.include_extensions is not None and extension not in self.include_extensions:
            return True

        if self.ignore_extensions is not None and extension in self.ignore_extensions:
            return True

        if self.skip_links and os.path.islink(filepath):
            return True

        if self.skip_cloud_placeholders and self._is_cloud_placeholder(filepath):
            return True

        return False

    def _should_skip_directory(self, dirpath):
        if self.skip_links and os.path.islink(dirpath):
            return True

        if self.skip_cloud_placeholders and self._is_cloud_placeholder(dirpath):
            return True

        return False

    def _is_cloud_placeholder(self, filepath):
        try:
            attrs = os.stat(filepath).st_file_attributes
        except AttributeError:
            return False
        except OSError:
            return True

        return bool(
            attrs & self.WINDOWS_OFFLINE_ATTRIBUTE
            or attrs & self.WINDOWS_RECALL_ON_DATA_ACCESS_ATTRIBUTE
        )

    def _calculate_hash(self, filepath, chunk_size=1024 * 1024):
        hasher = hashlib.sha256()
        with open(filepath, "rb") as file:
            while True:
                chunk = file.read(chunk_size)
                if not chunk:
                    break
                hasher.update(chunk)
        return hasher.hexdigest()

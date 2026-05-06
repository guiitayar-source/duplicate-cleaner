import os
import hashlib
from collections import defaultdict
import threading

class DuplicateScanner:
    def __init__(self, root_dirs, update_callback=None, finished_callback=None):
        self.root_dirs = root_dirs
        self.update_callback = update_callback  # func(status_text, progress_value)
        self.finished_callback = finished_callback # func(duplicates_dict)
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
            
            # Step 1: Collect files and group by size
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
                    if self.update_callback:
                        self.update_callback(f"Lendo: {dirpath}", None) # Indeterminate progress
                    
                    for filename in filenames:
                        filepath = os.path.join(dirpath, filename)
                        try:
                            # Follow links carefully or just skip. We use default getsize
                            size = os.path.getsize(filepath)
                            # Filter out empty files if needed, but 0-byte duplicates are also duplicates.
                            sizes[size].append(filepath)
                        except (OSError, FileNotFoundError):
                            pass

            # Step 2: Filter unique sizes
            potential_duplicates = {size: paths for size, paths in sizes.items() if len(paths) > 1}
            
            total_potential_files = sum(len(paths) for paths in potential_duplicates.values())
            processed_files = 0
            
            if total_potential_files == 0:
                if self.finished_callback:
                    self.finished_callback({})
                return

            # Step 3: Hash potential duplicates
            hashes = defaultdict(list)
            
            for size, paths in potential_duplicates.items():
                for filepath in paths:
                    if self.is_cancelled:
                        if self.finished_callback:
                            self.finished_callback({})
                        return
                    
                    try:
                        file_hash = self._calculate_hash(filepath)
                        hashes[file_hash].append(filepath)
                    except (OSError, FileNotFoundError):
                        pass
                        
                    processed_files += 1
                    if self.update_callback:
                        progress = processed_files / total_potential_files
                        # Only show filename, not full path, to prevent UI text overflow freezing
                        self.update_callback(f"Analisando: {os.path.basename(filepath)}", progress)

            # Step 4: Final group
            duplicates = {h: paths for h, paths in hashes.items() if len(paths) > 1}
            
            if self.finished_callback:
                self.finished_callback(duplicates)
                
        except Exception as e:
            if self.update_callback:
                self.update_callback(f"Erro na varredura: {str(e)}", 0.0)
            if self.finished_callback:
                self.finished_callback({})

    def _calculate_hash(self, filepath, chunk_size=1024 * 1024): # 1MB chunk
        hasher = hashlib.sha256()
        with open(filepath, 'rb') as f:
            while True:
                chunk = f.read(chunk_size)
                if not chunk:
                    break
                hasher.update(chunk)
        return hasher.hexdigest()

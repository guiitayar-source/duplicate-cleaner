import csv
import os
import queue
from datetime import datetime
from tkinter import filedialog, messagebox

import customtkinter as ctk
import send2trash


# Nord Theme Colors
NORD_BG = "#2E3440"
NORD_FG = "#ECEFF4"
NORD_PRIMARY = "#88C0D0"
NORD_DANGER = "#BF616A"
NORD_SURFACE = "#3B4252"
NORD_SECONDARY_TEXT = "#D8DEE9"

IMAGE_EXTENSIONS = {
    ".jpg",
    ".jpeg",
    ".png",
    ".gif",
    ".webp",
    ".bmp",
    ".tif",
    ".tiff",
    ".heic",
    ".heif",
}

CLOUD_PATH_MARKERS = ("onedrive", "google drive", "googledrive", "gdrive", "dropbox")


class DuplicateHunterUI(ctk.CTkFrame):
    def __init__(self, master, scanner_class):
        super().__init__(master, fg_color=NORD_BG)
        self.master = master
        self.scanner_class = scanner_class
        self.scanner_instance = None

        self.msg_queue = queue.Queue()
        self.duplicates = {}  # hash -> list of files
        self.checkboxes = []  # stores (checkbox_var, hash_value, filepath, checkbox_widget)
        self.group_frames = {}  # hash -> frame
        self.selected_folders = []  # list of paths

        self.scan_profile_var = ctk.StringVar(value="Imagens")
        self.selection_rule_var = ctk.StringVar(value="Não selecionar")
        self.skip_shortcuts_var = ctk.BooleanVar(value=True)
        self.skip_cloud_var = ctk.BooleanVar(value=True)

        self._setup_ui()
        self._check_queue()

    def _setup_ui(self):
        self.pack(fill="both", expand=True, padx=20, pady=20)

        self.title_label = ctk.CTkLabel(
            self,
            text="Caçador de Arquivos Duplicados",
            font=("Inter", 24, "bold"),
            text_color=NORD_FG,
        )
        self.title_label.pack(pady=(0, 20))

        self.folder_mgmt_frame = ctk.CTkFrame(self, fg_color=NORD_SURFACE)
        self.folder_mgmt_frame.pack(fill="x", pady=10)

        self.add_folder_btn = ctk.CTkButton(
            self.folder_mgmt_frame,
            text="+ Adicionar Pasta",
            font=("Inter", 14),
            fg_color=NORD_PRIMARY,
            text_color=NORD_BG,
            hover_color="#81A1C1",
            command=self._add_folder,
        )
        self.add_folder_btn.pack(side="top", padx=10, pady=10, anchor="w")

        self.folder_list_frame = ctk.CTkScrollableFrame(
            self.folder_mgmt_frame,
            fg_color="transparent",
            height=100,
        )
        self.folder_list_frame.pack(fill="x", padx=10, pady=(0, 10))

        self.options_frame = ctk.CTkFrame(self, fg_color=NORD_SURFACE)
        self.options_frame.pack(fill="x", pady=(0, 10))

        profile_label = ctk.CTkLabel(
            self.options_frame,
            text="Perfil",
            text_color=NORD_SECONDARY_TEXT,
            font=("Inter", 11, "bold"),
        )
        profile_label.grid(row=0, column=0, padx=10, pady=(10, 2), sticky="w")

        self.profile_menu = ctk.CTkOptionMenu(
            self.options_frame,
            values=["Imagens", "Todos os arquivos"],
            variable=self.scan_profile_var,
            fg_color=NORD_BG,
            button_color=NORD_PRIMARY,
            text_color=NORD_FG,
        )
        self.profile_menu.grid(row=1, column=0, padx=10, pady=(0, 10), sticky="ew")

        rule_label = ctk.CTkLabel(
            self.options_frame,
            text="Seleção inicial",
            text_color=NORD_SECONDARY_TEXT,
            font=("Inter", 11, "bold"),
        )
        rule_label.grid(row=0, column=1, padx=10, pady=(10, 2), sticky="w")

        self.rule_menu = ctk.CTkOptionMenu(
            self.options_frame,
            values=[
                "Não selecionar",
                "Manter mais antigo",
                "Manter mais recente",
                "Manter caminho mais curto",
                "Manter fora da nuvem",
            ],
            variable=self.selection_rule_var,
            fg_color=NORD_BG,
            button_color=NORD_PRIMARY,
            text_color=NORD_FG,
        )
        self.rule_menu.grid(row=1, column=1, padx=10, pady=(0, 10), sticky="ew")

        self.skip_shortcuts_check = ctk.CTkCheckBox(
            self.options_frame,
            text="Ignorar atalhos e links",
            variable=self.skip_shortcuts_var,
            text_color=NORD_FG,
            fg_color=NORD_PRIMARY,
        )
        self.skip_shortcuts_check.grid(row=1, column=2, padx=10, pady=(0, 10), sticky="w")

        self.skip_cloud_check = ctk.CTkCheckBox(
            self.options_frame,
            text="Pular arquivos somente online",
            variable=self.skip_cloud_var,
            text_color=NORD_FG,
            fg_color=NORD_PRIMARY,
        )
        self.skip_cloud_check.grid(row=1, column=3, padx=10, pady=(0, 10), sticky="w")

        self.options_frame.grid_columnconfigure((0, 1), weight=1)

        self.warning_label = ctk.CTkLabel(
            self,
            text=(
                "Atenção: varrer diretórios de nuvem pode baixar arquivos não cacheados. "
                "Deixe 'Pular arquivos somente online' ligado para reduzir esse risco."
            ),
            text_color=NORD_DANGER,
            font=("Inter", 11, "italic"),
            wraplength=800,
        )
        self.warning_label.pack(fill="x", pady=(0, 10))

        self.actions_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.actions_frame.pack(fill="x", pady=5)

        self.scan_btn = ctk.CTkButton(
            self.actions_frame,
            text="Iniciar Varredura",
            font=("Inter", 14, "bold"),
            fg_color=NORD_PRIMARY,
            text_color=NORD_BG,
            hover_color="#81A1C1",
            command=self._start_scan_from_ui,
        )
        self.scan_btn.pack(side="left", padx=(0, 10))

        self.cancel_btn = ctk.CTkButton(
            self.actions_frame,
            text="Cancelar",
            font=("Inter", 14),
            fg_color=NORD_SURFACE,
            text_color=NORD_FG,
            hover_color="#4C566A",
            command=self._cancel_scan,
            state="disabled",
        )
        self.cancel_btn.pack(side="right")

        self.delete_btn = ctk.CTkButton(
            self.actions_frame,
            text="Mover Selecionados p/ Lixeira",
            font=("Inter", 14, "bold"),
            fg_color=NORD_DANGER,
            text_color=NORD_FG,
            hover_color="#D08770",
            command=self._confirm_delete,
            state="disabled",
        )
        self.delete_btn.pack(side="right", padx=10)

        self.report_btn = ctk.CTkButton(
            self.actions_frame,
            text="Exportar Relatório",
            font=("Inter", 14),
            fg_color=NORD_SURFACE,
            text_color=NORD_FG,
            hover_color="#4C566A",
            command=self._export_report,
            state="disabled",
        )
        self.report_btn.pack(side="right")

        self.status_label = ctk.CTkLabel(self, text="", text_color=NORD_PRIMARY, font=("Inter", 12))
        self.status_label.pack(fill="x", pady=(10, 0))

        self.progress_bar = ctk.CTkProgressBar(self, progress_color=NORD_PRIMARY, fg_color=NORD_SURFACE)
        self.progress_bar.pack(fill="x", pady=10)
        self.progress_bar.set(0)

        self.results_frame = ctk.CTkScrollableFrame(self, fg_color=NORD_SURFACE)
        self.results_frame.pack(fill="both", expand=True, pady=10)

        self._update_folder_list_ui()

    def _update_folder_list_ui(self):
        for widget in self.folder_list_frame.winfo_children():
            widget.destroy()

        if not self.selected_folders:
            lbl = ctk.CTkLabel(
                self.folder_list_frame,
                text="Nenhuma pasta adicionada",
                text_color=NORD_SECONDARY_TEXT,
                font=("Inter", 12),
            )
            lbl.pack(pady=10)
            return

        for path in self.selected_folders:
            item_frame = ctk.CTkFrame(self.folder_list_frame, fg_color="transparent")
            item_frame.pack(fill="x", pady=2)

            lbl = ctk.CTkLabel(item_frame, text=path, text_color=NORD_FG, font=("Inter", 12), anchor="w")
            lbl.pack(side="left", fill="x", expand=True, padx=5)

            rem_btn = ctk.CTkButton(
                item_frame,
                text="Remover",
                width=70,
                height=24,
                font=("Inter", 10),
                fg_color=NORD_SURFACE,
                text_color=NORD_FG,
                hover_color=NORD_DANGER,
                command=lambda p=path: self._remove_folder(p),
            )
            rem_btn.pack(side="right", padx=5)

    def _add_folder(self):
        folder = filedialog.askdirectory(title="Adicionar pasta para varredura")
        if folder and folder not in self.selected_folders:
            self.selected_folders.append(folder)
            self._update_folder_list_ui()

    def _remove_folder(self, path):
        if path in self.selected_folders:
            self.selected_folders.remove(path)
            self._update_folder_list_ui()

    def _start_scan_from_ui(self):
        if not self.selected_folders:
            messagebox.showwarning("Aviso", "Por favor, adicione pelo menos uma pasta para varrer.")
            return
        self._start_scan(self.selected_folders)

    def _start_scan(self, folders):
        self.progress_bar.set(0)
        self.status_label.configure(text="Iniciando varredura...")
        self.add_folder_btn.configure(state="disabled")
        self.scan_btn.configure(state="disabled")
        self.cancel_btn.configure(state="normal")
        self.delete_btn.configure(state="disabled")
        self.report_btn.configure(state="disabled")
        self.checkboxes.clear()
        self.group_frames.clear()
        self.duplicates = {}

        for widget in self.results_frame.winfo_children():
            widget.destroy()

        include_extensions = IMAGE_EXTENSIONS if self.scan_profile_var.get() == "Imagens" else None
        ignore_extensions = self.scanner_class.SHORTCUT_EXTENSIONS if self.skip_shortcuts_var.get() else set()

        self.scanner_instance = self.scanner_class(
            root_dirs=folders,
            update_callback=self._on_scan_update,
            finished_callback=self._on_scan_finished,
            duplicate_callback=self._on_duplicate_found,
            include_extensions=include_extensions,
            ignore_extensions=ignore_extensions,
            skip_links=self.skip_shortcuts_var.get(),
            skip_cloud_placeholders=self.skip_cloud_var.get(),
        )
        self.scanner_instance.start()

    def _cancel_scan(self):
        if self.scanner_instance:
            self.scanner_instance.cancel()
            self.status_label.configure(text="Cancelando...")

    def _on_scan_update(self, status, progress):
        self.msg_queue.put(("update", (status, progress)))

    def _on_duplicate_found(self, hash_value, paths):
        self.msg_queue.put(("duplicate", (hash_value, paths)))

    def _on_scan_finished(self, duplicates):
        self.msg_queue.put(("finished", duplicates))

    def _check_queue(self):
        try:
            while True:
                msg_type, data = self.msg_queue.get_nowait()
                if msg_type == "update":
                    self._handle_progress_update(*data)
                elif msg_type == "duplicate":
                    hash_value, paths = data
                    self._add_duplicate_group(hash_value, paths)
                elif msg_type == "finished":
                    self._handle_scan_finished(data)
        except queue.Empty:
            pass
        finally:
            self.master.after(100, self._check_queue)

    def _handle_progress_update(self, status, progress):
        self.status_label.configure(text=status)
        if progress is not None:
            if self.progress_bar.cget("mode") == "indeterminate":
                self.progress_bar.stop()
                self.progress_bar.configure(mode="determinate")
            self.progress_bar.set(progress)
        else:
            if self.progress_bar.cget("mode") == "determinate":
                self.progress_bar.configure(mode="indeterminate")
                self.progress_bar.start()

    def _handle_scan_finished(self, duplicates):
        if self.progress_bar.cget("mode") == "indeterminate":
            self.progress_bar.stop()
            self.progress_bar.configure(mode="determinate")
        self.progress_bar.set(1.0)

        for hash_value, paths in duplicates.items():
            if hash_value not in self.group_frames:
                self._add_duplicate_group(hash_value, paths)

        if self.scanner_instance and self.scanner_instance.is_cancelled:
            self.status_label.configure(text="Varredura cancelada!")
        else:
            self.status_label.configure(text="Varredura concluída!")

        self.add_folder_btn.configure(state="normal")
        self.scan_btn.configure(state="normal")
        self.cancel_btn.configure(state="disabled")

        if not self.duplicates:
            lbl = ctk.CTkLabel(self.results_frame, text="Nenhum arquivo duplicado encontrado.", text_color=NORD_FG)
            lbl.pack(pady=20)

    def _add_duplicate_group(self, hash_value, paths):
        if hash_value in self.group_frames:
            return

        self.duplicates[hash_value] = paths
        self.delete_btn.configure(state="normal")
        self.report_btn.configure(state="normal")

        group_frame = ctk.CTkFrame(self.results_frame, fg_color=NORD_BG)
        group_frame.pack(fill="x", padx=5, pady=5)
        self.group_frames[hash_value] = group_frame

        try:
            size_mb = os.path.getsize(paths[0]) / (1024 * 1024)
        except OSError:
            size_mb = 0

        header_lbl = ctk.CTkLabel(
            group_frame,
            text=f"Duplicados ({len(paths)} arquivos) - Tamanho único: {size_mb:.2f} MB",
            font=("Inter", 12, "bold"),
            text_color=NORD_PRIMARY,
            anchor="w",
        )
        header_lbl.pack(fill="x", padx=10, pady=(5, 2))

        keep_index = self._choose_keep_index(paths)
        if keep_index is not None:
            keep_lbl = ctk.CTkLabel(
                group_frame,
                text=f"Mantendo: {paths[keep_index]}",
                text_color=NORD_SECONDARY_TEXT,
                font=("Inter", 11),
                anchor="w",
            )
            keep_lbl.pack(fill="x", padx=10, pady=(0, 4))

        for index, path in enumerate(paths):
            selected = False if keep_index is None else index != keep_index
            cb_var = ctk.BooleanVar(value=selected)
            cb = ctk.CTkCheckBox(
                group_frame,
                text=path,
                variable=cb_var,
                text_color=NORD_FG,
                fg_color=NORD_DANGER,
                hover_color="#D08770",
            )
            cb.pack(fill="x", padx=20, pady=2, anchor="w")
            self.checkboxes.append((cb_var, hash_value, path, cb))

    def _choose_keep_index(self, paths):
        rule = self.selection_rule_var.get()
        if rule == "Não selecionar":
            return None

        if rule == "Manter mais antigo":
            return self._best_path_index(paths, lambda path: self._safe_mtime(path), reverse=False)

        if rule == "Manter mais recente":
            return self._best_path_index(paths, lambda path: self._safe_mtime(path), reverse=True)

        if rule == "Manter caminho mais curto":
            return self._best_path_index(paths, lambda path: len(path), reverse=False)

        if rule == "Manter fora da nuvem":
            return self._best_path_index(
                paths,
                lambda path: (self._is_cloud_path(path), len(path)),
                reverse=False,
            )

        return None

    @staticmethod
    def _best_path_index(paths, key_func, reverse=False):
        ranked = sorted(enumerate(paths), key=lambda item: key_func(item[1]), reverse=reverse)
        return ranked[0][0] if ranked else None

    @staticmethod
    def _safe_mtime(path):
        try:
            return os.path.getmtime(path)
        except OSError:
            return 0

    @staticmethod
    def _is_cloud_path(path):
        lower_path = path.lower()
        return any(marker in lower_path for marker in CLOUD_PATH_MARKERS)

    def _confirm_delete(self):
        files_to_delete = [path for cb_var, _, path, _ in self.checkboxes if cb_var.get()]

        if not files_to_delete:
            messagebox.showinfo("Aviso", "Nenhum arquivo selecionado para exclusão.")
            return

        unsafe_groups = self._groups_fully_selected()
        if unsafe_groups:
            messagebox.showerror(
                "Seleção insegura",
                "Há grupos em que todos os arquivos foram selecionados. Deixe pelo menos uma cópia desmarcada.",
            )
            return

        dialog = ctk.CTkToplevel(self.master)
        dialog.title("Confirmar Exclusão")
        dialog.geometry("600x400")
        dialog.configure(fg_color=NORD_BG)
        dialog.attributes("-topmost", True)
        dialog.grab_set()

        lbl = ctk.CTkLabel(
            dialog,
            text=f"Tem certeza que deseja mover {len(files_to_delete)} arquivos para a lixeira?",
            font=("Inter", 16, "bold"),
            text_color=NORD_FG,
        )
        lbl.pack(pady=10)

        scroll = ctk.CTkScrollableFrame(dialog, fg_color=NORD_SURFACE)
        scroll.pack(fill="both", expand=True, padx=20, pady=10)

        for path in files_to_delete:
            plbl = ctk.CTkLabel(scroll, text=path, text_color=NORD_FG, anchor="w", justify="left")
            plbl.pack(fill="x")

        btn_frame = ctk.CTkFrame(dialog, fg_color="transparent")
        btn_frame.pack(fill="x", pady=10)

        def on_confirm():
            dialog.destroy()
            self._execute_delete(files_to_delete)

        def on_cancel():
            dialog.destroy()

        confirm_btn = ctk.CTkButton(
            btn_frame,
            text="Sim, Mover para Lixeira",
            fg_color=NORD_DANGER,
            hover_color="#D08770",
            command=on_confirm,
        )
        confirm_btn.pack(side="left", expand=True, padx=10)

        cancel_btn = ctk.CTkButton(
            btn_frame,
            text="Cancelar",
            fg_color=NORD_SURFACE,
            hover_color="#4C566A",
            command=on_cancel,
        )
        cancel_btn.pack(side="right", expand=True, padx=10)

    def _groups_fully_selected(self):
        selected_by_hash = {}
        total_by_hash = {}

        for cb_var, hash_value, _, _ in self.checkboxes:
            total_by_hash[hash_value] = total_by_hash.get(hash_value, 0) + 1
            if cb_var.get():
                selected_by_hash[hash_value] = selected_by_hash.get(hash_value, 0) + 1

        return [
            hash_value
            for hash_value, total in total_by_hash.items()
            if total > 0 and selected_by_hash.get(hash_value, 0) >= total
        ]

    def _execute_delete(self, files_to_delete):
        deleted_count = 0
        error_count = 0
        errors = []

        for path in files_to_delete:
            try:
                abs_path = os.path.abspath(os.path.normpath(path))
                if os.path.exists(abs_path):
                    send2trash.send2trash(abs_path)
                    deleted_count += 1
                else:
                    error_count += 1
                    errors.append(f"Não encontrado: {path}")
            except Exception as e:
                print(f"Erro ao mover para a lixeira {path}: {e}")
                error_count += 1
                errors.append(f"{os.path.basename(path)}: {str(e)}")

        if errors:
            error_msg = "\n".join(errors[:10])
            if len(errors) > 10:
                error_msg += "\n..."
            messagebox.showerror("Erros na Exclusão", f"Ocorreram erros ao excluir alguns arquivos:\n\n{error_msg}")

        messagebox.showinfo(
            "Resultado",
            f"Concluído!\n{deleted_count} arquivos movidos para a lixeira.\n{error_count} erros.",
        )

        for _, _, path, cb_widget in self.checkboxes:
            if path in files_to_delete and not os.path.exists(path):
                cb_widget.pack_forget()

    def _export_report(self):
        if not self.duplicates:
            messagebox.showinfo("Aviso", "Nenhum duplicado encontrado para exportar.")
            return

        default_name = f"duplicados_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        report_path = filedialog.asksaveasfilename(
            title="Salvar relatório",
            defaultextension=".csv",
            initialfile=default_name,
            filetypes=[("CSV", "*.csv")],
        )
        if not report_path:
            return

        selected = {(hash_value, path) for cb_var, hash_value, path, _ in self.checkboxes if cb_var.get()}

        try:
            with open(report_path, "w", newline="", encoding="utf-8-sig") as csvfile:
                writer = csv.writer(csvfile)
                writer.writerow(["hash", "tamanho_bytes", "selecionado_para_lixeira", "arquivo"])
                for hash_value, paths in self.duplicates.items():
                    for path in paths:
                        try:
                            size = os.path.getsize(path)
                        except OSError:
                            size = ""
                        writer.writerow([hash_value, size, (hash_value, path) in selected, path])
        except OSError as e:
            messagebox.showerror("Erro ao exportar", str(e))
            return

        messagebox.showinfo("Relatório", f"Relatório salvo em:\n{report_path}")

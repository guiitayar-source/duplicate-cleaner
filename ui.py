import customtkinter as ctk
from tkinter import filedialog, messagebox
import send2trash
import queue
import os

# Nord Theme Colors
NORD_BG = "#2E3440"
NORD_FG = "#ECEFF4"
NORD_PRIMARY = "#88C0D0"
NORD_DANGER = "#BF616A"
NORD_SURFACE = "#3B4252"
NORD_SECONDARY_TEXT = "#D8DEE9"

class DuplicateHunterUI(ctk.CTkFrame):
    def __init__(self, master, scanner_class):
        super().__init__(master, fg_color=NORD_BG)
        self.master = master
        self.scanner_class = scanner_class
        self.scanner_instance = None
        
        self.msg_queue = queue.Queue()
        self.duplicates = {} # hash -> list of files
        self.checkboxes = [] # stores (checkbox_var, filepath, checkbox_widget)
        self.selected_folders = [] # list of paths
        
        self._setup_ui()
        self._check_queue()

    def _setup_ui(self):
        self.pack(fill="both", expand=True, padx=20, pady=20)
        
        # Header
        self.title_label = ctk.CTkLabel(self, text="Caçador de Arquivos Duplicados", font=("Inter", 24, "bold"), text_color=NORD_FG)
        self.title_label.pack(pady=(0, 20))
        
        # Controls - Folder Selection
        self.folder_mgmt_frame = ctk.CTkFrame(self, fg_color=NORD_SURFACE)
        self.folder_mgmt_frame.pack(fill="x", pady=10)
        
        self.add_folder_btn = ctk.CTkButton(self.folder_mgmt_frame, text="+ Adicionar Pasta", font=("Inter", 14), 
                                           fg_color=NORD_PRIMARY, text_color=NORD_BG, hover_color="#81A1C1",
                                           command=self._add_folder)
        self.add_folder_btn.pack(side="top", padx=10, pady=10, anchor="w")
        
        self.folder_list_frame = ctk.CTkScrollableFrame(self.folder_mgmt_frame, fg_color="transparent", height=100)
        self.folder_list_frame.pack(fill="x", padx=10, pady=(0, 10))
        
        # Cloud Warning
        self.warning_label = ctk.CTkLabel(self, text="Atenção: Varrer diretórios de nuvem (OneDrive/Gdrive) forçará o download temporário dos arquivos não cacheados.", 
                                         text_color=NORD_DANGER, font=("Inter", 11, "italic"), wraplength=800)
        self.warning_label.pack(fill="x", pady=(0, 10))

        # Action Buttons
        self.actions_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.actions_frame.pack(fill="x", pady=5)
        
        self.scan_btn = ctk.CTkButton(self.actions_frame, text="Iniciar Varredura", font=("Inter", 14, "bold"), 
                                      fg_color=NORD_PRIMARY, text_color=NORD_BG, hover_color="#81A1C1",
                                      command=self._start_scan_from_ui)
        self.scan_btn.pack(side="left", padx=(0, 10))
        
        self.cancel_btn = ctk.CTkButton(self.actions_frame, text="Cancelar", font=("Inter", 14), 
                                        fg_color=NORD_SURFACE, text_color=NORD_FG, hover_color="#4C566A",
                                        command=self._cancel_scan, state="disabled")
        self.cancel_btn.pack(side="right")
        
        self.delete_btn = ctk.CTkButton(self.actions_frame, text="Mover Selecionados p/ Lixeira", font=("Inter", 14, "bold"), 
                                        fg_color=NORD_DANGER, text_color=NORD_FG, hover_color="#D08770",
                                        command=self._confirm_delete, state="disabled")
        self.delete_btn.pack(side="right", padx=10)
        
        # Progress
        self.status_label = ctk.CTkLabel(self, text="", text_color=NORD_PRIMARY, font=("Inter", 12))
        self.status_label.pack(fill="x", pady=(10, 0))
        
        self.progress_bar = ctk.CTkProgressBar(self, progress_color=NORD_PRIMARY, fg_color=NORD_SURFACE)
        self.progress_bar.pack(fill="x", pady=10)
        self.progress_bar.set(0)
        
        # Results area
        self.results_frame = ctk.CTkScrollableFrame(self, fg_color=NORD_SURFACE)
        self.results_frame.pack(fill="both", expand=True, pady=10)
        
        self._update_folder_list_ui()

    def _update_folder_list_ui(self):
        for widget in self.folder_list_frame.winfo_children():
            widget.destroy()
            
        if not self.selected_folders:
            lbl = ctk.CTkLabel(self.folder_list_frame, text="Nenhuma pasta adicionada", text_color=NORD_SECONDARY_TEXT, font=("Inter", 12))
            lbl.pack(pady=10)
            return
            
        for path in self.selected_folders:
            item_frame = ctk.CTkFrame(self.folder_list_frame, fg_color="transparent")
            item_frame.pack(fill="x", pady=2)
            
            lbl = ctk.CTkLabel(item_frame, text=path, text_color=NORD_FG, font=("Inter", 12), anchor="w")
            lbl.pack(side="left", fill="x", expand=True, padx=5)
            
            rem_btn = ctk.CTkButton(item_frame, text="Remover", width=70, height=24, font=("Inter", 10),
                                   fg_color=NORD_SURFACE, text_color=NORD_FG, hover_color=NORD_DANGER,
                                   command=lambda p=path: self._remove_folder(p))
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
        # Reset UI
        self.progress_bar.set(0)
        self.status_label.configure(text="Iniciando varredura...")
        self.add_folder_btn.configure(state="disabled")
        self.scan_btn.configure(state="disabled")
        self.cancel_btn.configure(state="normal")
        self.delete_btn.configure(state="disabled")
        self.checkboxes.clear()
        
        for widget in self.results_frame.winfo_children():
            widget.destroy()
            
        # Start Scanner
        self.scanner_instance = self.scanner_class(
            root_dirs=folders,
            update_callback=self._on_scan_update,
            finished_callback=self._on_scan_finished
        )
        self.scanner_instance.start()

    def _cancel_scan(self):
        if self.scanner_instance:
            self.scanner_instance.cancel()
            self.status_label.configure(text="Cancelando...")

    def _on_scan_update(self, status, progress):
        self.msg_queue.put(("update", (status, progress)))

    def _on_scan_finished(self, duplicates):
        self.msg_queue.put(("finished", duplicates))

    def _check_queue(self):
        try:
            while True:
                msg_type, data = self.msg_queue.get_nowait()
                if msg_type == "update":
                    status, progress = data
                    self.status_label.configure(text=status)
                    if progress is not None:
                        if self.progress_bar.cget("mode") == "indeterminate":
                            self.progress_bar.configure(mode="determinate")
                        self.progress_bar.set(progress)
                    else:
                        if self.progress_bar.cget("mode") == "determinate":
                            self.progress_bar.configure(mode="indeterminate")
                            self.progress_bar.start()
                
                elif msg_type == "finished":
                    if self.progress_bar.cget("mode") == "indeterminate":
                        self.progress_bar.stop()
                        self.progress_bar.configure(mode="determinate")
                    self.progress_bar.set(1.0)
                    
                    if self.scanner_instance and self.scanner_instance.is_cancelled:
                        self.status_label.configure(text="Varredura cancelada!")
                    else:
                        self.status_label.configure(text="Varredura concluída!")
                        
                    self.add_folder_btn.configure(state="normal")
                    self.scan_btn.configure(state="normal")
                    self.cancel_btn.configure(state="disabled")
                    self._display_results(data)
        except queue.Empty:
            pass
        finally:
            self.master.after(100, self._check_queue)

    def _display_results(self, duplicates):
        self.duplicates = duplicates
        if not duplicates:
            lbl = ctk.CTkLabel(self.results_frame, text="Nenhum arquivo duplicado encontrado.", text_color=NORD_FG)
            lbl.pack(pady=20)
            return

        self.delete_btn.configure(state="normal")
        
        for hash_val, paths in duplicates.items():
            group_frame = ctk.CTkFrame(self.results_frame, fg_color=NORD_BG)
            group_frame.pack(fill="x", padx=5, pady=5)
            
            # Group header with total size
            size_mb = os.path.getsize(paths[0]) / (1024 * 1024)
            header_lbl = ctk.CTkLabel(group_frame, text=f"Duplicados ({len(paths)} arquivos) - Tamanho único: {size_mb:.2f} MB", 
                                      font=("Inter", 12, "bold"), text_color=NORD_PRIMARY, anchor="w")
            header_lbl.pack(fill="x", padx=10, pady=(5, 2))
            
            # Checkboxes for files. By default, leave the first one unchecked and check the rest
            for i, path in enumerate(paths):
                cb_var = ctk.BooleanVar(value=(i != 0))
                cb = ctk.CTkCheckBox(group_frame, text=path, variable=cb_var, 
                                     text_color=NORD_FG, fg_color=NORD_DANGER, hover_color="#D08770")
                cb.pack(fill="x", padx=20, pady=2, anchor="w")
                self.checkboxes.append((cb_var, path, cb))

    def _confirm_delete(self):
        files_to_delete = [path for cb_var, path, cb_widget in self.checkboxes if cb_var.get()]
        
        if not files_to_delete:
            messagebox.showinfo("Aviso", "Nenhum arquivo selecionado para exclusão.")
            return
            
        # Create a custom confirmation dialog to show files
        dialog = ctk.CTkToplevel(self.master)
        dialog.title("Confirmar Exclusão")
        dialog.geometry("600x400")
        dialog.configure(fg_color=NORD_BG)
        dialog.attributes("-topmost", True)
        dialog.grab_set() # Make it modal
        
        lbl = ctk.CTkLabel(dialog, text=f"Tem certeza que deseja mover {len(files_to_delete)} arquivos para a lixeira?", 
                           font=("Inter", 16, "bold"), text_color=NORD_FG)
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
            
        confirm_btn = ctk.CTkButton(btn_frame, text="Sim, Mover para Lixeira", fg_color=NORD_DANGER, hover_color="#D08770", command=on_confirm)
        confirm_btn.pack(side="left", expand=True, padx=10)
        
        cancel_btn = ctk.CTkButton(btn_frame, text="Cancelar", fg_color=NORD_SURFACE, hover_color="#4C566A", command=on_cancel)
        cancel_btn.pack(side="right", expand=True, padx=10)

    def _execute_delete(self, files_to_delete):
        deleted_count = 0
        error_count = 0
        errors = []
        
        for path in files_to_delete:
            try:
                # Normalize path for Windows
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
            error_msg = "\n".join(errors[:10]) # Limit to 10 errors
            if len(errors) > 10:
                error_msg += "\n..."
            messagebox.showerror("Erros na Exclusão", f"Ocorreram erros ao excluir alguns arquivos:\n\n{error_msg}")
            
        messagebox.showinfo("Resultado", f"Concluído!\n{deleted_count} arquivos movidos para a lixeira.\n{error_count} erros.")
        
        # Remove deleted widgets from UI visually
        for cb_var, path, cb_widget in self.checkboxes:
            if path in files_to_delete and not os.path.exists(path):
                cb_widget.pack_forget()

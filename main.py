import customtkinter as ctk
from ui import DuplicateHunterUI
from scanner import DuplicateScanner

def main():
    # Nord Theme Configuration Base
    ctk.set_appearance_mode("dark")
    ctk.set_default_color_theme("blue")
    
    root = ctk.CTk()
    root.title("Caçador de Arquivos Duplicados")
    root.geometry("900x650")
    root.configure(fg_color="#2E3440") # NORD_BG
    
    app = DuplicateHunterUI(master=root, scanner_class=DuplicateScanner)
    
    root.mainloop()

if __name__ == "__main__":
    main()

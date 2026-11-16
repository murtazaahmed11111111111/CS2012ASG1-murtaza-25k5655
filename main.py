
import os
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from backend import FinPayEngine, FileLoadError, ExportError


class FinPayApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("FinPay - Transaction Manager")
        self.geometry("950x600")

        style = ttk.Style(self)
        style.theme_use('clam')

        self.engine = FinPayEngine() 

        self.status_bar = ttk.Label(self, text="Ready", relief="sunken", anchor="w")
        self.status_bar.pack(side="bottom", fill="x")

        container = tk.Frame(self)
        container.pack(side="top", fill="both", expand=True)
        container.grid_rowconfigure(0, weight=1)
        container.grid_columnconfigure(0, weight=1)
        self.frames = {}
        for F in (WelcomeScreen, UploadScreen, DashboardScreen):
            page_name = F.__name__
            frame = F(parent=container, controller=self)
            self.frames[page_name] = frame
            frame.grid(row=0, column=0, sticky="nsew")

        self.show_frame("WelcomeScreen")

    def show_frame(self, page_name):
        self.frames[page_name].tkraise()

    def set_status(self, text):
        self.status_bar.config(text=text)


class WelcomeScreen(tk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent)
        self.controller = controller
        self.grid_rowconfigure(0, weight=1)
        self.grid_rowconfigure(3, weight=1)
        self.grid_columnconfigure(0, weight=1)

        ttk.Label(self, text="Welcome to FinPay - Transaction Manager",
                  font=("Helvetica", 18, "bold")).grid(row=1, column=0, pady=10)
        ttk.Label(self, text="Internal Finance Department Portal",
                  font=("Helvetica", 12), foreground="gray").grid(row=2, column=0, pady=5)
        ttk.Button(self, text="Get Started", command=self.go_to_upload
                   ).grid(row=3, column=0, sticky="n", pady=20)

    def go_to_upload(self):
        self.controller.set_status("Waiting for file selection")
        self.controller.show_frame("UploadScreen")


class UploadScreen(tk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent)
        self.controller = controller
        self.filepath = ""

        ttk.Label(self, text="Load Transaction Data", font=("Helvetica", 18, "bold")
                  ).pack(anchor="w", padx=20, pady=(20, 10))

        file_frame = ttk.LabelFrame(self, text="Transaction File", padding=15)
        file_frame.pack(fill="x", padx=20)
        ttk.Label(file_frame, text="Browse to select a file. Supported formats: .csv, .json only."
                  ).pack(anchor="w", pady=5)

        self.entry_file = ttk.Entry(file_frame)
        self.entry_file.insert(0, "No file selected.")
        self.entry_file.config(state="readonly")
        self.entry_file.pack(fill="x", pady=5)
        btn_frame = ttk.Frame(file_frame)
        btn_frame.pack(anchor="w", pady=5)

        ttk.Button(btn_frame, text="Browse File", command=self.browse_file).pack(side="left")
        self.btn_load = ttk.Button(btn_frame, text="Load Data", command=self.load_data,
                                   state="disabled")
        self.btn_load.pack(side="left", padx=10)
        ttk.Button(btn_frame, text="Back",
                   command=lambda: controller.show_frame("WelcomeScreen")).pack(side="left")

    def browse_file(self):
        filename = filedialog.askopenfilename(
            title="Select Transaction File",
            filetypes=(("Data Files", "*.csv *.json"), ("All Files", "*.*"))
        )
        if filename:
            self.filepath = filename
            self.entry_file.config(state="normal")
            self.entry_file.delete(0, tk.END)
            self.entry_file.insert(0, filename)
            self.entry_file.config(state="readonly")
            self.btn_load.config(state="normal")

        
            self.controller.set_status("File selected: " + os.path.basename(filename))

    def load_data(self):
        engine = self.controller.engine
        try:

            loaded, skipped = engine.load_file(self.filepath)
        except FileLoadError as e:   
            messagebox.showerror("Error", f"Could not load file:\n{e}")
            self.controller.set_status("Load failed")
            return
        if loaded == 0:
            messagebox.showwarning("No valid records",
                                   f"The file has no valid transactions.\n"
                                   f"{skipped} invalid rows skipped.")
            self.controller.set_status("No valid records found")
            return

        messagebox.showinfo("Data Loaded",
                            f"{loaded} transactions loaded.\n{skipped} invalid rows skipped.")
        self.controller.set_status("Data loaded successfully")
        self.controller.frames["DashboardScreen"].setup_dashboard()
        self.controller.show_frame("DashboardScreen")


class DashboardScreen(tk.Frame):
    def __init__(self, parent, controller):
        super().__init__(parent)
        self.controller = controller

        ttk.Label(self, text="Transaction Dashboard", font=("Helvetica", 18, "bold")
                  ).pack(anchor="w", padx=20, pady=(15, 5))

        filter_frame = ttk.Frame(self, padding=(20, 5))
        filter_frame.pack(side="top", fill="x")

        ttk.Label(filter_frame, text="Filter by:").grid(row=1, column=0, padx=(0, 10))

        ttk.Label(filter_frame, text="City").grid(row=0, column=1, sticky="w")
        self.cb_city = ttk.Combobox(filter_frame, values=["All"], state="readonly", width=12)
        self.cb_city.grid(row=1, column=1, padx=5)

        ttk.Label(filter_frame, text="Date").grid(row=0, column=2, sticky="w")
        self.cb_date = ttk.Combobox(filter_frame, values=["All"], state="readonly", width=12)
        self.cb_date.grid(row=1, column=2, padx=5)

        ttk.Label(filter_frame, text="Time").grid(row=0, column=3, sticky="w")
        self.cb_time = ttk.Combobox(filter_frame, values=["All"], state="readonly", width=10)
        self.cb_time.grid(row=1, column=3, padx=5)

        ttk.Label(filter_frame, text="Type").grid(row=0, column=4, sticky="w")
        self.cb_type = ttk.Combobox(filter_frame, values=["All", "Credit", "Debit"],
                                    state="readonly", width=8)
        self.cb_type.grid(row=1, column=4, padx=5)

        ttk.Button(filter_frame, text="Apply Filters", command=self.apply_filters
                   ).grid(row=1, column=5, padx=(15, 5))
        ttk.Button(filter_frame, text="Clear Filters", command=self.clear_filters
                   ).grid(row=1, column=6, padx=5)
        ttk.Button(filter_frame, text="Revert Last Filter", command=self.revert_filter
                   ).grid(row=1, column=7, padx=5)
        bottom_frame = ttk.Frame(self, padding=20)
        bottom_frame.pack(side="bottom", fill="x")

        self.lbl_total = ttk.Label(bottom_frame, text="Total Records: 0")
        self.lbl_total.pack(side="left")

        ttk.Button(bottom_frame, text="Export CSV", command=self.export_data).pack(side="right")
        ttk.Button(bottom_frame, text="Back to Upload",
                   command=lambda: controller.show_frame("UploadScreen")
                   ).pack(side="right", padx=10)

        table_frame = ttk.Frame(self)
        table_frame.pack(side="top", fill="both", expand=True, padx=20, pady=10)

        columns = ("City", "Date", "Time", "Type", "Amount", "Status")
        self.tree = ttk.Treeview(table_frame, columns=columns, show="headings", height=15)
        for col in columns:
            self.tree.heading(col, text=col)
            self.tree.column(col, width=120, anchor="center")
        scrollbar = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

    def setup_dashboard(self):
        engine = self.controller.engine
        self.cb_city.config(values=engine.get_city_options())
        self.cb_date.config(values=engine.get_date_options())
        self.cb_time.config(values=engine.get_time_options())
        self.set_dropdowns(engine.current_filter)
        self.refresh_table()

    def set_dropdowns(self, state):

        city, date, hour, tx_type = state
        self.cb_city.set(city)
        self.cb_date.set(date)
        self.cb_time.set(hour)
        self.cb_type.set(tx_type)

    def refresh_table(self):
        engine = self.controller.engine
        for row in self.tree.get_children():
            self.tree.delete(row)

        for t in engine.filtered:
            formatted_amount = f"Rs. {t.amount:,.2f}"
            self.tree.insert("", tk.END, values=(t.city, t.date, t.time, t.type_name,
                                                 formatted_amount, t.status))
        self.lbl_total.config(
            text=f"Total Records: {len(engine.transactions)}   |   "
                 f"Showing: {len(engine.filtered)}   |   "
                 f"Net: Rs. {engine.filtered_net_amount():,.2f}")

    def apply_filters(self):
        self.controller.engine.apply_filters(
            self.cb_city.get(), self.cb_date.get(),
            self.cb_time.get(), self.cb_type.get()
        )
        self.refresh_table()
        self.controller.set_status("Filters applied")

    def clear_filters(self):
        self.controller.engine.clear_filters()
        self.set_dropdowns(self.controller.engine.current_filter)
        self.refresh_table()
        self.controller.set_status("Filters cleared")

    def revert_filter(self):
        restored = self.controller.engine.revert_last_filter()
        if restored is None:
            messagebox.showinfo("Revert", "No previous filter to go back to.")
            return

        self.set_dropdowns(restored)
        self.refresh_table()
        self.controller.set_status("Reverted to previous filter")

    def export_data(self):
        try:
            csv_path, log_path = self.controller.engine.export()
        except ExportError as e:
            messagebox.showwarning("Export Failed", str(e))
            return
        messagebox.showinfo("Export Successful",
                            f"Saved transactions to:\n{csv_path}\n\n"
                            f"Audit log saved to:\n{log_path}")
        self.controller.set_status("Data exported successfully")


if __name__ == "__main__":
    app = FinPayApp()
    app.mainloop()

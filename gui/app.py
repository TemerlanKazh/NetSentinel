import csv
import json
import threading
import tkinter as tk
from tkinter import ttk, scrolledtext, filedialog, messagebox

import matplotlib
matplotlib.use("TkAgg")
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
from matplotlib.figure import Figure

from checker.http_checker import check_url, validate_url, Status


class NetSentinelApp:
    """Main GUI application for the HTTP checker."""

    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("NetSentinel — HTTP Checker")
        self.root.geometry("860x620")
        self.root.minsize(700, 500)

        self._build_ui()
        self._active_threads: list[threading.Thread] = []

    # ── UI Construction ─────────────────────────────────────────────

    def _build_ui(self):
        # Top frame — URL input
        top = ttk.Frame(self.root, padding=8)
        top.pack(fill=tk.X)

        ttk.Label(top, text="URLs:").pack(side=tk.LEFT, anchor=tk.N)
        # Replacing simple Entry with ScrolledText to allow multiple URLs
        self.url_text = scrolledtext.ScrolledText(top, height=3, width=50)
        self.url_text.pack(side=tk.LEFT, padx=(4, 8), fill=tk.BOTH, expand=True)

        # Method selector
        ttk.Label(top, text="Method:").pack(side=tk.LEFT)
        self.method_var = tk.StringVar(value="GET")
        method_combo = ttk.Combobox(
            top, textvariable=self.method_var, width=7, state="readonly",
            values=["GET", "HEAD", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"],
        )
        method_combo.pack(side=tk.LEFT, padx=(4, 8))

        # Timeout
        ttk.Label(top, text="Timeout (s):").pack(side=tk.LEFT)
        self.timeout_var = tk.StringVar(value="10")
        ttk.Entry(top, textvariable=self.timeout_var, width=5).pack(side=tk.LEFT, padx=(4, 8))

        # Buttons
        btn_frame = ttk.Frame(self.root, padding=(8, 0, 8, 4))
        btn_frame.pack(fill=tk.X)

        self.check_btn = ttk.Button(btn_frame, text="Check", command=self._on_check)
        self.check_btn.pack(side=tk.LEFT)

        self.batch_btn = ttk.Button(btn_frame, text="Load URLs from file…", command=self._on_load_file)
        self.batch_btn.pack(side=tk.LEFT, padx=8)
        
        # New Export buttons
        self.export_csv_btn = ttk.Button(btn_frame, text="Export CSV", command=self._export_csv)
        self.export_csv_btn.pack(side=tk.LEFT)
        
        self.export_json_btn = ttk.Button(btn_frame, text="Export JSON", command=self._export_json)
        self.export_json_btn.pack(side=tk.LEFT, padx=8)

        self.export_txt_btn = ttk.Button(btn_frame, text="Export URLs to TXT", command=self._export_urls_txt)
        self.export_txt_btn.pack(side=tk.LEFT)

        self.clear_btn = ttk.Button(btn_frame, text="Clear results", command=self._on_clear)
        self.clear_btn.pack(side=tk.LEFT, padx=8)

        ttk.Separator(btn_frame, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=4)

        self.dash_btn = ttk.Button(btn_frame, text="📊 Dashboard", command=self._on_open_dashboard)
        self.dash_btn.pack(side=tk.LEFT, padx=4)

        # Progress bar
        self.progress = ttk.Progressbar(btn_frame, mode="indeterminate", length=140)
        self.progress.pack(side=tk.RIGHT)

        # Results table
        columns = ("url", "status", "code", "time_ms", "error")
        tree_frame = ttk.Frame(self.root, padding=8)
        tree_frame.pack(fill=tk.BOTH, expand=True)

        self.tree = ttk.Treeview(tree_frame, columns=columns, show="headings", selectmode="browse")
        self.tree.heading("url", text="URL")
        self.tree.heading("status", text="Status")
        self.tree.heading("code", text="Code")
        self.tree.heading("time_ms", text="Time (ms)")
        self.tree.heading("error", text="Error")

        self.tree.column("url", width=300, minwidth=150)
        self.tree.column("status", width=80, anchor=tk.CENTER)
        self.tree.column("code", width=60, anchor=tk.CENTER)
        self.tree.column("time_ms", width=80, anchor=tk.E)
        self.tree.column("error", width=250)

        vsb = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        vsb.pack(side=tk.RIGHT, fill=tk.Y)

        # Details area
        details_frame = ttk.LabelFrame(self.root, text="Response headers", padding=8)
        details_frame.pack(fill=tk.X, padx=8, pady=(0, 8))
        self.details_text = scrolledtext.ScrolledText(details_frame, height=6, state=tk.DISABLED)
        self.details_text.pack(fill=tk.X)

        self.tree.bind("<<TreeviewSelect>>", self._on_select)

        # Store results for header display
        self._results: dict[str, dict] = {}

        # Status bar
        self.status_var = tk.StringVar(value="Ready")
        ttk.Label(self.root, textvariable=self.status_var, relief=tk.SUNKEN, anchor=tk.W, padding=4).pack(
            fill=tk.X, side=tk.BOTTOM
        )

    # ── Actions ──────────────────────────────────────────────────────

    def _on_check(self):
        # Read from ScrolledText instead of Entry
        raw_text = self.url_text.get("1.0", tk.END)
        # Split by whitespace/newlines and keep non-empty
        urls = [u.strip() for u in raw_text.split() if u.strip()]
        if not urls:
            messagebox.showwarning("Input required", "Please enter at least one URL.")
            return
        self._run_checks(urls)

    def _on_load_file(self):
        path = filedialog.askopenfilename(filetypes=[("Text files", "*.txt"), ("All files", "*.*")])
        if not path:
            return
        with open(path, encoding="utf-8") as f:
            urls = [line.strip() for line in f if line.strip()]
        if not urls:
            messagebox.showinfo("Empty file", "No URLs found in the file.")
            return
        self._run_checks(urls)

    def _on_clear(self):
        self.tree.delete(*self.tree.get_children())
        self._results.clear()
        self._set_details("")
        self.status_var.set("Ready")

    def _on_select(self, _event):
        sel = self.tree.selection()
        if not sel:
            return
        item = self.tree.item(sel[0])
        url = item["values"][0] if item["values"] else ""
        result = self._results.get(str(url), {})
        headers = result.get("headers", {})
        text = "\n".join(f"{k}: {v}" for k, v in headers.items()) if headers else "(no headers)"
        self._set_details(text)

    # ── Exporting ───────────────────────────────────────────────────

    def _get_all_results(self) -> list[dict]:
        data = []
        for child in self.tree.get_children():
            item = self.tree.item(child)
            values = item["values"]
            if not values:
                continue
            url = str(values[0])
            headers = self._results.get(url, {}).get("headers", {})
            data.append({
                "url": url,
                "status": values[1],
                "code": values[2],
                "time_ms": values[3],
                "error": values[4],
                "headers": headers
            })
        return data

    def _export_csv(self):
        data = self._get_all_results()
        if not data:
            messagebox.showinfo("Export", "No results to export.")
            return
        path = filedialog.asksaveasfilename(defaultextension=".csv", filetypes=[("CSV files", "*.csv")])
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8", newline="") as f:
                writer = csv.writer(f)
                writer.writerow(["URL", "Status", "Code", "Time (ms)", "Error"])
                for row in data:
                    writer.writerow([row["url"], row["status"], row["code"], row["time_ms"], row["error"]])
            messagebox.showinfo("Export successful", "Results exported to CSV successfully.")
        except Exception as e:
            messagebox.showerror("Export error", f"Failed to export CSV:\n{e}")

    def _export_json(self):
        data = self._get_all_results()
        if not data:
            messagebox.showinfo("Export", "No results to export.")
            return
        path = filedialog.asksaveasfilename(defaultextension=".json", filetypes=[("JSON files", "*.json")])
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=4, ensure_ascii=False)
            messagebox.showinfo("Export successful", "Results exported to JSON successfully.")
        except Exception as e:
            messagebox.showerror("Export error", f"Failed to export JSON:\n{e}")

    def _export_urls_txt(self):
        data = self._get_all_results()
        if not data:
            messagebox.showinfo("Export", "No URLs to export.")
            return
        path = filedialog.asksaveasfilename(defaultextension=".txt", filetypes=[("Text files", "*.txt")])
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as f:
                for row in data:
                    f.write(f"{row['url']}\n")
            messagebox.showinfo("Export successful", "URLs exported to TXT successfully.")
        except Exception as e:
            messagebox.showerror("Export error", f"Failed to export TXT:\n{e}")

    # ── Background checking ─────────────────────────────────────────

    def _run_checks(self, urls: list[str]):
        self.check_btn.state(["disabled"])
        self.batch_btn.state(["disabled"])
        self.progress.start(10)
        self.status_var.set(f"Checking {len(urls)} URL(s)…")

        timeout = self._parse_timeout()

        def worker():
            method = self.method_var.get()
            for i, url in enumerate(urls, 1):
                result = check_url(url, timeout=timeout, method=method)
                self.root.after(0, self._insert_result, result, i, len(urls))
            self.root.after(0, self._check_done)

        t = threading.Thread(target=worker, daemon=True)
        self._active_threads.append(t)
        t.start()

    def _insert_result(self, result, index: int, total: int):
        tag = "ok" if result.status == Status.OK else "err"
        self.tree.insert(
            "", tk.END,
            values=(
                result.url,
                result.status.value,
                result.status_code or "",
                result.response_time_ms or "",
                result.error_message or "",
            ),
            tags=(tag,),
        )
        self.tree.tag_configure("ok", foreground="green")
        self.tree.tag_configure("err", foreground="red")

        self._results[result.url] = {"headers": result.headers}
        self.status_var.set(f"Checked {index}/{total}")

    def _check_done(self):
        self.progress.stop()
        self.check_btn.state(["!disabled"])
        self.batch_btn.state(["!disabled"])
        self.status_var.set("Done")

    # ── Dashboard (embedded matplotlib) ──────────────────────────────

    def _on_open_dashboard(self):
        """Open a Toplevel window with matplotlib charts built from current results."""
        data = self._get_all_results()
        if not data:
            messagebox.showinfo("Dashboard", "No results yet — run a check first.")
            return

        # Separate OK results (have response time) from errors
        ok_data = [r for r in data if r["status"] == "OK" and r["time_ms"] not in ("", None)]
        all_statuses = [r["status"] for r in data]

        win = tk.Toplevel(self.root)
        win.title("NetSentinel — Dashboard")
        win.geometry("960x720")
        win.minsize(700, 500)

        # Notebook with tabs
        notebook = ttk.Notebook(win)
        notebook.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)

        # ── Tab 1: Response time bar chart ───────────────────────────
        if ok_data:
            fig1 = Figure(figsize=(8, 4), dpi=100)
            fig1.set_facecolor("#f8f9fa")
            ax1 = fig1.add_subplot(111)

            urls = [self._short_url(r["url"]) for r in ok_data]
            times = [float(r["time_ms"]) for r in ok_data]
            colors = self._gradient_colors(times)

            bars = ax1.bar(range(len(urls)), times, color=colors, edgecolor="white", linewidth=0.5)
            avg_time = sum(times) / len(times)
            ax1.axhline(y=avg_time, color="#e74c3c", linestyle="--", linewidth=1.2,
                        label=f"Avg: {avg_time:.0f} ms")

            # Value labels on bars
            for bar, t in zip(bars, times):
                ax1.text(bar.get_x() + bar.get_width() / 2, bar.get_height() + max(times) * 0.02,
                         f"{t:.0f}", ha="center", va="bottom", fontsize=8, fontweight="bold")

            ax1.set_xticks(range(len(urls)))
            ax1.set_xticklabels(urls, rotation=30, ha="right", fontsize=8)
            ax1.set_ylabel("Response time (ms)")
            ax1.set_title("Response Time per Site", fontsize=12, fontweight="bold")
            ax1.legend(fontsize=9)
            ax1.spines["top"].set_visible(False)
            ax1.spines["right"].set_visible(False)
            fig1.tight_layout()

            tab1 = ttk.Frame(notebook)
            notebook.add(tab1, text="📊 Response Time")
            canvas1 = FigureCanvasTkAgg(fig1, master=tab1)
            canvas1.draw()
            canvas1.get_tk_widget().pack(fill=tk.BOTH, expand=True)
            NavigationToolbar2Tk(canvas1, tab1)

        # ── Tab 2: Status pie chart ──────────────────────────────────
        fig2 = Figure(figsize=(6, 4), dpi=100)
        fig2.set_facecolor("#f8f9fa")
        ax2 = fig2.add_subplot(111)

        status_counts: dict[str, int] = {}
        for s in all_statuses:
            status_counts[s] = status_counts.get(s, 0) + 1

        labels = list(status_counts.keys())
        sizes = list(status_counts.values())
        pie_colors = [self._status_color(s) for s in labels]

        wedges, texts, autotexts = ax2.pie(
            sizes, labels=labels, autopct="%1.0f%%", startangle=90,
            colors=pie_colors, textprops={"fontsize": 10},
            wedgeprops={"edgecolor": "white", "linewidth": 2},
        )
        for at in autotexts:
            at.set_fontweight("bold")
        ax2.set_title("Status Distribution", fontsize=12, fontweight="bold")
        fig2.tight_layout()

        tab2 = ttk.Frame(notebook)
        notebook.add(tab2, text="🥧 Statuses")
        canvas2 = FigureCanvasTkAgg(fig2, master=tab2)
        canvas2.draw()
        canvas2.get_tk_widget().pack(fill=tk.BOTH, expand=True)

        # ── Tab 3: Horizontal bar (sorted) ──────────────────────────
        if ok_data:
            fig3 = Figure(figsize=(8, max(3, len(ok_data) * 0.45)), dpi=100)
            fig3.set_facecolor("#f8f9fa")
            ax3 = fig3.add_subplot(111)

            sorted_data = sorted(ok_data, key=lambda r: float(r["time_ms"]))
            s_urls = [self._short_url(r["url"]) for r in sorted_data]
            s_times = [float(r["time_ms"]) for r in sorted_data]
            s_colors = self._gradient_colors(s_times)

            ax3.barh(range(len(s_urls)), s_times, color=s_colors, edgecolor="white", height=0.6)
            for i, t in enumerate(s_times):
                ax3.text(t + max(s_times) * 0.02, i, f"{t:.0f} ms", va="center", fontsize=8)

            ax3.set_yticks(range(len(s_urls)))
            ax3.set_yticklabels(s_urls, fontsize=8)
            ax3.set_xlabel("Response time (ms)")
            ax3.set_title("Sites Ranked by Response Time", fontsize=12, fontweight="bold")
            ax3.spines["top"].set_visible(False)
            ax3.spines["right"].set_visible(False)
            fig3.tight_layout()

            tab3 = ttk.Frame(notebook)
            notebook.add(tab3, text="📈 Ranking")
            canvas3 = FigureCanvasTkAgg(fig3, master=tab3)
            canvas3.draw()
            canvas3.get_tk_widget().pack(fill=tk.BOTH, expand=True)
            NavigationToolbar2Tk(canvas3, tab3)

        # ── Tab 4: Summary KPIs ──────────────────────────────────────
        tab4 = ttk.Frame(notebook, padding=20)
        notebook.add(tab4, text="📋 Summary")

        total = len(data)
        ok_count = len(ok_data)
        err_count = total - ok_count
        times_list = [float(r["time_ms"]) for r in ok_data] if ok_data else []

        kpi_frame = ttk.Frame(tab4)
        kpi_frame.pack(pady=20)

        kpis = [
            ("Total Requests", str(total), "#3498db"),
            ("Successful", str(ok_count), "#2ecc71"),
            ("Failed", str(err_count), "#e74c3c"),
            ("Avg Time", f"{sum(times_list) / len(times_list):.0f} ms" if times_list else "—", "#9b59b6"),
            ("Min Time", f"{min(times_list):.0f} ms" if times_list else "—", "#1abc9c"),
            ("Max Time", f"{max(times_list):.0f} ms" if times_list else "—", "#e67e22"),
        ]

        for col, (label, value, color) in enumerate(kpis):
            card = tk.Frame(kpi_frame, bg=color, padx=18, pady=14, relief=tk.RAISED, bd=1)
            card.grid(row=0, column=col, padx=8, pady=4)
            tk.Label(card, text=value, font=("Segoe UI", 20, "bold"), bg=color, fg="white").pack()
            tk.Label(card, text=label, font=("Segoe UI", 9), bg=color, fg="#ffffffcc").pack()

    # ── Dashboard helpers ────────────────────────────────────────────

    @staticmethod
    def _short_url(url: str, max_len: int = 35) -> str:
        """Shorten URL for chart labels."""
        url = url.replace("https://", "").replace("http://", "")
        return url if len(url) <= max_len else url[:max_len - 1] + "…"

    @staticmethod
    def _gradient_colors(values: list[float]) -> list[str]:
        """Generate green-to-red gradient based on values."""
        if not values:
            return []
        mn, mx = min(values), max(values)
        rng = mx - mn if mx != mn else 1.0
        colors = []
        for v in values:
            ratio = (v - mn) / rng
            r = int(46 + ratio * (231 - 46))
            g = int(204 - ratio * (204 - 76))
            b = int(113 - ratio * (113 - 60))
            colors.append(f"#{r:02x}{g:02x}{b:02x}")
        return colors

    @staticmethod
    def _status_color(status: str) -> str:
        return {"OK": "#2ecc71", "ERROR": "#e74c3c", "TIMEOUT": "#f39c12", "INVALID_URL": "#95a5a6"}.get(
            status, "#bdc3c7"
        )

    # ── Helpers ──────────────────────────────────────────────────────

    def _parse_timeout(self) -> float:
        try:
            val = float(self.timeout_var.get())
            return max(1.0, min(val, 120.0))
        except ValueError:
            return 10.0

    def _set_details(self, text: str):
        self.details_text.configure(state=tk.NORMAL)
        self.details_text.delete("1.0", tk.END)
        self.details_text.insert(tk.END, text)
        self.details_text.configure(state=tk.DISABLED)


def main():
    root = tk.Tk()
    NetSentinelApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()

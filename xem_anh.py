"""Mở giao diện nhận diện giai đoạn sinh trưởng của cây cà chua."""

import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk

from PIL import Image, ImageOps, ImageTk

from nutrition import get_nutrition

SYSTEMS = {
    "Chưa rõ": None,
    "Trồng trên đất": "soil",
    "Thủy canh hoặc giá thể trơ": "hydroponic",
}

# The grower selects a visible trait; the model never fills in this control.
OBSERVATIONS = {
    "Chọn dấu hiệu bạn thấy trong luống…": None,
    "Cây con, còn lá mầm hoặc mới ra những lá thật đầu tiên": "seedling",
    "Thân và nhiều lá thật đang phát triển": "vegetative",
    "Nhìn thấy hoa đang nở": "flowering",
    "Nhìn thấy quả còn gắn trên cây": "fruiting",
}


def result_rows(prediction, observation, system):
    rows = [
        (f"Giai đoạn dự đoán · {prediction['stage_vi']}", "title"),
        (f"Điểm mô hình {prediction['score']:.2f}", ""),
    ]
    if prediction["review"]:
        rows.append(("Giai đoạn trên ảnh còn chưa chắc chắn.", "note"))
        if prediction.get("reason"):
            rows.append((prediction["reason"], ""))
    if observation:
        nutrition = get_nutrition(observation, system)
        rows.append(("Giai đoạn do người trồng xác nhận", "heading"))
        rows.append((nutrition["stage_vi"], ""))
        heading = "Gợi ý dinh dưỡng theo quan sát tại vườn"
    else:
        nutrition = prediction["nutrition"]
        heading = "Gợi ý dinh dưỡng theo giai đoạn dự đoán"
    if nutrition["status"] == "needs_review":
        rows.extend([
            ("Dấu hiệu cần quan sát", "heading"),
            (nutrition["advice"], ""),
            (nutrition["checks"], ""),
        ])
        return rows
    rows.extend([
        (heading, "heading"), (nutrition["advice"], ""),
        ("Thông tin tham khảo theo hệ trồng", "heading"), (nutrition["checks"], ""),
        ("Bạn quyết định có bón phân hay không, bón khi nào và với lượng bao nhiêu.", "note"),
    ])
    return rows


class TomatoApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Cà chua · Nhận diện giai đoạn và gợi ý dinh dưỡng")
        self.root.geometry("900x550")
        self.root.minsize(740, 500)
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(1, weight=1)

        self.path = None
        self.predictor = None
        self.prediction = None
        self.messages = queue.Queue()
        self.photo = None

        controls = ttk.Frame(root, padding=(16, 16, 16, 8))
        controls.grid(row=0, column=0, sticky="ew")
        self.choose = ttk.Button(controls, text="Chọn ảnh…", command=self.choose_image)
        self.choose.pack(side="left")
        ttk.Label(controls, text="Hệ trồng").pack(side="left", padx=(20, 6))
        self.system = ttk.Combobox(controls, values=list(SYSTEMS), state="readonly", width=26)
        self.system.current(0)
        self.system.pack(side="left")
        self.system.bind("<<ComboboxSelected>>", self.start_prediction)

        content = ttk.Frame(root, padding=(16, 8, 16, 12))
        content.grid(row=1, column=0, sticky="nsew")
        content.columnconfigure(0, weight=1, uniform="panel")
        content.columnconfigure(1, weight=1, uniform="panel")
        content.rowconfigure(0, weight=1)

        self.preview = ttk.Label(
            content, text="Chọn ảnh cây cà chua, hoa hoặc quả trên cây.", anchor="center"
        )
        self.preview.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
        self.result = tk.Text(
            content, wrap="word", state="disabled", relief="flat", borderwidth=0,
            width=36, height=10, padx=12, pady=12, font="TkDefaultFont",
        )
        self.result.grid(row=0, column=1, sticky="nsew")
        scroll = ttk.Scrollbar(content, command=self.result.yview, orient="vertical")
        scroll.grid(row=0, column=2, sticky="ns")
        self.result.configure(yscrollcommand=scroll.set)
        self.result.tag_configure("title", font=("Segoe UI", 15, "bold"), spacing3=6)
        self.result.tag_configure("heading", font=("Segoe UI", 10, "bold"), spacing1=10)
        self.result.tag_configure("note", foreground="#795000", spacing1=8)

        review = ttk.Frame(root, padding=(16, 2, 16, 10))
        review.grid(row=2, column=0, sticky="ew")
        ttk.Label(review, text="Xác nhận tại vườn").pack(side="left", padx=(0, 8))
        self.observation = ttk.Combobox(review, values=list(OBSERVATIONS), state="disabled", width=60)
        self.observation.current(0)
        self.observation.pack(side="left")
        self.observation.bind("<<ComboboxSelected>>", self.show_result)

        self.status = tk.StringVar()
        ttk.Label(root, textvariable=self.status, padding=(16, 0, 16, 12)).grid(
            row=3, column=0, sticky="w"
        )

    def choose_image(self):
        path = filedialog.askopenfilename(
            title="Chọn ảnh cây cà chua",
            filetypes=[
                ("Tệp ảnh", "*.jpg *.jpeg *.png *.webp *.bmp *.tif *.tiff"),
                ("Tất cả tệp", "*.*"),
            ],
        )
        if path:
            self.path = path
            self.photo = None
            self.preview.configure(image="", text="Đang mở ảnh…")
            self.start_prediction()

    def start_prediction(self, _event=None):
        if not self.path:
            return
        self.choose.state(["disabled"])
        self.system.configure(state="disabled")
        self.prediction = None
        self.observation.current(0)
        self.observation.configure(state="disabled")
        self.status.set(f"Đang phân tích ảnh {Path(self.path).name}…")
        self.write_result([])
        # Read Tk state on the UI thread; only plain values cross into the worker.
        size = (max(200, self.preview.winfo_width()), max(180, self.preview.winfo_height()))
        threading.Thread(
            target=self.analyze, args=(self.path, SYSTEMS[self.system.get()], size),
            daemon=True,
        ).start()
        self.root.after(60, self.poll)

    def analyze(self, path, system, size):
        try:
            with Image.open(path) as original:
                thumbnail = ImageOps.exif_transpose(original).convert("RGB")
                thumbnail.thumbnail(size, Image.Resampling.LANCZOS)
            self.messages.put(("preview", thumbnail))
            if self.predictor is None:
                from predict import Predictor
                self.predictor = Predictor()
            self.messages.put(("result", self.predictor.predict(path, system=system)))
        except Exception as error:
            self.messages.put(("error", str(error)))

    def poll(self):
        try:
            kind, value = self.messages.get_nowait()
        except queue.Empty:
            self.root.after(60, self.poll)
            return
        if kind == "preview":
            self.photo = ImageTk.PhotoImage(value, master=self.root)
            self.preview.configure(image=self.photo, text="")
            self.root.after_idle(self.poll)
            return
        self.choose.state(["!disabled"])
        self.system.configure(state="readonly")
        self.status.set(Path(self.path).name)
        if kind == "error":
            if self.photo is None:
                self.preview.configure(text="Không thể mở ảnh.")
            self.write_result([
                ("Chưa phân tích được ảnh", "title"),
                (value or "Hãy kiểm tra tệp ảnh và thử lại.", ""),
            ])
            return
        self.prediction = value
        self.observation.configure(state="readonly")
        self.show_result()

    def show_result(self, _event=None):
        if self.prediction is not None:
            stage = OBSERVATIONS[self.observation.get()]
            self.write_result(result_rows(self.prediction, stage, SYSTEMS[self.system.get()]))

    def write_result(self, rows):
        self.result.configure(state="normal")
        self.result.delete("1.0", "end")
        for line, tag in rows:
            self.result.insert("end", line + "\n", tag)
        self.result.yview_moveto(0)
        self.result.configure(state="disabled")


if __name__ == "__main__":
    app_root = tk.Tk()
    TomatoApp(app_root)
    app_root.mainloop()

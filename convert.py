import customtkinter as ctk
from tkinter import filedialog, messagebox
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from moviepy import VideoFileClip

# Cấu hình giao diện
ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")

class VideoEncoderPro(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("Video Encoder Pro - NVIDIA Accelerated")
        self.geometry("900x700")

        self.file_list = []
        self.output_dir = ""
        self.is_processing = False

        # --- GIAO DIỆN ---
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # Sidebar
        self.sidebar = ctk.CTkFrame(self, width=250, corner_radius=0)
        self.sidebar.grid(row=0, column=0, rowspan=4, sticky="nsew")
        
        ctk.CTkLabel(self.sidebar, text="HỆ THỐNG", font=ctk.CTkFont(size=22, weight="bold")).pack(pady=30)

        ctk.CTkLabel(self.sidebar, text="Luồng xử lý (Threads):").pack(pady=(10, 0))
        self.thread_slider = ctk.CTkSlider(self.sidebar, from_=1, to=4, number_of_steps=3)
        self.thread_slider.set(1) 
        self.thread_slider.pack(pady=10)
        
        self.thread_val = ctk.CTkLabel(self.sidebar, text="1")
        self.thread_val.pack()
        self.thread_slider.configure(command=lambda v: self.thread_val.configure(text=int(v)))

        ctk.CTkLabel(self.sidebar, text="Chế độ Render:").pack(pady=(20, 0))
        self.hw_mode = ctk.CTkOptionMenu(self.sidebar, values=["NVIDIA GPU (NVENC)", "CPU (Mặc định)"])
        self.hw_mode.pack(pady=10)

        # Main Content
        self.main_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.main_frame.grid(row=0, column=1, padx=25, pady=25, sticky="nsew")

        btn_box = ctk.CTkFrame(self.main_frame, fg_color="transparent")
        btn_box.pack(fill="x", pady=10)

        ctk.CTkButton(btn_box, text="📁 CHỌN VIDEO GỐC", command=self.select_input, height=45).pack(side="left", padx=5, expand=True, fill="x")
        ctk.CTkButton(btn_box, text="💾 CHỌN NƠI LƯU", command=self.select_output, fg_color="#27ae60", hover_color="#2ecc71", height=45).pack(side="left", padx=5, expand=True, fill="x")

        self.textbox = ctk.CTkTextbox(self.main_frame, height=400, font=("Consolas", 12))
        self.textbox.pack(fill="both", expand=True, padx=5, pady=10)

        self.status_info = ctk.CTkLabel(self.main_frame, text="Sẵn sàng xử lý", font=("Arial", 15, "italic"))
        self.status_info.pack(pady=5)

        self.progress_bar = ctk.CTkProgressBar(self.main_frame, height=15)
        self.progress_bar.set(0)
        self.progress_bar.pack(fill="x", padx=5, pady=10)

        self.btn_run = ctk.CTkButton(self.main_frame, text="🚀 BẮT ĐẦU RENDER", height=60, font=("Arial", 20, "bold"),
                                     fg_color="#d35400", hover_color="#e67e22", command=self.start_work)
        self.btn_run.pack(fill="x", pady=10)

    def select_input(self):
        path = filedialog.askdirectory(title="Chọn thư mục video")
        if path:
            self.file_list = [os.path.join(r, f) for r, d, fs in os.walk(path) 
                              for f in fs if f.lower().endswith((".mp4", ".mkv", ".mov", ".avi"))]
            self.textbox.delete("1.0", "end")
            for f in self.file_list: self.textbox.insert("end", f + "\n")
            self.status_info.configure(text=f"Đã nạp {len(self.file_list)} tệp")

    def select_output(self):
        path = filedialog.askdirectory(title="Chọn nơi lưu")
        if path:
            self.output_dir = path
            messagebox.showinfo("OK", f"Thư mục lưu: {path}")

    def process_video(self, task):
        in_p, out_p, idx = task
        use_gpu = "NVIDIA" in self.hw_mode.get()
        
        try:
            with VideoFileClip(in_p) as clip:
                # Đã sửa: Không còn chữ fixed_ trong tên file output
                write_config = {
                    "filename": out_p,
                    "codec": "h264_nvenc" if use_gpu else "libx264",
                    "audio_codec": "aac",
                    "fps": clip.fps,
                    "logger": None,
                    "temp_audiofile": os.path.join(self.output_dir, f"temp_aud_{idx}_{int(time.time())}.m4a"),
                    "remove_temp": True,
                    "ffmpeg_params": ["-pix_fmt", "yuv420p", "-preset", "p4"] if use_gpu else ["-pix_fmt", "yuv420p"]
                }
                clip.write_videofile(**write_config)
            return True
        except Exception as e:
            print(f"Lỗi: {e}")
            return False

    def work(self):
        if not self.file_list or not self.output_dir:
            messagebox.showwarning("Lỗi", "Chưa chọn Video hoặc Nơi lưu!")
            self.btn_run.configure(state="normal")
            return

        self.is_processing = True
        total = len(self.file_list)
        
        # CHÚ Ý: Đã loại bỏ chữ "fixed_" ở đây
        tasks = []
        for i, f in enumerate(self.file_list):
            name = os.path.basename(f)
            out = os.path.join(self.output_dir, name) # Tên file giữ nguyên bản
            tasks.append((f, out, i))

        with ThreadPoolExecutor(max_workers=int(self.thread_slider.get())) as executor:
            done = 0
            for result in executor.map(self.process_video, tasks):
                done += 1
                self.progress_bar.set(done / total)
                self.status_info.configure(text=f"Tiến độ: {done}/{total}")

        # --- DỌN DẸP FILE TẠM .m4a ---
        self.status_info.configure(text="🧹 Đang dọn dẹp file tạm...")
        time.sleep(2) # Chờ Windows nhả file
        for item in os.listdir(self.output_dir):
            if item.startswith("temp_aud_") and item.endswith(".m4a"):
                try:
                    os.remove(os.path.join(self.output_dir, item))
                except:
                    pass 

        self.status_info.configure(text="✅ HOÀN THÀNH!")
        messagebox.showinfo("Thành công", f"Đã render xong {done} video và dọn sạch file tạm!")
        self.is_processing = False
        self.btn_run.configure(state="normal")

    def start_work(self):
        if self.is_processing: return
        self.btn_run.configure(state="disabled")
        threading.Thread(target=self.work, daemon=True).start()

if __name__ == "__main__":
    app = VideoEncoderPro()
    app.mainloop()
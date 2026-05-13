import customtkinter as ctk
from tkinter import filedialog, messagebox
import os
import threading
import sys
from concurrent.futures import ThreadPoolExecutor
from moviepy import VideoFileClip

# Cấu hình giao diện
ctk.set_appearance_mode("Dark")
ctk.set_default_color_theme("blue")

class VideoFixerProGPU(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("Video Fixer Pro - GPU Acceleration")
        self.geometry("850x600")

        self.file_list = []
        self.output_dir = ""
        self.is_processing = False

        # --- CẤU TRÚC GIAO DIỆN ---
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        # Sidebar (Cài đặt)
        self.sidebar = ctk.CTkFrame(self, width=220, corner_radius=0)
        self.sidebar.grid(row=0, column=0, rowspan=4, sticky="nsew")
        
        ctk.CTkLabel(self.sidebar, text="CẤU HÌNH", font=ctk.CTkFont(size=20, weight="bold")).pack(pady=20)

        # Thanh chỉnh số luồng
        ctk.CTkLabel(self.sidebar, text="Số luồng xử lý đồng thời:").pack(pady=(10, 0))
        self.thread_slider = ctk.CTkSlider(self.sidebar, from_=1, to=4, number_of_steps=3)
        self.thread_slider.set(2) # GPU không nên để quá nhiều luồng, 2 là đẹp
        self.thread_slider.pack(pady=10)
        
        self.thread_val = ctk.CTkLabel(self.sidebar, text="2")
        self.thread_val.pack()
        self.thread_slider.configure(command=lambda v: self.thread_val.configure(text=int(v)))

        # Lựa chọn phần cứng
        ctk.CTkLabel(self.sidebar, text="Chế độ Render:").pack(pady=(20, 0))
        self.hw_mode = ctk.CTkOptionMenu(self.sidebar, values=["NVIDIA GPU (NVENC)", "CPU (Chậm hơn)"])
        self.hw_mode.pack(pady=10)

        # Main Content
        self.main_frame = ctk.CTkFrame(self, fg_color="transparent")
        self.main_frame.grid(row=0, column=1, padx=20, pady=20, sticky="nsew")

        # Nút bấm chọn tệp
        self.top_btns = ctk.CTkFrame(self.main_frame, fg_color="transparent")
        self.top_btns.pack(fill="x", pady=10)

        ctk.CTkButton(self.top_btns, text="📁 Chọn Đầu Vào", command=self.select_input, width=150).pack(side="left", padx=5)
        ctk.CTkButton(self.top_btns, text="💾 Chọn Nơi Lưu", command=self.select_output, fg_color="#27ae60", hover_color="#2ecc71", width=150).pack(side="left", padx=5)

        # Danh sách tệp
        self.textbox = ctk.CTkTextbox(self.main_frame, height=300)
        self.textbox.pack(fill="both", expand=True, padx=5, pady=5)

        # Trạng thái và Progress
        self.status_info = ctk.CTkLabel(self.main_frame, text="Tiến trình: 0/0", font=("Arial", 14))
        self.status_info.pack(pady=(10, 0))

        self.progress_bar = ctk.CTkProgressBar(self.main_frame)
        self.progress_bar.set(0)
        self.progress_bar.pack(fill="x", padx=5, pady=10)

        self.btn_run = ctk.CTkButton(self.main_frame, text="🚀 BẮT ĐẦU XỬ LÝ", height=50, font=("Arial", 18, "bold"),
                                     fg_color="#d35400", hover_color="#e67e22", command=self.start_work)
        self.btn_run.pack(fill="x", pady=10)

    def select_input(self):
        choice = messagebox.askyesno("Chọn đầu vào", "Bạn muốn chọn cả THƯ MỤC? (Chọn 'No' để chọn tệp lẻ)")
        if choice:
            path = filedialog.askdirectory()
            if path:
                self.file_list = [os.path.join(r, f) for r, d, fs in os.walk(path) 
                                  for f in fs if f.lower().endswith((".mp4", ".mkv", ".mov", ".avi"))]
        else:
            files = filedialog.askopenfilenames(filetypes=[("Video files", "*.mp4 *.mkv *.mov *.avi")])
            if files: self.file_list = list(files)

        self.textbox.delete("1.0", "end")
        for f in self.file_list: self.textbox.insert("end", f + "\n")
        self.status_info.configure(text=f"Tiến trình: 0/{len(self.file_list)}")

    def select_output(self):
        path = filedialog.askdirectory()
        if path:
            self.output_dir = path
            messagebox.showinfo("Thông báo", f"Đã chọn thư mục lưu: {path}")

    def process_one_video(self, task_data):
        input_path, output_path, idx = task_data
        mode = self.hw_mode.get()
        
        try:
            # Cấu hình Encoder
            if "NVIDIA" in mode:
                v_codec = "h264_nvenc"
            else:
                v_codec = "libx264"

            with VideoFileClip(input_path) as video:
                video.write_videofile(
                    output_path, 
                    codec=v_codec, 
                    audio_codec="aac",
                    temp_audiofile=os.path.join(self.output_dir, f"temp_a_{idx}.m4a"),
                    remove_temp=True,
                    fps=video.fps,
                    logger=None,
                    ffmpeg_params=["-pix_fmt", "yuv420p"] # Chốt hạ việc hiện thumbnail
                )
            return True
        except Exception as e:
            print(f"Lỗi tệp {input_path}: {e}")
            return False

    def work(self):
        if not self.file_list or not self.output_dir:
            messagebox.showwarning("Lỗi", "Vui lòng chọn đầy đủ đầu vào và nơi lưu!")
            self.is_processing = False
            self.btn_run.configure(state="normal")
            return

        num_threads = int(self.thread_slider.get())
        total = len(self.file_list)
        
        tasks = []
        for i, f in enumerate(self.file_list):
            out = os.path.join(self.output_dir, "fixed_" + os.path.basename(f))
            tasks.append((f, out, i))

        completed = 0
        with ThreadPoolExecutor(max_workers=num_threads) as executor:
            results = list(executor.map(self.process_one_video, tasks))
            for res in results:
                completed += 1
                self.progress_bar.set(completed / total)
                self.status_info.configure(text=f"Tiến trình: {completed}/{total}")

        messagebox.showinfo("Hoàn thành", f"Đã xử lý xong {completed} video!")
        self.is_processing = False
        self.btn_run.configure(state="normal")

    def start_work(self):
        if self.is_processing: return
        self.is_processing = True
        self.btn_run.configure(state="disabled")
        threading.Thread(target=self.work, daemon=True).start()

if __name__ == "__main__":
    app = VideoFixerProGPU()
    app.mainloop()
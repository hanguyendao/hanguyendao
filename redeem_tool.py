import os
import asyncio
from playwright.async_api import async_playwright
import random
import tkinter as tk
from tkinter import messagebox, ttk
import threading
import sys

# Lấy thư mục của script hiện tại
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(SCRIPT_DIR, 'data')

# Đọc accounts từ txt (dạng queue)
accounts_lock = threading.Lock()


def read_accounts(filepath):
    accounts = []
    if os.path.exists(filepath):
        with open(filepath, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if line:
                    parts = line.split('|')
                    if len(parts) == 2:
                        accounts.append({'username': parts[0].strip(), 'password': parts[1].strip()})
    return accounts


def pop_next_account(filepath):
    with accounts_lock:
        accounts = read_accounts(filepath)
        if not accounts:
            return None
        acc = accounts[0]
        # Xóa account đầu khỏi file
        with open(filepath, 'r', encoding='utf-8') as f:
            lines = f.readlines()
        with open(filepath, 'w', encoding='utf-8') as f:
            for line in lines:
                if not line.strip().startswith(acc['username'] + '|'):
                    f.write(line)
        return acc


def read_codes(filepath):
    codes = []
    if os.path.exists(filepath):
        with open(filepath, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if line:
                    codes.append(line)
    return codes


def save_account_info(username, password, role_id):
    """Lưu thông tin tài khoản vào file data/ttacc.txt theo định dạng: username|password|roleId"""
    output_file = os.path.join(DATA_DIR, 'ttacc.txt')
    os.makedirs(DATA_DIR, exist_ok=True)

    try:
        # Tạo file nếu chưa tồn tại
        if not os.path.exists(output_file):
            open(output_file, 'w', encoding='utf-8').close()

        # Ghi tiếp (append) vào file, không ghi đè
        with open(output_file, 'a', encoding='utf-8') as f:
            f.write(f"{username}|{password}|{role_id}\n")
        print(f"[INFO] Đã lưu thông tin tài khoản vào {output_file}")
    except Exception as e:
        print(f"[ERROR] Không thể lưu thông tin tài khoản: {e}")


async def test_login_and_redeem(account, codes, browser_name=None):
    profile_id = None
    role_id = None
    server_id = None
    role_name = None
    async with async_playwright() as p:
        if browser_name is None:
            browsers = ["chromium", "firefox", "webkit"]
            browser_choice = random.choice(browsers)
        else:
            browser_choice = browser_name
        print(f"[INFO] Đang mở trình duyệt: {browser_choice}")
        if browser_choice == "chromium":
            browser = await p.chromium.launch(headless=True)
        elif browser_choice == "firefox":
            browser = await p.firefox.launch(headless=True)
        else:
            browser = await p.webkit.launch(headless=True)
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            viewport={"width": 1920, "height": 1080},
            locale="vi-VN",
            timezone_id="Asia/Ho_Chi_Minh"
        )
        page = await context.new_page()

        # Lắng nghe response để lấy profileId, roleId, serverId, roleName
        async def on_response(response):
            nonlocal profile_id, role_id, server_id, role_name
            url = response.url
            if "/profile/basic-info" in url:
                try:
                    data = await response.json()
                    print(f"[DEBUG] Response JSON /profile/basic-info: {data}")
                    profile_id = data.get("data", {}).get("profileID")
                    print(f"[INFO] profileId: {profile_id}")
                except Exception as e:
                    print(f"[ERROR] Không parse được JSON: {e}")
            if "/code/role" in url:
                try:
                    data = await response.json()
                    print(f"[DEBUG] Response JSON /code/role: {data}")
                    roles = data.get("data", [])
                    if roles:
                        role_id = roles[0].get("roleId")
                        role_name = roles[0].get("roleName")
                        print(f"[INFO] roleId: {role_id}, roleName: {role_name}")
                except Exception as e:
                    print(f"[ERROR] Không parse được JSON role: {e}")
            if "/code/server" in url:
                try:
                    data = await response.json()
                    print(f"[DEBUG] Response JSON /code/server: {data}")
                    servers = data.get("data", [])
                    if servers:
                        server_id = servers[0].get("serverId")
                        print(f"[INFO] serverId: {server_id}")
                except Exception as e:
                    print(f"[ERROR] Không parse được JSON server: {e}")

        page.on("response", on_response)

        await page.goto("https://giftcode.vnggames.com/vn/redeem/661")
        await page.wait_for_timeout(2000)
        # Đăng nhập
        try:
            await page.click("button:has-text('Đăng nhập')")
            await page.click("a.gg-btn.gg-login-method.zing")
            await page.fill("input[placeholder='Nhập tên đăng nhập']", account["username"])
            await page.fill("input[placeholder='Mật khẩu']", account["password"])
            # Tiếp tục lần 1
            await page.click("button:has-text('Tiếp tục')")
            await page.wait_for_timeout(2000)
            # Tiếp tục lần 2
            try:
                await page.click("button:has-text('Tiếp tục')")
                await page.wait_for_timeout(1000)
            except Exception:
                pass
            # Chọn checkbox với retry
            checkbox_xpath = "//*[@id='root']/div/div[2]/div[2]/div/div/div/div[1]/div/div/label/span"
            checkbox_found = False
            try:
                await page.click(f"xpath={checkbox_xpath}")
                print("[INFO] Đã chọn checkbox")
                await page.wait_for_timeout(2000)
                # Tiếp tục lần 3
                await page.click("button:has-text('Tiếp tục')")
                print("[INFO] Đã bấm tiếp tục lần 3")
                checkbox_found = True
            except Exception:
                print("[WARNING] Lần 1 chọn checkbox thất bại, đợi 5s rồi thử lại...")
                await page.wait_for_timeout(5000)
                try:
                    await page.click(f"xpath={checkbox_xpath}")
                    print("[INFO] Lần 2 - Đã chọn checkbox")
                    await page.wait_for_timeout(2000)
                    await page.click("button:has-text('Tiếp tục')")
                    print("[INFO] Lần 2 - Đã bấm tiếp tục lần 3")
                    checkbox_found = True
                except Exception as e2:
                    print(f"[WARNING] Lần 2 chọn checkbox vẫn thất bại, tiếp tục tới bước nhập code: {e2}")

            if not checkbox_found:
                print("[INFO] Bỏ qua checkbox, tiếp tục nhập code")
        except Exception as e:
            print("Không tìm thấy nút đăng nhập hoặc đã đăng nhập rồi.", e)
        await page.wait_for_timeout(3000)

        # Đợi lấy đủ thông tin
        for _ in range(20):
            if profile_id and role_id and server_id:
                break
            await page.wait_for_timeout(1000)
        if not (profile_id and role_id and server_id):
            print("Không lấy đủ thông tin profileId, roleId, serverId!")
        else:
            for i, code in enumerate(codes):
                print(f"[INFO] Thử nhập code thứ {i + 1}: {code}")
                result = await page.evaluate(
                    '''async ({code, profileID, roleID, serverID, roleName}) => {
                        const response = await fetch("https://vgrapi-sea.vnggames.com/coordinator/api/v1/code/redeem", {
                            method: "POST",
                            headers: {
                                accept: "application/json, text/plain, */*",
                                "accept-language": "vi-VN",
                                "content-type": "application/json",
                                origin: "https://giftcode.vnggames.com",
                                referer: "https://giftcode.vnggames.com/",
                                "x-client-region": "VN",
                            },
                            body: JSON.stringify({
                                userId: '',
                                profileId: profileID,
                                serverId: serverID,
                                gameCode: "661",
                                roleId: roleID,
                                roleName: roleName,
                                level: '',
                                code: code
                            }),
                        });
                        return await response.json();
                    }''',
                    {
                        "code": code,
                        "profileID": profile_id,
                        "roleID": role_id,
                        "serverID": server_id,
                        "roleName": role_name,
                    }
                )
                print(f"[KẾT QUẢ] {result}")
                await page.wait_for_timeout(2000)
            print(f"[INFO] Đã thử xong toàn bộ {len(codes)} code cho account {account['username']}")
            # Lưu thông tin tài khoản sau khi hoàn thành
            save_account_info(account['username'], account['password'], role_id)
        await page.wait_for_timeout(5000)
        await browser.close()


# ================== GIAO DIỆN TKINTER ===================

def run_asyncio_in_thread(coro):
    def runner():
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        loop.run_until_complete(coro)

    threading.Thread(target=runner, daemon=True).start()


class DataEditPopup:
    def __init__(self, root, filepath, title):
        self.filepath = filepath
        self.popup = tk.Toplevel(root)
        self.popup.title(title)
        self.popup.geometry('600x500')
        self.popup.resizable(True, True)

        # Frame chính
        main_frame = ttk.Frame(self.popup, padding=10)
        main_frame.pack(fill='both', expand=True)

        # Text area với scrollbar
        text_frame = ttk.Frame(main_frame)
        text_frame.pack(fill='both', expand=True, pady=(0, 10))

        self.txt = tk.Text(text_frame, wrap='word', font=('Consolas', 10))
        scrollbar = ttk.Scrollbar(text_frame, orient='vertical', command=self.txt.yview)
        self.txt.configure(yscrollcommand=scrollbar.set)

        self.txt.pack(side='left', fill='both', expand=True)
        scrollbar.pack(side='right', fill='y')

        # Load nội dung file nếu có
        if os.path.exists(filepath):
            with open(filepath, 'r', encoding='utf-8') as f:
                self.txt.insert('1.0', f.read())
        else:
            # Tạo file nếu chưa tồn tại
            os.makedirs(os.path.dirname(filepath), exist_ok=True)
            open(filepath, 'w', encoding='utf-8').close()

        # Frame cho các nút
        button_frame = ttk.Frame(main_frame)
        button_frame.pack(fill='x')

        btn_save = ttk.Button(button_frame, text="Lưu", command=self.save_and_close)
        btn_save.pack(side='left', padx=5)

        btn_clear = ttk.Button(button_frame, text="Xoá tất cả", command=self.clear_content)
        btn_clear.pack(side='left', padx=5)

        btn_cancel = ttk.Button(button_frame, text="Huỷ", command=self.popup.destroy)
        btn_cancel.pack(side='right', padx=5)

        # Bind phím tắt
        self.popup.bind('<Control-s>', lambda e: self.save_and_close())
        self.popup.bind('<Control-S>', lambda e: self.save_and_close())

        # Focus vào text area
        self.txt.focus_set()

    def save_and_close(self):
        try:
            data_dir = os.path.dirname(self.filepath)
            if not os.path.exists(data_dir):
                os.makedirs(data_dir)

            content = self.txt.get('1.0', 'end-1c')
            with open(self.filepath, 'w', encoding='utf-8') as f:
                f.write(content)

            messagebox.showinfo("Thành công", "Đã lưu dữ liệu thành công!")
            self.popup.destroy()
        except Exception as e:
            messagebox.showerror("Lỗi", f"Không thể lưu file: {str(e)}")

    def clear_content(self):
        if messagebox.askyesno("Xác nhận", "Bạn có chắc chắn muốn xoá toàn bộ nội dung?"):
            self.txt.delete('1.0', 'end')


class RedeemGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Tool nhập code VNG - Tkinter GUI")

        # Tạo thư mục data nếu chưa tồn tại
        os.makedirs(DATA_DIR, exist_ok=True)

        self.accounts_file = os.path.join(DATA_DIR, 'accounts.txt')
        self.codes_file = os.path.join(DATA_DIR, 'redeem-codes.txt')
        self.is_running = False
        self.stop_flag = False
        self.setup_ui()

    def setup_ui(self):
        style = ttk.Style()
        style.theme_use('clam')
        self.root.configure(bg='#f5f6fa')

        # Frame chính
        main_frame = ttk.Frame(self.root, padding=10)
        main_frame.pack(fill='both', expand=True)

        # Frame cấu hình
        frm = ttk.LabelFrame(main_frame, text="Cấu hình", padding=10)
        frm.pack(fill='x', pady=(0, 10))

        # Tài khoản
        account_frame = ttk.Frame(frm)
        account_frame.pack(fill='x', pady=5)
        ttk.Label(account_frame, text="Danh sách tài khoản:").pack(side='left')
        self.btn_edit_accounts = ttk.Button(account_frame, text="Nhập/Sửa...", command=self.edit_accounts)
        self.btn_edit_accounts.pack(side='left', padx=5)
        ttk.Label(account_frame, text="(định dạng: username|password)").pack(side='left', padx=5)

        # Codes
        code_frame = ttk.Frame(frm)
        code_frame.pack(fill='x', pady=5)
        ttk.Label(code_frame, text="Danh sách code:").pack(side='left')
        self.btn_edit_codes = ttk.Button(code_frame, text="Nhập/Sửa...", command=self.edit_codes)
        self.btn_edit_codes.pack(side='left', padx=5)
        ttk.Label(code_frame, text="(mỗi dòng 1 code)").pack(side='left', padx=5)

        # Nút điều khiển
        btnfrm = ttk.Frame(frm)
        btnfrm.pack(pady=10)
        self.btn_start = ttk.Button(btnfrm, text="Bắt đầu", command=self.start)
        self.btn_start.pack(side='left', padx=5)
        self.btn_stop = ttk.Button(btnfrm, text="Dừng", command=self.stop, state='disabled')
        self.btn_stop.pack(side='left', padx=5)

        # Progress bar
        self.progress = ttk.Progressbar(main_frame, orient='horizontal', mode='determinate')
        self.progress.pack(fill='x', pady=(0, 10))

        # Treeview bảng kết quả
        result_frame = ttk.LabelFrame(main_frame, text="Kết quả xử lý", padding=5)
        result_frame.pack(fill='both', expand=True, pady=(0, 10))

        # Tạo scrollbar cho treeview
        tree_frame = ttk.Frame(result_frame)
        tree_frame.pack(fill='both', expand=True)

        columns = ("account", "status", "detail")
        self.tree = ttk.Treeview(tree_frame, columns=columns, show='headings', height=8)

        # Tạo scrollbar
        tree_scroll = ttk.Scrollbar(tree_frame, orient='vertical', command=self.tree.yview)
        self.tree.configure(yscrollcommand=tree_scroll.set)

        self.tree.heading("account", text="Tài khoản")
        self.tree.heading("status", text="Trạng thái")
        self.tree.heading("detail", text="Kết quả/Chi tiết")
        self.tree.column("account", width=120)
        self.tree.column("status", width=80)
        self.tree.column("detail", width=350)

        self.tree.pack(side='left', fill='both', expand=True)
        tree_scroll.pack(side='right', fill='y')

        # Log text
        log_frame = ttk.LabelFrame(main_frame, text="Nhật ký", padding=5)
        log_frame.pack(fill='x')

        self.log = tk.Text(log_frame, height=8, state='disabled', bg='#f8f8ff', fg='#222', wrap='word')
        log_scroll = ttk.Scrollbar(log_frame, orient='vertical', command=self.log.yview)
        self.log.configure(yscrollcommand=log_scroll.set)

        self.log.pack(side='left', fill='both', expand=True)
        log_scroll.pack(side='right', fill='y')

    def edit_accounts(self):
        DataEditPopup(self.root, self.accounts_file, "Nhập danh sách tài khoản")

    def edit_codes(self):
        DataEditPopup(self.root, self.codes_file, "Nhập danh sách code")

    def start(self):
        if self.is_running:
            messagebox.showinfo("Đang chạy", "Đang xử lý, vui lòng đợi!")
            return

        # Kiểm tra xem có tài khoản và code không
        accounts = read_accounts(self.accounts_file)
        codes = read_codes(self.codes_file)

        if not accounts:
            messagebox.showerror("Lỗi", "Không có tài khoản nào để xử lý!")
            return

        if not codes:
            messagebox.showerror("Lỗi", "Không có code nào để nhập!")
            return

        self.is_running = True
        self.stop_flag = False
        self.btn_start.config(state='disabled')
        self.btn_stop.config(state='normal')
        self.log_clear()
        run_asyncio_in_thread(self.run_parallel_gui())

    def stop(self):
        if self.is_running:
            self.stop_flag = True
            self.log_write("[INFO] Đã gửi yêu cầu dừng. Đang chờ các worker kết thúc...")
            self.btn_stop.config(state='disabled')

    def log_write(self, msg):
        self.log.config(state='normal')
        self.log.insert('end', msg + '\n')
        self.log.see('end')
        self.log.config(state='disabled')

    def update_progress(self, value, maxval):
        self.progress['maximum'] = maxval
        self.progress['value'] = value

    def update_tree(self, account, status, detail):
        # Tìm và update nếu đã có, chưa có thì insert mới
        for iid in self.tree.get_children():
            vals = self.tree.item(iid)['values']
            if vals and vals[0] == account:
                self.tree.item(iid, values=(account, status, detail))
                return
        self.tree.insert('', 'end', values=(account, status, detail))

    def log_clear(self):
        self.log.config(state='normal')
        self.log.delete('1.0', 'end')
        self.log.config(state='disabled')

    async def run_parallel_gui(self):
        accounts_path = self.accounts_file
        codes_path = self.codes_file
        codes = read_codes(codes_path)

        if not codes:
            self.log_write("Không có code để test!")
            self.is_running = False
            self.btn_start.config(state='normal')
            self.btn_stop.config(state='disabled')
            return

        # Đọc trước tổng số tài khoản
        all_accounts = read_accounts(accounts_path)
        total = len(all_accounts)
        self.update_progress(0, total)
        self.tree.delete(*self.tree.get_children())
        self.log_write(f"Tổng số tài khoản: {total}")
        self.done_count = 0
        self.error_count = 0
        self.lock = threading.Lock()

        async def worker_gui_pro(browser_name):
            while True:
                if self.stop_flag:
                    self.log_write(f"[WORKER {browser_name}] Đã dừng theo yêu cầu!")
                    break
                acc = pop_next_account(accounts_path)
                if not acc:
                    self.log_write(f"[WORKER {browser_name}] Không còn tài khoản nào để xử lý!")
                    break
                self.log_write(f"[WORKER {browser_name}] Bắt đầu redeem cho account: {acc['username']}")
                self.update_tree(acc['username'], 'Đang chạy', '')
                try:
                    await test_login_and_redeem(acc, codes, browser_name)
                    self.log_write(f"[WORKER {browser_name}] Đã hoàn thành account: {acc['username']}")
                    self.update_tree(acc['username'], 'Thành công', 'Đã nhập xong code')
                    with self.lock:
                        self.done_count += 1
                except Exception as e:
                    self.log_write(f"[WORKER {browser_name}] Lỗi với account {acc['username']}: {e}")
                    self.update_tree(acc['username'], 'Lỗi', str(e))
                    with self.lock:
                        self.error_count += 1
                # Cập nhật progressbar
                with self.lock:
                    self.update_progress(self.done_count + self.error_count, total)

        await asyncio.gather(
            worker_gui_pro("chromium"),
            worker_gui_pro("firefox"),
            worker_gui_pro("webkit")
        )

        if self.stop_flag:
            self.log_write("\n[ĐÃ DỪNG] Đã dừng theo yêu cầu người dùng!")
            messagebox.showinfo("Đã dừng", "Đã dừng theo yêu cầu người dùng!")
        else:
            self.log_write(
                f"\n[HOÀN THÀNH] Không còn tài khoản nào trong danh sách!\n"
                f"Thành công: {self.done_count} | Lỗi: {self.error_count}"
            )
            messagebox.showinfo(
                "Hoàn thành",
                f"Đã xử lý xong!\nThành công: {self.done_count} | Lỗi: {self.error_count}"
            )
        self.is_running = False
        self.btn_start.config(state='normal')
        self.btn_stop.config(state='disabled')


if __name__ == "__main__":
    # Tạo thư mục data nếu chưa tồn tại
    os.makedirs(DATA_DIR, exist_ok=True)

    # Mặc định mở GUI, chỉ chạy CLI nếu có tham số --cli
    if len(sys.argv) > 1 and sys.argv[1] == '--cli':
        # Chế độ CLI
        ACCOUNTS_TXT = os.path.join(DATA_DIR, 'accounts.txt')
        CODES_TXT = os.path.join(DATA_DIR, 'redeem-codes.txt')
        codes = read_codes(CODES_TXT)
        if codes:
            async def worker(browser_name):
                while True:
                    acc = pop_next_account(ACCOUNTS_TXT)
                    if not acc:
                        print(f"[WORKER {browser_name}] Không còn tài khoản nào để xử lý!")
                        break
                    print(f"[WORKER {browser_name}] Bắt đầu redeem cho account: {acc['username']}")
                    try:
                        await test_login_and_redeem(acc, codes, browser_name)
                        print(f"[WORKER {browser_name}] Đã hoàn thành account: {acc['username']}")
                    except Exception as e:
                        print(f"[WORKER {browser_name}] Lỗi với account {acc['username']}: {e}")

            async def run_parallel():
                await asyncio.gather(
                    worker("chromium"),
                    worker("firefox"),
                    worker("webkit")
                )

            asyncio.run(run_parallel())
        else:
            print("Không có code để test!")
    else:
        # Mặc định mở GUI
        root = tk.Tk()
        root.geometry("800x600")
        app = RedeemGUI(root)
        root.mainloop()

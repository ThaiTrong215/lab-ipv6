# Hướng dẫn Triển khai IPv6 Monitor lên Server Online

## Tổng quan Kiến trúc

```
┌─────────────────┐      ┌──────────────────┐      ┌─────────────────┐
│  Trình duyệt    │ ──►  │   Nginx (:80)    │ ──►  │  Python (:8000) │
│  (Mọi người)    │ ◄──  │   Reverse Proxy  │ ◄──  │  FastAPI Server │
└─────────────────┘      └──────────────────┘      └─────────────────┘
                                                          │
                                                    ┌─────▼─────┐
                                                    │  Excel     │
                                                    │  Data File │
                                                    └───────────┘
```

## Yêu cầu Tối thiểu

| Hạng mục        | Chi tiết                              |
|-----------------|---------------------------------------|
| Server OS       | Ubuntu 20.04+ hoặc CentOS 7+         |
| CPU / RAM       | 1 vCPU / 1 GB RAM (tối thiểu)        |
| IP Public       | Có (để trỏ tên miền về)              |
| Tên miền        | `ipv6.hoidauchan.click`               |
| Quyền truy cập  | Root hoặc sudo                       |

---

## Các bước Triển khai (Chi tiết từng bước)

### Bước 1: Trỏ DNS tên miền

Truy cập hệ thống quản lý DNS của tên miền bạn muốn sử dụng, tạo bản ghi:

```
Loại: A Record
Tên:  ipv6
Giá trị: <IP PUBLIC CỦA SERVER>
TTL:  300
```

> ⏳ Chờ DNS propagate khoảng 5-10 phút.

---

### Bước 2: Upload mã nguồn lên Server

Trên máy tính cá nhân (Windows), mở **PowerShell** tại thư mục dự án và chạy:

```powershell
# Cách 1: Dùng SCP (nếu có OpenSSH)
scp -r . root@<IP_SERVER>:/opt/ipv6-monitor/

# Cách 2: Dùng WinSCP / FileZilla
# Kết nối SFTP đến Server, copy toàn bộ thư mục ipv6-monitor vào /opt/ipv6-monitor/
```

---

### Bước 3: Chạy Script Tự động

SSH vào Server và chạy script deploy tôi đã tạo sẵn:

```bash
ssh root@<IP_SERVER>

cd /opt/ipv6-monitor/deploy
chmod +x setup.sh
sudo bash setup.sh
```

Script sẽ tự động:
1. ✅ Cài Python3, pip, Nginx
2. ✅ Tạo Virtual Environment và cài thư viện
3. ✅ Tạo Systemd Service (app chạy nền 24/7, tự restart)
4. ✅ Cấu hình Nginx reverse proxy cho tên miền
5. ✅ (Tuỳ chọn) Cài SSL Let's Encrypt miễn phí

---

### Bước 4: Kiểm tra

Mở trình duyệt và truy cập:

```
http://ipv6.hoidauchan.click     (HTTP)
https://ipv6.hoidauchan.click    (HTTPS - nếu đã cài SSL)
```

Nếu thấy giao diện Dashboard → **Thành công!** 🎉

---

## Lệnh Quản trị thường dùng

```bash
# Xem trạng thái ứng dụng
sudo systemctl status ipv6-monitor

# Khởi động lại ứng dụng (sau khi sửa code)
sudo systemctl restart ipv6-monitor

# Xem log realtime
sudo journalctl -u ipv6-monitor -f

# Dừng ứng dụng
sudo systemctl stop ipv6-monitor

# Tải file Excel về máy cá nhân (để làm báo cáo)
scp root@<IP_SERVER>:/opt/ipv6-monitor/ipv6_data.xlsx ./
```

---

## Lưu ý Quan trọng

1. **Bảo mật (Nếu cần):** Hiện tại tool chưa có đăng nhập (Login). Nếu muốn chỉ cho người nội bộ xem, bạn có thể:
   - Giới hạn IP truy cập trong Nginx config (`allow`/`deny`)
   - Hoặc yêu cầu tôi bổ sung trang Login với mật khẩu
2. **Backup dữ liệu:** File `ipv6_data.xlsx` trên server chính là "cơ sở dữ liệu". Hãy backup định kỳ.
3. **Cập nhật code:** Khi tôi cập nhật mã nguồn mới, bạn chỉ cần upload đè lên Server và chạy `sudo systemctl restart ipv6-monitor`.

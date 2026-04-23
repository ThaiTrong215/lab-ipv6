#!/bin/bash
# ============================================================
# IPv6 Resource Monitor - Script Triển khai Tự động (Ubuntu/Debian)
# Chạy bằng: sudo bash setup.sh
# ============================================================

set -e

APP_DIR="/opt/ipv6-monitor"
APP_USER="ipv6monitor"
DOMAIN=""

echo "==========================================="
echo "  IPv6 Resource Monitor - Auto Deploy"
echo "==========================================="
echo ""

# Hỏi tên miền
read -p "Nhập tên miền bạn muốn sử dụng (VD: ipv6-monitor.matbao.com): " DOMAIN
if [ -z "$DOMAIN" ]; then
    echo "❌ Bạn chưa nhập tên miền. Thoát."
    exit 1
fi

echo ""
echo "📦 Bước 1: Cài đặt các gói cần thiết..."
apt-get update -y
apt-get install -y python3 python3-pip python3-venv nginx certbot python3-certbot-nginx

echo ""
echo "👤 Bước 2: Tạo user hệ thống..."
id -u $APP_USER &>/dev/null || useradd -r -s /bin/false $APP_USER

echo ""
echo "📂 Bước 3: Copy mã nguồn vào $APP_DIR..."
mkdir -p $APP_DIR
cp -r ../main.py ../requirements.txt ../ipv6_data.xlsx ../frontend $APP_DIR/
chown -R $APP_USER:$APP_USER $APP_DIR

echo ""
echo "🐍 Bước 4: Tạo Virtual Environment và cài thư viện Python..."
cd $APP_DIR
python3 -m venv venv
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
deactivate

echo ""
echo "⚙️  Bước 5: Tạo Systemd Service (chạy nền 24/7)..."
cat > /etc/systemd/system/ipv6-monitor.service << EOF
[Unit]
Description=IPv6 Resource Monitor - FastAPI Server
After=network.target

[Service]
User=$APP_USER
Group=$APP_USER
WorkingDirectory=$APP_DIR
ExecStart=$APP_DIR/venv/bin/python main.py
Restart=always
RestartSec=5
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable ipv6-monitor
systemctl start ipv6-monitor

echo ""
echo "🌐 Bước 6: Cấu hình Nginx Reverse Proxy cho domain: $DOMAIN ..."
cat > /etc/nginx/sites-available/ipv6-monitor << EOF
server {
    listen 80;
    server_name $DOMAIN;

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host \$host;
        proxy_set_header X-Real-IP \$remote_addr;
        proxy_set_header X-Forwarded-For \$proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto \$scheme;
    }

    # Cho phép upload file Excel lớn (nếu cần sau này)
    client_max_body_size 10M;
}
EOF

ln -sf /etc/nginx/sites-available/ipv6-monitor /etc/nginx/sites-enabled/
nginx -t && systemctl reload nginx

echo ""
echo "🔒 Bước 7: Cài đặt SSL Let's Encrypt (HTTPS miễn phí)..."
echo "   Lưu ý: Bạn cần trỏ DNS A Record của $DOMAIN về IP server này trước!"
read -p "Bạn đã trỏ DNS chưa? Có muốn cài SSL ngay không? (y/n): " INSTALL_SSL

if [ "$INSTALL_SSL" = "y" ]; then
    certbot --nginx -d $DOMAIN --non-interactive --agree-tos --email admin@$DOMAIN
    echo "✅ SSL đã được cài đặt thành công!"
else
    echo "⏭️  Bỏ qua SSL. Bạn có thể cài sau bằng lệnh: sudo certbot --nginx -d $DOMAIN"
fi

echo ""
echo "==========================================="
echo "  ✅ TRIỂN KHAI HOÀN TẤT!"
echo "==========================================="
echo ""
echo "  🌍 Truy cập tool tại:  http://$DOMAIN"
echo "  📁 Thư mục ứng dụng:   $APP_DIR"
echo "  📊 File Excel dữ liệu: $APP_DIR/ipv6_data.xlsx"
echo ""
echo "  Các lệnh quản lý:"
echo "    sudo systemctl status ipv6-monitor   # Xem trạng thái"
echo "    sudo systemctl restart ipv6-monitor  # Khởi động lại"
echo "    sudo journalctl -u ipv6-monitor -f   # Xem log realtime"
echo ""
echo "==========================================="

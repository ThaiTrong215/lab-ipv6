from fastapi import FastAPI, File, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
import uvicorn
import pandas as pd
import asyncio
import os
import subprocess
from dotenv import load_dotenv
from loguru import logger
import google.generativeai as genai

from pydantic import BaseModel
from typing import Optional

# Load environment variables
load_dotenv()

APP_HOST = os.getenv("APP_HOST", "0.0.0.0")
APP_PORT = int(os.getenv("APP_PORT", 8000))
EXCEL_FILE = os.getenv("EXCEL_FILE", "ipv6_data.xlsx")
UPDATE_INTERVAL = int(os.getenv("UPDATE_INTERVAL", 5))
PING_TIMEOUT = int(os.getenv("PING_TIMEOUT", 1000))

# Gemini Config
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
gemini_model = None
SELECTED_MODEL_NAME = "gemini-1.5-flash" # Default

if GEMINI_API_KEY and GEMINI_API_KEY != "YOUR_GEMINI_API_KEY_HERE":
    try:
        genai.configure(api_key=GEMINI_API_KEY)
        
        # Discover available models
        available_models = [m.name for m in genai.list_models() if 'generateContent' in m.supported_generation_methods]
        logger.info(f"Các model AI khả dụng cho tài khoản của bạn: {available_models}")
        
        # Priority: 1.5 Flash -> 1.5 Pro -> 1.0 Pro
        if "models/gemini-1.5-flash" in available_models:
            SELECTED_MODEL_NAME = "gemini-1.5-flash"
        elif "models/gemini-1.5-pro" in available_models:
            SELECTED_MODEL_NAME = "gemini-1.5-pro"
        elif "models/gemini-pro" in available_models:
            SELECTED_MODEL_NAME = "gemini-pro"
        elif available_models:
            SELECTED_MODEL_NAME = available_models[0].replace("models/", "")
            
        gemini_model = genai.GenerativeModel(SELECTED_MODEL_NAME)
        logger.success(f"Đã chọn Model: {SELECTED_MODEL_NAME} để chẩn đoán.")
    except Exception as e:
        logger.error(f"Không thể cấu hình Gemini AI: {e}")
        gemini_model = None
else:
    logger.warning("Gemini API Key trống. Đang dùng chế độ chẩn đoán nội bộ.")

class ServerData(BaseModel):
    Hostname: str
    Role: str
    IPv4: str
    IPv6: Optional[str] = None
    Prefix: str

app = FastAPI()

# Allow CORS for front-end access
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Global memory to cache the statuses
cached_data = []

def check_ping(ip: str) -> dict:
    """Robust ping check returning detailed status"""
    try:
        if ":" in ip: # IPv6
            res = subprocess.run(["ping", "-6", "-n", "1", "-w", str(PING_TIMEOUT), ip], capture_output=True, text=True)
        else: # IPv4
            res = subprocess.run(["ping", "-n", "1", "-w", str(PING_TIMEOUT), ip], capture_output=True, text=True)
            
        output = res.stdout.lower()
        error = res.stderr.lower()
        
        if any(ind in output for ind in ["ttl=", "bytes=", "time=", "time<", "reply from"]):
            return {"status": "Online", "detail": "Phản hồi thành công"}
        elif "timed out" in output:
            return {"status": "Offline", "detail": "Hết thời gian chờ (Request timed out)"}
        elif "unreachable" in output:
            return {"status": "Offline", "detail": "Không thể kết nối tới đích (Unreachable)"}
        elif "could not find host" in output or "could not find host" in error:
            return {"status": "Non-existent", "detail": "Địa chỉ hoặc Hostname không tồn tại"}
        else:
            return {"status": "Offline", "detail": "Lỗi kết nối không xác định"}
            
    except Exception as e:
        logger.error(f"Ping Error on {ip}: {e}")
        return {"status": "Error", "detail": str(e)}

def read_and_ping():
    global cached_data
    if not os.path.exists(EXCEL_FILE):
        logger.warning(f"File {EXCEL_FILE} not found. Waiting...")
        return
    
    try:
        df = pd.read_excel(EXCEL_FILE)
        df.fillna("N/A", inplace=True)
        new_data = []
        for index, row in df.iterrows():
            ipv6 = row.get("IPv6 Address (ULA)", "")
            status = "Unknown"
            detail = ""
            if ipv6 and str(ipv6) != "N/A" and str(ipv6).strip() != "":
                ipv6 = str(ipv6).strip()
                ping_res = check_ping(ipv6)
                status = ping_res["status"]
                detail = ping_res["detail"]
            else:
                status = "N/A"
                detail = "Không có địa chỉ IPv6 để giám sát"
            
            new_data.append({
                "Hostname": str(row.get("Hostname", "Unknown")),
                "Role": str(row.get("Role", "Unknown")),
                "IPv4": str(row.get("IPv4 Address", "Unknown")),
                "IPv6": str(ipv6),
                "Prefix": str(row.get("Subnet Mask / Prefix", "Unknown")),
                "Status": status,
                "Detail": detail
            })
        cached_data = new_data[::-1]
        logger.info(f"Updated status for {len(cached_data)} servers.")
    except Exception as e:
        logger.error(f"Error reading excel file: {e}")

async def background_task():
    """Background task to continuously poll the excel file and ping the servers."""
    while True:
        # Run synchronous code in an executor to avoid blocking the event loop
        await asyncio.to_thread(read_and_ping)
        await asyncio.sleep(UPDATE_INTERVAL)  # Auto update based on config

@app.on_event("startup")
async def startup_event():
    # Start the background polling task
    asyncio.create_task(background_task())

@app.get("/api/resources")
def get_resources():
    return {"status": "success", "data": cached_data}

@app.post("/api/resources")
def add_resource(data: ServerData):
    """API endpoint to add a new server/IP to the Excel file"""
    try:
        new_row = {
            "Hostname": data.Hostname,
            "Role": data.Role,
            "IPv4 Address": data.IPv4,
            "IPv6 Address (ULA)": data.IPv6,
            "Subnet Mask / Prefix": data.Prefix
        }
        
        # Read existing or create new
        if os.path.exists(EXCEL_FILE):
            df = pd.read_excel(EXCEL_FILE)
        else:
            df = pd.DataFrame(columns=["Hostname", "Role", "IPv4 Address", "IPv6 Address (ULA)", "Subnet Mask / Prefix"])
            
        # Append new row
        new_df = pd.DataFrame([new_row])
        df = pd.concat([df, new_df], ignore_index=True)
        
        # Save back to excel
        df.to_excel(EXCEL_FILE, index=False)
        
        # Trigger an immediate read
        read_and_ping()
        
        return {"status": "success", "message": "Server added successfully"}
    except Exception as e:
        return {"status": "error", "message": f"Could not write to excel file: {e}"}

@app.put("/api/resources/{hostname}")
def update_resource(hostname: str, data: ServerData):
    """API endpoint to update an existing server's data"""
    try:
        if not os.path.exists(EXCEL_FILE):
            return {"status": "error", "message": "Excel file not found"}
            
        df = pd.read_excel(EXCEL_FILE)
        
        # Find index of the row to update
        idx = df.index[df['Hostname'] == hostname].tolist()
        if not idx:
            return {"status": "error", "message": "Server not found"}
            
        # Update row
        df.loc[idx[0], "Role"] = data.Role
        df.loc[idx[0], "IPv4 Address"] = data.IPv4
        df.loc[idx[0], "IPv6 Address (ULA)"] = data.IPv6
        df.loc[idx[0], "Subnet Mask / Prefix"] = data.Prefix
        # Note: We don't update Hostname as it is the key in this simple logic
        
        df.to_excel(EXCEL_FILE, index=False)
        read_and_ping()
        return {"status": "success", "message": "Server updated successfully"}
    except Exception as e:
        return {"status": "error", "message": f"Could not update excel file: {e}"}

@app.post("/api/import")
async def import_excel(file: UploadFile = File(...)):
    """API endpoint to bulk import servers from an uploaded Excel file"""
    try:
        # Save temp file
        temp_path = "temp_import.xlsx"
        with open(temp_path, "wb") as buffer:
            content = await file.read()
            buffer.write(content)
            
        # Read the uploaded file
        new_df = pd.read_excel(temp_path)
        
        # Normalize column names (strip spaces and case-insensitive check)
        new_df.columns = [str(c).strip() for c in new_df.columns]
        
        required_cols = ["Hostname", "Role", "IPv4 Address", "IPv6 Address (ULA)", "Subnet Mask / Prefix"]
        current_cols = [c.lower() for c in new_df.columns]
        
        for col in required_cols:
            if col.lower() not in current_cols:
                os.remove(temp_path)
                return {"status": "error", "message": f"Thiếu cột bắt buộc: '{col}'. Vui lòng kiểm tra chính xác tên cột (có thể thừa/thiếu dấu cách)."}
        
        # Map original casing to normalized if needed, or just ensure they match for logic
        # For simplicity, we assume the user follows the template but we allow slight case diffs
        # Let's remap columns to exact required names for the rest of the logic
        col_map = {c.lower(): c for c in required_cols}
        new_df.columns = [col_map.get(c.lower(), c) for c in new_df.columns]
        
        # Identify duplicates before merging
        dup_hostnames = []
        dup_v4 = []
        dup_v6 = []
        
        if os.path.exists(EXCEL_FILE):
            existing_df = pd.read_excel(EXCEL_FILE)
            
            # Hostnames
            h_overlap = new_df[new_df['Hostname'].isin(existing_df['Hostname'])]['Hostname'].unique().tolist()
            dup_hostnames.extend(h_overlap)
            
            # IPv4
            new_v4_list = new_df['IPv4 Address'].dropna().unique().tolist()
            v4_overlap = existing_df[existing_df['IPv4 Address'].isin(new_v4_list)]['IPv4 Address'].unique().tolist()
            dup_v4.extend(v4_overlap)
            
            # IPv6
            new_v6_list = new_df['IPv6 Address (ULA)'].dropna().unique().tolist()
            v6_overlap = existing_df[existing_df['IPv6 Address (ULA)'].isin(new_v6_list)]['IPv6 Address (ULA)'].unique().tolist()
            dup_v6.extend(v6_overlap)

            # Combine and Drop duplicates logic (keeping latest)
            df = pd.concat([existing_df, new_df], ignore_index=True)
            df.drop_duplicates(subset=['Hostname'], keep='last', inplace=True)
            
            # IPv4 dedupe (ignoring N/A)
            mask_v4 = df['IPv4 Address'].notna() & (df['IPv4 Address'] != 'N/A')
            v4_uniques = df[mask_v4].drop_duplicates(subset=['IPv4 Address'], keep='last')
            df = pd.concat([df[~mask_v4], v4_uniques], ignore_index=True)
            
            # IPv6 dedupe (ignoring N/A)
            mask_v6 = df['IPv6 Address (ULA)'].notna() & (df['IPv6 Address (ULA)'] != 'N/A')
            v6_uniques = df[mask_v6].drop_duplicates(subset=['IPv6 Address (ULA)'], keep='last')
            df = pd.concat([df[~mask_v6], v6_uniques], ignore_index=True)
        else:
            df = new_df
            
        df.to_excel(EXCEL_FILE, index=False)
        os.remove(temp_path)
        read_and_ping()
        
        # Calculate statistics
        num_updated = len(set(dup_hostnames + dup_v4 + dup_v6))
        num_new = len(new_df) - len(dup_hostnames) # Simplified: Hostname is primary key for 'new'
        if num_new < 0: num_new = 0 # Safety
        
        return {
            "status": "success", 
            "num_new": num_new,
            "num_updated": num_updated,
            "duplicates": {
                "hostnames": dup_hostnames,
                "ipv4": dup_v4,
                "ipv6": dup_v6
            }
        }
    except Exception as e:
        if os.path.exists("temp_import.xlsx"): os.remove("temp_import.xlsx")
        return {"status": "error", "message": f"Lỗi Import: {e}"}

def get_ai_text(server):
    """Helper to generate AI diagnostic text for export"""
    status = server.get("Status", "Unknown")
    detail = server.get("Detail", "")
    ipv6 = server.get("IPv6", "")
    hostname = server.get("Hostname", "Unknown")
    
    if status == "Online":
        return f"Hoạt động tốt. Phản hồi ICMPv6 tại {ipv6}. Chi tiết: {detail}"
    elif status == "Offline":
        return f"Lỗi kết nối. Không phản hồi ping. Kiểm tra firewall hoặc định tuyến. Chi tiết: {detail}"
    elif status == "Non-existent":
        return f"Địa chỉ không tồn tại. Kiểm tra lại cú pháp IPv6 hoặc cấu hình thiết bị. Chi tiết: {detail}"
    return "Đang thu thập dữ liệu..."

@app.get("/api/export")
def export_excel():
    """API endpoint to export current server list with diagnostic details"""
    try:
        if not cached_data:
            return {"status": "error", "message": "Không có dữ liệu để export"}
            
        export_list = []
        for s in cached_data:
            export_list.append({
                "Hostname": s["Hostname"],
                "Role": s["Role"],
                "IPv4 Address": s["IPv4"],
                "IPv6 Address (ULA)": s["IPv6"],
                "Subnet Mask / Prefix": s["Prefix"],
                "Trạng thái": s["Status"],
                "Chi tiết kỹ thuật": s["Detail"],
                "Chẩn đoán AI": get_ai_text(s)
            })
            
        df = pd.DataFrame(export_list)
        export_path = "ipv6_export_report.xlsx"
        df.to_excel(export_path, index=False)
        
        return FileResponse(
            export_path, 
            filename="Bao_cao_Giam_sat_IPv6.xlsx",
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        )
    except Exception as e:
        return {"status": "error", "message": f"Lỗi Export: {e}"}



@app.get("/api/ai-diag/{hostname}")
async def ai_diagnosis(hostname: str):
    """Enhanced AI diagnosis using Gemini API with local fallback"""
    server = next((s for s in cached_data if s["Hostname"] == hostname), None)
    
    if not server:
        return {"status": "error", "message": "Server not found"}
    
    status = server.get("Status", "Unknown")
    detail = server.get("Detail", "").lower()
    ipv6 = server.get("IPv6", "")
    role = server.get("Role", "Unknown")
    
    # Try Gemini if enabled
    debug_info = ""
    if gemini_model:
        try:
            logger.info(f"Đang yêu cầu {SELECTED_MODEL_NAME} cho {hostname}...")
            # Prompt siêu ngắn gọn
            prompt = f"""
            Bạn là chuyên gia hạ tầng mạng IPv6. Hãy chẩn đoán máy chủ {hostname} ({role}) tại {ipv6}.
            Trạng thái hiện tại: {status}, Mã lỗi: {detail}.
            
            Yêu cầu khắt khe:
            1. Trả lời cực kỳ ngắn gọn (tối đa 3-4 câu).
            2. Chỉ nêu 1 nguyên nhân chính và 2 hành động khắc phục nhanh.
            3. Trình bày bằng tiếng Việt, định dạng Markdown đẹp, dùng icon.
            4. Không giải thích lý thuyết.
            """
            
            response = gemini_model.generate_content(prompt)
            
            if response and response.text:
                logger.success(f"AI đã phản hồi cho {hostname}")
                return {"status": "success", "diagnosis": response.text}
            else:
                debug_info = "> ℹ️ Hệ thống: AI phản hồi trống.\n\n"
        except Exception as e:
            logger.error(f"Lỗi AI API: {e}")
            debug_info = f"> ⚠️ **Lỗi kết nối AI:** `{e}`\n\n"
    else:
        debug_info = "> ℹ️ Hệ thống: Chưa cấu hình AI Key.\n\n"

    # LOCAL LOGIC FALLBACK
    diagnosis_parts = [debug_info, f"### [Phân tích Hệ chuyên gia] {hostname}\n"]
    
    if status == "Online":
        diagnosis_parts.append(f"✅ **Trạng thái: Kết nối Hoạt động**\n\n"
                                f"Hệ thống đã xác nhận máy chủ phản hồi tại `{ipv6}`.\n"
                                f"- **Phân tích:** Đường truyền ổn định, giao thức ICMPv6 được thông suốt.\n"
                                f"- **Khuyến nghị:** Duy trì giám sát định kỳ.")
    
    elif status == "Offline":
        diagnosis_parts.append(f"❌ **Trạng thái: Lỗi kết nối (Offline)**\n")
        
        if "timed out" in detail or "timeout" in detail:
            diagnosis_parts.append(f"**Phát hiện: Request Timed Out**\n"
                                    f"Gói tin đã được gửi đi nhưng không có phản hồi về.\n"
                                    f"- **Chẩn đoán:** Có thể máy chủ đã tắt, hoặc Tường lửa (Firewall) đang chặn ICMPv6.\n"
                                    f"- **Hành động:** Kiểm tra `ip6tables` (Linux) hoặc `Advanced Security Firewall` (Windows) tại đầu nhận.")
        elif "unreachable" in detail:
            diagnosis_parts.append(f"**Phát hiện: Destination Unreachable**\n"
                                    f"Hệ thống mạng không tìm thấy đường đi đến máy chủ.\n"
                                    f"- **Chẩn đoán:** Lỗi cấu hình định tuyến (Routing) hoặc địa chỉ Gateway chưa chính xác.\n"
                                    f"- **Hành động:** Chạy lệnh `tracert -6 {hostname}` để tìm điểm ngắt quãng.")
        elif "expired" in detail:
            diagnosis_parts.append(f"**Phát hiện: TTL Expired in Transit**\n"
                                    f"Gói tin bị hủy vì vượt quá số chặng cho phép.\n"
                                    f"- **Chẩn đoán:** Có hiện tượng **Vòng lặp định tuyến (Routing Loop)** trong mạng nội bộ.\n"
                                    f"- **Hành động:** Kiểm tra lại bảng định tuyến trên các Router trung gian.")
        elif "failure" in detail or "transmit failed" in detail:
            diagnosis_parts.append(f"**Phát hiện: General Failure**\n"
                                    f"Lỗi xuất phát từ chính card mạng của máy giám sát.\n"
                                    f"- **Chẩn đoán:** Giao thức IPv6 chưa được kích hoạt trên Card mạng hoặc chưa có địa chỉ IPv6 Link-Local.\n"
                                    f"- **Hành động:** Kiểm tra lại thiết lập Card mạng cục bộ.")
        else:
            diagnosis_parts.append(f"**Phát hiện lỗi:** `{detail}`\n"
                                    f"- **Khuyến nghị:** Kiểm tra vật lý thiết bị (cáp mạng, nguồn).")

    elif status == "Non-existent":
        diagnosis_parts.append(f"🚫 **Trạng thái: Địa chỉ không hợp lệ**\n\n"
                                f"Địa chỉ `{ipv6}` không thể định danh.\n"
                                f"- **Phân tích:** Đây là lỗi định dạng hoặc IP này không tồn tại trong hệ thống mạng.\n"
                                f"- **Hành động:** Kiểm tra lại cấu hình gán IP cho thiết bị.")
    else:
        diagnosis_parts.append(f"⚠️ **Trạng thái: Đang cập nhật dữ liệu...**")

    return {"status": "success", "diagnosis": "\n".join(diagnosis_parts)}

# Mount static files for the frontend
app.mount("/static", StaticFiles(directory="frontend"), name="static")

@app.get("/")
def serve_index():
    return FileResponse("frontend/index.html")

if __name__ == "__main__":
    print("\n" + "="*50)
    print("PHAN MEM GIAM SAT IPV6 DANG CHAY!")
    print("Truy cap giao dien tai: http://localhost:8000")
    print("="*50 + "\n")
    
    logger.info(f"Starting server on {APP_HOST}:{APP_PORT}")
    uvicorn.run(app, host=APP_HOST, port=APP_PORT)

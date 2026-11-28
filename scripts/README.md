# Hướng Dẫn Sử Dụng Script Dịch Tự Động Toàn Bộ Dự Án Sang Tiếng Việt

Bộ công cụ `scripts/translate_handbook.py` cho phép bạn dịch tự động toàn bộ 500+ chương Markdown trong hai thư mục:
1. `程序员的副业赚钱宝典/` (Cẩm nang kiếm tiền nghề tay trái cho lập trình viên - hơn 440 chương)
2. `创业者早期的烦恼树洞/` (Gỡ rối cho nhà sáng lập startup giai đoạn đầu - hơn 70 chương)

---

## 1. Tính Năng Nổi Bật

- **Bảo toàn cú pháp Markdown**: Giữ nguyên vẹn toàn bộ khối mã lệnh (code blocks ` ``` `), bảng biểu, danh sách, đường dẫn link `[tên](url)` và ký hiệu số học/tiền tệ.
- **Cơ chế Cache & Tiếp tục (Resume)**: Ghi nhớ các file đã dịch xong vào `.translate_cache.json`. Nếu tiến trình bị dừng giữa chừng (mất mạng, hết pin), lần chạy tiếp theo sẽ tự động tiếp tục các file còn lại mà không dịch trùng lặp.
- **Tự động sao lưu an toàn**: Tự động lưu bản gốc sang thư mục `.backup_original/` trước khi dịch ghi đè.
- **Hỗ trợ 2 chế độ Engine**:
  - `google` (Mặc định, hoàn toàn miễn phí, không yêu cầu API key).
  - `openai` (Dùng các mô hình LLM chất lượng cao như OpenAI GPT-4o-mini, DeepSeek V3, Ollama nội bộ).

---

## 2. Cách Chạy Script

### Chế độ 1: Dùng Google Translate miễn phí (Khuyên dùng thử nghiệm)

Dịch thử nghiệm 3 file đầu tiên để kiểm tra kết quả:
```bash
python3 scripts/translate_handbook.py --limit 3
```

Dịch toàn bộ tất cả hơn 500 chương:
```bash
python3 scripts/translate_handbook.py
```

Chỉ dịch thư mục lập trình viên (`programmer`):
```bash
python3 scripts/translate_handbook.py --dir programmer
```

Chỉ dịch thư mục cẩm nang startup (`startup`):
```bash
python3 scripts/translate_handbook.py --dir startup
```

---

### Chế độ 2: Dùng LLM (OpenAI / DeepSeek / Ollama) để dịch văn phong chuẩn xác nhất

Dùng mô hình `gpt-4o-mini` của OpenAI:
```bash
export OPENAI_API_KEY="sk-..."
python3 scripts/translate_handbook.py --engine openai --model gpt-4o-mini
```

Dùng mô hình DeepSeek qua endpoint OpenAI-compatible:
```bash
python3 scripts/translate_handbook.py \
  --engine openai \
  --api-key "your_deepseek_api_key" \
  --base-url "https://api.deepseek.com/v1" \
  --model "deepseek-chat"
```

Dùng mô hình Ollama chạy trực tiếp trên máy local:
```bash
python3 scripts/translate_handbook.py \
  --engine openai \
  --api-key "ollama" \
  --base-url "http://localhost:11434/v1" \
  --model "qwen2.5:7b"
```

---

## 3. Các Tham Số Tùy Chọn

| Tham số | Ý nghĩa | Mặc định |
| :--- | :--- | :--- |
| `--dir` | Chọn thư mục dịch: `all`, `programmer`, hoặc `startup` | `all` |
| `--engine` | Chọn engine: `google` hoặc `openai` | `google` |
| `--limit` | Giới hạn số file cần dịch (tiện để chạy thử 1-5 file trước) | `0` (dịch hết) |
| `--delay` | Thời gian nghỉ giữa các request (tránh nghẽn mạng) | `0.3` (giây) |
| `--force` | Bắt buộc dịch lại từ đầu (bỏ qua cache) | `False` |
| `--backup` | Tự động sao lưu bản gốc vào `.backup_original/` | `True` |

---

## 4. Khôi Phục Bản Gốc Khi Cần

Nếu muốn quay lại bản gốc tiếng Trung bất kỳ lúc nào:
```bash
cp -r .backup_original/* ./
```
hoặc dùng git:
```bash
git checkout -- 程序员的副业赚钱宝典/ 创业者早期的烦恼树洞/
```

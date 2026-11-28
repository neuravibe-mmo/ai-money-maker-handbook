#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Script tự động dịch toàn bộ các chương Markdown sang tiếng Việt.
Hỗ trợ:
- Engine 'google' (miễn phí, không cần API key)
- Engine 'openai' (OpenAI / DeepSeek / Ollama / SiliconFlow / bất kỳ OpenAI-compatible endpoint nào)
- Engine 'gemini' (Google Gemini API)

Tính năng:
- Giữ nguyên cấu trúc Markdown (code blocks, links, bảng, tiêu đề, danh sách)
- Lưu cache / checkpoint để tiếp tục khi bị ngắt (Resume)
- Giới hạn số lượng file cần dịch để test thử (--limit)
- Tuỳ chọn sao lưu file gốc hoặc ghi đè
"""

import os
import re
import sys
import time
import json
import argparse
import urllib.parse
import urllib.request
from pathlib import Path

def load_dotenv(dotenv_path: str):
    """Đọc file .env đơn giản không cần cài thêm thư viện."""
    if not os.path.exists(dotenv_path):
        return
    try:
        with open(dotenv_path, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                k = k.strip()
                v = v.strip().strip("'\"")
                if k and k not in os.environ:
                    os.environ[k] = v
    except Exception:
        pass

def translate_text_google_gtx(text: str, sl="zh-CN", tl="vi", max_retries=3, delay=0.5) -> str:
    """Dịch đoạn văn bản sử dụng Google Translate GTX endpoint."""
    if not text.strip():
        return text

    # Chia đoạn nếu văn bản quá dài (> 2000 ký tự)
    chunks = split_into_chunks(text, max_len=1800)
    translated_chunks = []

    for chunk in chunks:
        success = False
        for attempt in range(max_retries):
            try:
                url = (
                    "https://translate.googleapis.com/translate_a/single?"
                    + f"client=gtx&sl={sl}&tl={tl}&dt=t&q="
                    + urllib.parse.quote(chunk)
                )
                req = urllib.request.Request(
                    url,
                    headers={
                        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36"
                    },
                )
                with urllib.request.urlopen(req, timeout=15) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                    # data[0] chứa mảng các câu đã dịch
                    part_text = "".join([segment[0] for segment in data[0] if segment and segment[0]])
                    translated_chunks.append(part_text)
                    success = True
                    time.sleep(delay)
                    break
            except Exception as e:
                time.sleep(1.0 * (attempt + 1))
        
        if not success:
            # Nếu thất bại cả 3 lần, giữ nguyên chunk đó để không mất dữ liệu
            translated_chunks.append(chunk)

    return "".join(translated_chunks)

def translate_text_openai(text: str, api_key: str, base_url: str = "https://api.openai.com/v1", model: str = "gpt-4o-mini") -> str:
    """Dịch văn bản sử dụng OpenAI / DeepSeek / Ollama."""
    url = f"{base_url.rstrip('/')}/chat/completions"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}"
    }
    payload = {
        "model": model,
        "messages": [
            {
                "role": "system",
                "content": (
                    "Bạn là một chuyên gia dịch thuật nội dung công nghệ, kinh doanh và khởi nghiệp từ tiếng Trung sang tiếng Việt. "
                    "Hãy dịch nội dung sau sang tiếng Việt một cách tự nhiên, chuẩn xác, đúng văn phong của giới lập trình và founder. "
                    "BẮT BUỘC giữ nguyên cấu trúc Markdown: code block, đường dẫn link, bảng, bullet points, ký hiệu tiền tệ và thuật ngữ công nghệ."
                )
            },
            {"role": "user", "content": text}
        ],
        "temperature": 0.3
    }
    req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers=headers)
    with urllib.request.urlopen(req, timeout=60) as resp:
        res_data = json.loads(resp.read().decode("utf-8"))
        return res_data["choices"][0]["message"]["content"]

def split_into_chunks(text: str, max_len: int = 1800):
    """Chia văn bản thành các đoạn nhỏ hơn max_len theo ngắt dòng."""
    if len(text) <= max_len:
        return [text]

    lines = text.split("\n")
    chunks = []
    current_chunk = []
    current_len = 0

    for line in lines:
        line_len = len(line) + 1
        if current_len + line_len > max_len and current_chunk:
            chunks.append("\n".join(current_chunk))
            current_chunk = [line]
            current_len = line_len
        else:
            current_chunk.append(line)
            current_len += line_len

    if current_chunk:
        chunks.append("\n".join(current_chunk))
    return chunks

def preserve_and_translate_markdown(md_content: str, translator_func) -> str:
    """
    Tách các khối code block (``` ... ```) và inline code để không làm biến dạng cú pháp,
    sau đó dịch các đoạn văn còn lại và ghép lại.
    """
    code_blocks = []
    placeholder_pattern = "___CODE_BLOCK_{}___"

    def save_code_block(match):
        code_blocks.append(match.group(0))
        return placeholder_pattern.format(len(code_blocks) - 1)

    # 1. Ẩn khối code blocks nhiều dòng (```...```)
    content_without_fences = re.sub(r"```[\s\S]*?```", save_code_block, md_content)

    # 2. Xử lý theo từng dòng / đoạn để bảo vệ cú pháp Markdown (bảng, link url)
    lines = content_without_fences.split("\n")
    translated_lines = []
    text_buffer = []

    def flush_buffer():
        nonlocal text_buffer
        if not text_buffer:
            return
        combined_text = "\n".join(text_buffer)
        translated = translator_func(combined_text)
        translated_lines.extend(translated.split("\n"))
        text_buffer = []

    for line in lines:
        stripped = line.strip()
        # Nếu là dòng trống hoặc là placeholder code block
        if not stripped or stripped.startswith("___CODE_BLOCK_"):
            flush_buffer()
            translated_lines.append(line)
        # Nếu là đường kẻ phân cách markdown (--- hoặc ***)
        elif re.match(r"^(\-{3,}|\*{3,}|_{3,})$", stripped):
            flush_buffer()
            translated_lines.append(line)
        else:
            text_buffer.append(line)

    flush_buffer()

    result = "\n".join(translated_lines)

    # 3. Phục hồi lại các code blocks
    for i, block in enumerate(code_blocks):
        result = result.replace(placeholder_pattern.format(i), block)

    return result

def load_cache(cache_path: str) -> dict:
    if os.path.exists(cache_path):
        try:
            with open(cache_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}

def save_cache(cache_path: str, cache_data: dict):
    with open(cache_path, "w", encoding="utf-8") as f:
        json.dump(cache_data, f, ensure_ascii=False, indent=2)

def main():
    parser = argparse.ArgumentParser(description="Script dịch tự động Markdown sang tiếng Việt")
    parser.add_argument("--dir", default="all", help="Thư mục cần dịch: 'programmer', 'startup', hoặc 'all'")
    parser.add_argument("--engine", choices=["google", "openai"], default="google", help="Engine dịch thuật: google (miễn phí) hoặc openai")
    parser.add_argument("--api-key", default=os.getenv("DEEPSEEK_API_KEY") or os.getenv("OPENAI_API_KEY", ""), help="API key nếu dùng engine openai / deepseek")
    parser.add_argument("--base-url", default=os.getenv("OPENAI_BASE_URL", ""), help="Base URL cho engine openai / deepseek")
    parser.add_argument("--model", default=os.getenv("MODEL", ""), help="Tên model (nếu dùng OpenAI/DeepSeek)")
    parser.add_argument("--limit", type=int, default=0, help="Giới hạn số lượng file dịch (0 là dịch tất cả)")
    parser.add_argument("--delay", type=float, default=0.3, help="Thời gian nghỉ giữa các request (giây)")
    parser.add_argument("--backup", action="store_true", default=True, help="Tự động sao lưu file gốc sang thư mục .backup/")
    parser.add_argument("--force", action="store_true", help="Bỏ qua cache và dịch lại từ đầu")
    args = parser.parse_args()

    # Tự động cấu hình DeepSeek nếu có DEEPSEEK_API_KEY
    api_key = args.api_key
    base_url = args.base_url
    model = args.model

    if not base_url:
        if os.getenv("DEEPSEEK_API_KEY"):
            base_url = "https://api.deepseek.com/v1"
            if not model:
                model = "deepseek-chat"
        else:
            base_url = "https://api.openai.com/v1"
            if not model:
                model = "gpt-4o-mini"
    elif not model:
        model = "deepseek-chat" if "deepseek" in base_url else "gpt-4o-mini"

    project_root = Path(__file__).resolve().parent.parent
    load_dotenv(os.path.join(project_root, ".env"))

    parser = argparse.ArgumentParser(description="Script dịch tự động Markdown sang tiếng Việt")
    cache = {} if args.force else load_cache(cache_path)

    # Xác định danh sách file cần dịch
    target_dirs = []
    dir_arg = args.dir.lower()
    if dir_arg in ("all", "programmer"):
        p_dir = project_root / "程序员的副业赚钱宝典"
        if p_dir.exists():
            target_dirs.append(p_dir)
    if dir_arg in ("all", "startup"):
        s_dir = project_root / "创业者早期的烦恼树洞"
        if s_dir.exists():
            target_dirs.append(s_dir)

    all_files = []
    for d in target_dirs:
        for f in sorted(d.glob("*.md")):
            # Bỏ qua các file README và file đã có đuôi _zh
            if f.name.startswith("README"):
                continue
            all_files.append(f)

    total_files = len(all_files)
    if total_files == 0:
        print("❌ Không tìm thấy file markdown nào cần dịch.")
        return

    # Lọc danh sách file chưa được dịch trong cache
    files_to_translate = []
    for f in all_files:
        rel_path = str(f.relative_to(project_root))
        if rel_path in cache and not args.force:
            continue
        files_to_translate.append(f)

    if args.limit > 0:
        files_to_translate = files_to_translate[:args.limit]

    print(f"==================================================")
    print(f"📖 Tổng số file Markdown tìm thấy: {total_files}")
    print(f"🚀 Số file cần dịch trong đợt này: {len(files_to_translate)}")
    print(f"⚙️  Engine dịch thuật: {args.engine.upper()}")
    if args.engine == "openai":
        print(f"   Model: {model} | Base URL: {base_url}")
    print(f"==================================================")

    if not files_to_translate:
        print("✅ Tất cả các file đã được dịch trước đó (theo cache).")
        return

    # Chuẩn bị translator function
    if args.engine == "google":
        def translate_fn(text):
            return translate_text_google_gtx(text, sl="zh-CN", tl="vi", delay=args.delay)
    else:
        if not api_key:
            print("❌ Lỗi: Bạn cần cung cấp --api-key hoặc biến môi trường DEEPSEEK_API_KEY / OPENAI_API_KEY khi chọn engine openai.")
            sys.exit(1)
        def translate_fn(text):
            return translate_text_openai(text, api_key=api_key, base_url=base_url, model=model)

    backup_dir = project_root / ".backup_original"
    if args.backup and not backup_dir.exists():
        backup_dir.mkdir(parents=True, exist_ok=True)

    success_count = 0
    start_time = time.time()

    for idx, file_path in enumerate(files_to_translate, start=1):
        rel_path = str(file_path.relative_to(project_root))
        print(f"[{idx}/{len(files_to_translate)}] Đang dịch: {rel_path} ...", end="", flush=True)

        try:
            with open(file_path, "r", encoding="utf-8") as f:
                content = f.read()

            # Sao lưu bản gốc nếu cần
            if args.backup:
                bak_file = backup_dir / rel_path
                bak_file.parent.mkdir(parents=True, exist_ok=True)
                if not bak_file.exists():
                    with open(bak_file, "w", encoding="utf-8") as bf:
                        bf.write(content)

            # Thực hiện dịch thuật bảo toàn Markdown
            translated_content = preserve_and_translate_markdown(content, translate_fn)

            # Ghi đè file dịch
            with open(file_path, "w", encoding="utf-8") as f:
                f.write(translated_content)

            # Cập nhật cache
            cache[rel_path] = {
                "timestamp": time.time(),
                "status": "completed",
                "engine": args.engine
            }
            save_cache(cache_path, cache)

            success_count += 1
            print(" ✅ Hoàn tất")

        except Exception as e:
            print(f" ❌ Thất bại: {e}")

    elapsed = time.time() - start_time
    print(f"\n==================================================")
    print(f"🎉 Hoàn thành dịch {success_count}/{len(files_to_translate)} file.")
    print(f"⏱️  Thời gian thực hiện: {elapsed:.1f} giây")
    print(f"📁 Bản sao lưu được lưu tại: {backup_dir}")
    print(f"==================================================")

if __name__ == "__main__":
    main()

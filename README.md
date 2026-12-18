# Blog Bình An / Peace (Hugo, song ngữ)

Mỗi bài là lời đọc của một video đã duyệt: bản Việt từ `content/script.txt`, bản Anh từ phụ đề EN (`exports/*.full-vN.en.srt`) và `publishing/youtube-en.md`. Video dài có tiêu đề chương theo mốc thời gian thật. Bài có video nhúng (bấm mới tải YouTube), schema Article + VideoObject, hreflang vi/en. Không có subscription hay thu phí: tắt site không ảnh hưởng ai.

- Tiếng Việt: `/` và `/bai-viet/<slug>/`
- English (cho người xem US): `/en/` và `/en/posts/<english-title>/`

## Tự động

1. Sau G4, cuối bước `run.py <dossier> en` gọi `tools/publish.py`: sinh lại bài (VI + EN), lấy ID video từ RSS kênh, commit và push repo blog. Chạy tay: `run.py <dossier> blog`.
2. GitHub Actions (`.github/workflows/pages.yml`) build khi có push và mỗi giờ một lần. Mỗi lần chạy lấy RSS kênh, gắn ID video mới vào `data/videos.json` (không cần API key), rồi build và đăng lên GitHub Pages.
3. Ngày bài = giờ đăng video (UTC+7) theo `00-lich-dang-2026-11-16.md`. Bài chưa tới giờ không được build, nên bài xuất hiện trong vòng 1 giờ sau khi video public.

Video đổi tiêu đề trên YouTube vẫn được gắn: khớp theo tiêu đề Việt/Anh, rồi theo giờ đăng (lệch dưới 3 giờ).

## Chạy tay

```powershell
python tools/sync_posts.py                # sinh lại content/vi + content/en (--check: chỉ báo cáo)
python tools/fetch_videos.py              # gắn ID video từ RSS
python tools/fetch_videos.py --tsv f.tsv  # gắn video cũ hơn 15 bài gần nhất (yt-dlp --flat-playlist)
hugo server                               # xem local ở http://localhost:1313
```

Không sửa tay file trong `content/vi/bai-viet/` và `content/en/posts/`: sửa dossier rồi chạy lại sync.

## Giao diện

Một họ chữ Literata (Google Fonts, đủ dấu tiếng Việt), nền đá vôi `#e8eae5`, chữ `#1e2422`, màu nhấn xanh đồng gỉ `#2f6f62`. Ghi chú bài (ngày, độ dài, chủ đề) nằm ở lề trái. Trang chủ mở bằng câu Sổ tay 1 bản dịch của kênh. CSS: `assets/css/main.css`.

## Còn phải làm khi muốn kiếm tiền

- Quảng cáo: điền `adsenseClient` và `adsenseSlot` trong `hugo.toml` sau khi AdSense duyệt site. Cần thêm trang chính sách quyền riêng tư và `static/ads.txt`. AdSense thường cần tên miền riêng (không duyệt `*.github.io`).
- Bài Short chỉ 150-450 chữ, dễ bị xem là nội dung mỏng; bài Long (2.000-8.000 chữ) là phần có giá trị SEO.

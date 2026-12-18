# Bài đọc dài cho Short

Mỗi Short có một file `<CODE>.md` (S1, S20...). `sync_posts.py` ghép nó vào bài blog: video, "Lời đọc trong video", rồi bài này. Long không cần file này (lời đọc đã dài, có chương).

Claude tự viết, không gọi Codex (quota thấp). Viết sau khi script chốt (G1/G2), trước giờ đăng; `publish.py` chỉ đẩy file lên repo public khi video đã tới giờ đăng.

## Khung

```
=== vi
description: 1-2 câu cho Google (<= 300 ký tự), có tên triết gia + chủ đề người ta hay tìm.
answer: 2-3 câu trả lời thẳng câu hỏi ở tiêu đề, nêu tên tác phẩm + đoạn. Hiện ở đầu bài, là chỗ AI hay trích.
about: Epictetus            (tên khớp data/people.json, nhiều người thì ngăn bằng ", ")
cites: Epictetus, Sổ tay (Encheiridion), đoạn 26, bản tiếng Anh của George Long (1877)

## 3-5 mục, tiêu đề theo cách người ta gõ tìm
...
## Câu hỏi thường gặp

**Câu hỏi?**\
Một đoạn trả lời.

=== en
(cùng khung; `about` bỏ trống thì lấy của bản vi)
```

## Quy tắc

- Chỉ dùng script, `research/claims.json` và trang Sổ tay của video đó. Không thêm nguồn, số liệu hay chi tiết lịch sử mới.
- Tách lời tác giả cổ bằng cách ghi rõ người nói khi trích ("Seneca viết...", "Ông dặn..."); phần còn lại là lời người viết. **Không dán nhãn** "theo cách đọc của kênh", "gợi ý của kênh", "Bình An rút ra" (chủ kênh 18/11/2026: nhàm, cứng; `channel/production-lessons.md`). Bài tập không có trong nguồn thì nói thẳng tác giả không viết điều đó, một lần là đủ.
- Đoạn Sổ tay: link bằng `{{< relref "/so-tay/doan-NN" >}}` (vi) và `{{< relref "/enchiridion/section-NN" >}}` (en).
- Thuật ngữ khóa như trang Sổ tay (nhận định, ấn tượng, ý muốn hành động, muốn tránh né, chức quyền). Không em dash. Giữ giới hạn an toàn của video (ví dụ chỉ áp cho mất mát nhỏ).
- Khoảng 700-1.000 chữ mỗi bản. Mẫu: `S13.md`, `S22.md`.
- Kiểm: `R blog` (hoặc `python -X utf8 blog/tools/sync_posts.py`) in `article` ở dòng của video; `R status` báo nếu Short chưa có bài.

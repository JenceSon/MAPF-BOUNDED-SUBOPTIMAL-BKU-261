# M1: dàn ý phần video (6 phút)

Phần M1 mở đầu video: bài toán, space-time A*, CBS từng bước, demo. Hiện tên người trình bày trên màn hình suốt phần này.

| Thời lượng | Nội dung | Hiện trên màn hình |
|---|---|---|
| 0:00 – 0:50 | **Bài toán.** `k` agent trên lưới, mỗi agent một điểm xuất phát và một đích. Hai loại conflict bị cấm, đi nối đuôi được phép. Mục tiêu: sum-of-costs nhỏ nhất. | Hình 1 và Hình 2 của báo cáo (mục 2.1) |
| 0:50 – 1:20 | **Vì sao khó.** MAPF tối ưu là NP-hard (Yu & LaValle 2013). Không gian chung có `n^k` trạng thái và `5^k` cách đi tiếp. CBS tránh không gian này: chỉ rẽ nhánh khi có conflict. | Một slide hai dòng: `n^k`, `5^k` |
| 1:20 – 2:30 | **Space-time A\*.** Trạng thái `(ô, t)`, chờ hoặc đi một ô. Vertex và edge constraint. Điểm riêng: agent chỉ được dừng ở đích sau constraint cuối cùng trên ô đích (ví dụ hành lang 3 ô, cost 4 thay vì 2). Heuristic là khoảng cách BFS. OPEN là binary heap, bảng `cha` là bảng băm. | Thuật toán 1; mở `M1/low_level.py` ở vòng lặp chính |
| 2:30 – 4:15 | **CBS từng bước.** Node CT gồm constraint, path, cost. Lấy node có cost nhỏ nhất; không còn conflict thì dừng, còn thì tách thành hai node con. Chạy qua 5 bước của ví dụ 2×3: cost 4 → 5 → 6, mở 4 node, sinh 9 node. | `demo_cbs.gif`, dừng ở từng bước |
| 4:15 – 4:50 | **Vì sao đúng và vì sao chậm.** Hai ý của chứng minh: tách conflict không làm mất lời giải; cost của node là cận dưới. CBS phải mở mọi node có cost nhỏ hơn tối ưu, nên số node tăng theo hàm mũ của `Δ` (ví dụ 4×4: gốc 9, tối ưu 40, hơn 45 000 node trong 5 giây). | Bảng 2 và mục 4.2.4 của báo cáo |
| 4:50 – 6:00 | **Demo.** CBS trên `random-32-32-20` với 20 agent, rồi cùng instance với EECBS của M2 để dẫn sang phần M2. Chỉ ra ô vuông viền màu là đích, và các chỗ agent chờ hoặc nhường nhau. | `cbs_20.gif`, `eecbs_20.gif` |

## Tạo các animation

Chạy từ thư mục gốc của repo, sau khi đã có code M2 và M4 trên nhánh:

```
python -m M1.animate cbs --demo --out demo_cbs.gif
python -m M1.animate paths --demo --out demo_paths.gif
python -m M1.animate paths --map random-32-32-20 --scen-set even --scen-id 1 --agents 20 --out cbs_20.gif
python -m M1.animate paths --map random-32-32-20 --scen-set even --scen-id 1 --agents 20 --solver M2:solve_eecbs --arg w=1.2 --out eecbs_20.gif
```

Đổi đuôi file thành `.mp4` nếu máy có `ffmpeg`.

## Câu hỏi nên tự trả lời được

Đề yêu cầu mỗi người giải thích được mã nguồn, chứng minh và độ phức tạp của phần mình.

- Vì sao một trạng thái `(ô, t)` chỉ cần đưa vào OPEN một lần?
- Vì sao agent không được dừng ở đích trước `t_stop`?
- Vì sao tách một conflict thành hai node con không làm mất lời giải nào?
- Vì sao node đầu tiên không còn conflict lại là lời giải tối ưu?
- CBS làm gì khi instance không có lời giải?
- Phần nào của một lần lặp tốn thời gian nhất, và vì sao số node mới là thứ quyết định?

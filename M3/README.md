# M3: CBS với Prioritized Conflicts

Cải tiến CBS của M1: khi một node có nhiều conflict, tách cardinal conflict trước. Loại của conflict được đọc từ MDD của hai agent. Lời giải vẫn tối ưu, chỉ khác số node phải mở. Python 3.10+, chỉ dùng thư viện chuẩn. **Cần code của M1 trên cùng nhánh.**

## Cách gọi

```python
from M3 import solve_cbs_pc

paths, stats = solve_cbs_pc(["...", "@.@"], [(0, 0), (0, 2)], [(0, 2), (0, 0)], timeout=60)
```

Tham số, `paths` và `stats` giống `solve_cbs` của M1, `stats` có thêm:

| Khóa | Ý nghĩa |
|---|---|
| `pc_cardinal`, `pc_semi_cardinal`, `pc_non_cardinal` | Số conflict đã tách, theo loại |
| `pc_mdds_built`, `pc_mdd_s` | Số MDD đã dựng, và thời gian dựng (giây) |
| `pc_s` | Tổng thời gian chọn conflict, gồm cả `pc_mdd_s` |

`hl_expanded` không tính node lời giải, nên nhỏ hơn 1 so với "số node mở" trong báo cáo.

## File

| File | Nội dung |
|---|---|
| `mdd.py` | Dựng MDD của một agent; bộ nhớ đệm MDD |
| `conflict_selection.py` | Phân loại conflict; `PrioritizedConflicts` là hook `choose_conflict` cho CBS của M1 |
| `cbs_pc.py` | `solve_cbs_pc`: CBS của M1 gắn với hook trên |
| `configs/ablation.json` | Config ablation cho bộ chạy của M4: CBS và CBS+PC |
| `ablation_figure.py` | Tạo hình so số node của CBS và CBS+PC từ kết quả của M4 |
| `report/`, `figures/` | Mục 4.5 và 5.3 của báo cáo |
| `docs/mapf_m3_theory.html` | Trang giải thích lý thuyết, mở bằng trình duyệt |
| `demo/m3_demo.html` | Demo từng bước cho video, mở offline bằng trình duyệt |
| `CHECKLIST.md` | Tiến độ |

## Test

Chạy từ thư mục gốc của repo, cần `pytest`:

```
python -m pytest M3/tests -q
```

Khi nhánh chưa có code của M1, lệnh này báo `ImportError: cannot import name 'solve_cbs'`. Nội dung kiểm tra:

- MDD chứa đúng và đủ các đường tìm được bằng vét cạn.
- Loại của conflict bằng đúng số node con đắt hơn khi tìm lại đường bằng A\*.
- Chi phí của CBS+PC bằng chi phí tối ưu tính bằng vét cạn, và bằng CBS gốc.

## Chạy ablation

Báo cáo dùng kết quả của lần chạy chính (`M4/results/main/`), đã có cả CBS và CBS+PC. In số liệu của mục 5.3 và vẽ lại hình:

```
python -m M4.tables ablation
python -m M3.ablation_figure
```

Muốn chạy riêng hai cấu hình này thì cài đặt theo `M4/README.md`, rồi:

```
python -m M4.run_batch M3/configs/ablation.json
python -m M4.stats M4/results/ablation_pc
python -m M4.plots M4/results/ablation_pc
```

## Demo từng bước

Mở `M3/demo/m3_demo.html` bằng trình duyệt, không cần mạng. Năm cảnh: dựng MDD, dựng lại MDD khi có constraint, chọn conflict, node không có cardinal, hai cây CBS và CBS+PC. Phím `←` `→` qua từng bước, `Space` tự chạy, `1`–`5` đổi cảnh, `H` ẩn nút.

Các bước được ghi lại khi code chạy thật. Tạo lại trang (cần code của M1 trên nhánh):

```
python -m M3.demo.record
```
